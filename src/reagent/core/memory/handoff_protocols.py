"""
ReAgent Cipher Cross-Agent Handoff Protocols
Seamless context preservation and coordination between agents
"""

import json
import uuid
from typing import Dict, List, Optional, Any, Tuple, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
from sqlalchemy.orm import Session

from .schemas import AgentRole, MemoryCollection, CrossAgentHandoff
from .initialization import MemoryEntryModel, CrossAgentHandoffModel
from .query_engine import MemoryQueryEngine, CommonQueries
from .templates import create_coordination_memory, MemoryTemplateValidator


class HandoffType(str, Enum):
    """Types of agent handoffs"""
    COMPLETION = "completion"          # Work completed, passing to next agent
    ESCALATION = "escalation"          # Issue needs higher-level attention
    COORDINATION = "coordination"      # Collaborative work coordination
    EMERGENCY = "emergency"            # Urgent issue requiring immediate attention
    CONSULTATION = "consultation"      # Seeking expert advice
    DELEGATION = "delegation"          # Delegating specific tasks


class HandoffStatus(str, Enum):
    """Status of handoff process"""
    PENDING = "pending"               # Handoff initiated, waiting for acknowledgment
    ACKNOWLEDGED = "acknowledged"     # Target agent acknowledged receipt
    IN_PROGRESS = "in_progress"      # Target agent working on handoff
    COMPLETED = "completed"          # Handoff successfully completed
    REJECTED = "rejected"            # Target agent rejected handoff
    EXPIRED = "expired"              # Handoff expired without response


class HandoffPriority(str, Enum):
    """Priority levels for handoffs"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


@dataclass
class HandoffContext:
    """Context information for agent handoffs"""
    task_description: str
    current_state: Dict[str, Any]
    completed_work: List[str]
    remaining_tasks: List[str]
    blockers: List[str]
    relevant_files: List[str]
    key_decisions: List[str]
    next_steps: List[str]
    urgency_reason: Optional[str] = None
    estimated_effort: Optional[str] = None
    required_skills: List[str] = None
    context_links: List[str] = None  # Links to related memories/documents
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class HandoffRequest:
    """Request for agent handoff"""
    from_agent: AgentRole
    to_agent: AgentRole
    handoff_type: HandoffType
    priority: HandoffPriority
    context: HandoffContext
    session_id: str
    expires_at: Optional[datetime] = None
    callback_url: Optional[str] = None
    
    def __post_init__(self):
        if self.expires_at is None:
            # Default expiration based on priority
            hours = {
                HandoffPriority.URGENT: 1,
                HandoffPriority.HIGH: 4,
                HandoffPriority.MEDIUM: 24,
                HandoffPriority.LOW: 72
            }
            self.expires_at = datetime.utcnow() + timedelta(hours=hours[self.priority])


@dataclass
class HandoffResponse:
    """Response to handoff request"""
    handoff_id: str
    status: HandoffStatus
    message: str
    estimated_completion: Optional[datetime] = None
    additional_context: Optional[Dict[str, Any]] = None
    counter_proposal: Optional[HandoffRequest] = None


class AgentCapabilityMatrix:
    """Matrix of agent capabilities and specializations"""
    
    AGENT_CAPABILITIES = {
        AgentRole.CASCADE: {
            "primary_roles": ["senior_oversight", "coordination", "quality_assurance"],
            "specializations": ["architecture_review", "project_planning", "team_coordination"],
            "best_for": ["strategic_decisions", "cross_agent_coordination", "quality_gates"],
            "availability_hours": 24,  # Always available
            "typical_response_time": 30,  # minutes
            "max_concurrent_tasks": 5
        },
        AgentRole.CLAUDE: {
            "primary_roles": ["hands_on_development", "rapid_iteration", "deployment"],
            "specializations": ["coding", "api_integration", "testing", "deployment"],
            "best_for": ["feature_implementation", "bug_fixes", "integration_work"],
            "availability_hours": 24,
            "typical_response_time": 15,
            "max_concurrent_tasks": 3
        },
        AgentRole.GEMINI: {
            "primary_roles": ["debugging", "optimization", "architectural_analysis"],
            "specializations": ["performance_tuning", "complex_debugging", "code_analysis"],
            "best_for": ["performance_issues", "complex_bugs", "architectural_improvements"],
            "availability_hours": 24,
            "typical_response_time": 45,
            "max_concurrent_tasks": 2
        }
    }
    
    @classmethod
    def get_best_agent_for_task(cls, task_type: str, exclude_agents: List[AgentRole] = None) -> AgentRole:
        """Get the best agent for a specific task type"""
        if exclude_agents is None:
            exclude_agents = []
        
        task_mapping = {
            "coding": AgentRole.CLAUDE,
            "debugging": AgentRole.GEMINI,
            "performance": AgentRole.GEMINI,
            "architecture": AgentRole.GEMINI,
            "integration": AgentRole.CLAUDE,
            "deployment": AgentRole.CLAUDE,
            "coordination": AgentRole.CASCADE,
            "planning": AgentRole.CASCADE,
            "quality": AgentRole.CASCADE,
            "optimization": AgentRole.GEMINI,
            "analysis": AgentRole.GEMINI
        }
        
        recommended = task_mapping.get(task_type, AgentRole.CASCADE)
        
        if recommended not in exclude_agents:
            return recommended
        
        # Fallback logic
        available_agents = [agent for agent in AgentRole if agent not in exclude_agents]
        if available_agents:
            return available_agents[0]
        
        return AgentRole.CASCADE  # Ultimate fallback
    
    @classmethod
    def get_agent_load(cls, agent: AgentRole, session: Session) -> Dict[str, Any]:
        """Get current load for an agent"""
        # Count active handoffs
        active_handoffs = session.query(CrossAgentHandoffModel).filter(
            CrossAgentHandoffModel.to_agent == agent,
            CrossAgentHandoffModel.status.in_([HandoffStatus.PENDING, HandoffStatus.IN_PROGRESS])
        ).count()
        
        capabilities = cls.AGENT_CAPABILITIES[agent]
        load_percentage = (active_handoffs / capabilities["max_concurrent_tasks"]) * 100
        
        return {
            "agent": agent.value,
            "active_handoffs": active_handoffs,
            "max_capacity": capabilities["max_concurrent_tasks"],
            "load_percentage": load_percentage,
            "estimated_response_time": capabilities["typical_response_time"],
            "is_overloaded": load_percentage > 80
        }


class HandoffProtocolEngine:
    """Main engine for managing agent handoffs"""
    
    def __init__(self, session: Session):
        self.session = session
        self.query_engine = MemoryQueryEngine(session)
        self.common_queries = CommonQueries(self.query_engine)
        self.notification_callbacks: Dict[AgentRole, List[Callable]] = {
            agent: [] for agent in AgentRole
        }
    
    def initiate_handoff(self, request: HandoffRequest) -> HandoffResponse:
        """Initiate a handoff between agents"""
        
        # Validate handoff request
        validation_result = self._validate_handoff_request(request)
        if not validation_result["valid"]:
            return HandoffResponse(
                handoff_id="",
                status=HandoffStatus.REJECTED,
                message=f"Handoff rejected: {validation_result['reason']}"
            )
        
        # Check target agent availability
        agent_load = AgentCapabilityMatrix.get_agent_load(request.to_agent, self.session)
        if agent_load["is_overloaded"] and request.priority != HandoffPriority.URGENT:
            # Suggest alternative agent
            alternative = self._suggest_alternative_agent(request)
            if alternative:
                return HandoffResponse(
                    handoff_id="",
                    status=HandoffStatus.REJECTED,
                    message=f"Target agent overloaded. Suggested alternative: {alternative.value}",
                    counter_proposal=HandoffRequest(
                        from_agent=request.from_agent,
                        to_agent=alternative,
                        handoff_type=request.handoff_type,
                        priority=request.priority,
                        context=request.context,
                        session_id=request.session_id
                    )
                )
        
        # Create handoff record
        handoff_id = str(uuid.uuid4())
        
        # Store context in memory
        memory_template = create_coordination_memory(
            agent=request.from_agent,
            event_title=f"Handoff to {request.to_agent.value}: {request.context.task_description}",
            event_type="handoff",
            initiating_agent=request.from_agent.value,
            target_agents=[request.to_agent.value],
            priority=request.priority.value,
            context={
                "current_task": request.context.task_description,
                "status": "handoff_initiated",
                "context_preserved": json.dumps(request.context.to_dict())
            },
            handoff_details={
                "from_agent": request.from_agent.value,
                "to_agent": request.to_agent.value,
                "work_completed": request.context.completed_work,
                "next_steps": request.context.next_steps,
                "context_preserved": request.context.task_description
            },
            outcomes={
                "results_achieved": "Handoff initiated",
                "next_coordination": "Waiting for acknowledgment"
            },
            metadata={
                "handoff_id": handoff_id,
                "handoff_type": request.handoff_type.value,
                "priority": request.priority.value,
                "expires_at": request.expires_at.isoformat(),
                "relevant_files": request.context.relevant_files,
                "estimated_effort": request.context.estimated_effort
            }
        )
        
        # Validate and store memory
        validated_template = MemoryTemplateValidator.validate_template(
            MemoryCollection.AGENT_COORDINATION, memory_template
        )
        
        memory_entry = MemoryEntryModel(
            collection_id=self._get_collection_id(MemoryCollection.AGENT_COORDINATION),
            agent_role=request.from_agent,
            session_id=request.session_id,
            title=f"Handoff: {request.context.task_description}",
            content=f"Handoff from {request.from_agent.value} to {request.to_agent.value}",
            structured_data=memory_template,
            tags=["handoff", request.handoff_type.value, request.priority.value],
            context={"handoff_id": handoff_id}
        )
        
        self.session.add(memory_entry)
        self.session.flush()
        
        # Create handoff record
        handoff = CrossAgentHandoffModel(
            id=handoff_id,
            memory_entry_id=memory_entry.id,
            from_agent=request.from_agent,
            to_agent=request.to_agent,
            handoff_type=request.handoff_type.value,
            context_summary=request.context.task_description,
            current_state=request.context.to_dict(),
            next_steps=request.context.next_steps,
            priority=request.priority.value,
            status=HandoffStatus.PENDING.value
        )
        
        self.session.add(handoff)
        self.session.commit()
        
        # Notify target agent
        self._notify_agent(request.to_agent, handoff)
        
        return HandoffResponse(
            handoff_id=handoff_id,
            status=HandoffStatus.PENDING,
            message=f"Handoff initiated successfully. Waiting for {request.to_agent.value} acknowledgment.",
            estimated_completion=datetime.utcnow() + timedelta(
                minutes=AgentCapabilityMatrix.AGENT_CAPABILITIES[request.to_agent]["typical_response_time"]
            )
        )
    
    def acknowledge_handoff(self, handoff_id: str, agent: AgentRole, 
                          message: str = "", estimated_completion: Optional[datetime] = None) -> HandoffResponse:
        """Acknowledge receipt of handoff"""
        handoff = self.session.query(CrossAgentHandoffModel).filter_by(id=handoff_id).first()
        
        if not handoff:
            return HandoffResponse(
                handoff_id=handoff_id,
                status=HandoffStatus.REJECTED,
                message="Handoff not found"
            )
        
        if handoff.to_agent != agent:
            return HandoffResponse(
                handoff_id=handoff_id,
                status=HandoffStatus.REJECTED,
                message="Not authorized to acknowledge this handoff"
            )
        
        if handoff.status != HandoffStatus.PENDING.value:
            return HandoffResponse(
                handoff_id=handoff_id,
                status=HandoffStatus.REJECTED,
                message=f"Handoff already {handoff.status}"
            )
        
        # Update handoff status
        handoff.status = HandoffStatus.ACKNOWLEDGED.value
        handoff.acknowledged_at = datetime.utcnow()
        
        # Update memory entry
        if handoff.memory_entry:
            current_data = handoff.memory_entry.structured_data or {}
            if "outcomes" not in current_data:
                current_data["outcomes"] = {}
            
            current_data["outcomes"]["acknowledgment"] = {
                "acknowledged_by": agent.value,
                "acknowledged_at": datetime.utcnow().isoformat(),
                "message": message,
                "estimated_completion": estimated_completion.isoformat() if estimated_completion else None
            }
            
            handoff.memory_entry.structured_data = current_data
            handoff.memory_entry.updated_at = datetime.utcnow()
        
        self.session.commit()
        
        # Notify originating agent
        self._notify_agent(handoff.from_agent, handoff, "acknowledged")
        
        return HandoffResponse(
            handoff_id=handoff_id,
            status=HandoffStatus.ACKNOWLEDGED,
            message=f"Handoff acknowledged by {agent.value}. {message}",
            estimated_completion=estimated_completion
        )
    
    def complete_handoff(self, handoff_id: str, agent: AgentRole, 
                        completion_summary: str, outcomes: Dict[str, Any] = None) -> HandoffResponse:
        """Mark handoff as completed"""
        handoff = self.session.query(CrossAgentHandoffModel).filter_by(id=handoff_id).first()
        
        if not handoff:
            return HandoffResponse(
                handoff_id=handoff_id,
                status=HandoffStatus.REJECTED,
                message="Handoff not found"
            )
        
        if handoff.to_agent != agent:
            return HandoffResponse(
                handoff_id=handoff_id,
                status=HandoffStatus.REJECTED,
                message="Not authorized to complete this handoff"
            )
        
        # Update handoff status
        handoff.status = HandoffStatus.COMPLETED.value
        handoff.completed_at = datetime.utcnow()
        
        # Update memory entry with completion details
        if handoff.memory_entry:
            current_data = handoff.memory_entry.structured_data or {}
            if "outcomes" not in current_data:
                current_data["outcomes"] = {}
            
            current_data["outcomes"]["completion"] = {
                "completed_by": agent.value,
                "completed_at": datetime.utcnow().isoformat(),
                "summary": completion_summary,
                "outcomes_achieved": outcomes or {}
            }
            
            current_data["workflow_tracking"]["phase"] = "completed"
            
            handoff.memory_entry.structured_data = current_data
            handoff.memory_entry.updated_at = datetime.utcnow()
            handoff.memory_entry.tags = (handoff.memory_entry.tags or []) + ["completed"]
        
        self.session.commit()
        
        # Notify originating agent
        self._notify_agent(handoff.from_agent, handoff, "completed")
        
        return HandoffResponse(
            handoff_id=handoff_id,
            status=HandoffStatus.COMPLETED,
            message=f"Handoff completed by {agent.value}. {completion_summary}"
        )
    
    def get_pending_handoffs(self, agent: AgentRole) -> List[Dict[str, Any]]:
        """Get pending handoffs for an agent"""
        handoffs = self.session.query(CrossAgentHandoffModel).filter(
            CrossAgentHandoffModel.to_agent == agent,
            CrossAgentHandoffModel.status == HandoffStatus.PENDING.value
        ).order_by(CrossAgentHandoffModel.created_at.desc()).all()
        
        return [self._convert_handoff_to_dict(handoff) for handoff in handoffs]
    
    def get_handoff_history(self, agent: AgentRole, days: int = 7) -> List[Dict[str, Any]]:
        """Get handoff history for an agent"""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        handoffs = self.session.query(CrossAgentHandoffModel).filter(
            or_(
                CrossAgentHandoffModel.from_agent == agent,
                CrossAgentHandoffModel.to_agent == agent
            ),
            CrossAgentHandoffModel.created_at >= cutoff_date
        ).order_by(CrossAgentHandoffModel.created_at.desc()).all()
        
        return [self._convert_handoff_to_dict(handoff) for handoff in handoffs]
    
    def get_handoff_context(self, handoff_id: str) -> Optional[Dict[str, Any]]:
        """Get full context for a handoff"""
        handoff = self.session.query(CrossAgentHandoffModel).filter_by(id=handoff_id).first()
        
        if not handoff:
            return None
        
        context = self._convert_handoff_to_dict(handoff)
        
        # Add related memories
        if handoff.memory_entry_id:
            related_memories = self.query_engine.find_related_memories(
                str(handoff.memory_entry_id), limit=5
            )
            context["related_memories"] = related_memories
        
        # Add session context
        if handoff.memory_entry and handoff.memory_entry.session_id:
            session_memories = self.common_queries.get_session_context(
                handoff.memory_entry.session_id, limit=10
            )
            context["session_context"] = session_memories
        
        return context
    
    def register_notification_callback(self, agent: AgentRole, callback: Callable):
        """Register callback for agent notifications"""
        self.notification_callbacks[agent].append(callback)
    
    def _validate_handoff_request(self, request: HandoffRequest) -> Dict[str, Any]:
        """Validate handoff request"""
        if request.from_agent == request.to_agent:
            return {"valid": False, "reason": "Cannot handoff to same agent"}
        
        if not request.context.task_description:
            return {"valid": False, "reason": "Task description is required"}
        
        if request.expires_at and request.expires_at <= datetime.utcnow():
            return {"valid": False, "reason": "Expiration time must be in the future"}
        
        return {"valid": True}
    
    def _suggest_alternative_agent(self, request: HandoffRequest) -> Optional[AgentRole]:
        """Suggest alternative agent when target is overloaded"""
        task_type = self._infer_task_type(request.context.task_description)
        exclude_agents = [request.from_agent, request.to_agent]
        
        return AgentCapabilityMatrix.get_best_agent_for_task(task_type, exclude_agents)
    
    def _infer_task_type(self, task_description: str) -> str:
        """Infer task type from description"""
        description_lower = task_description.lower()
        
        task_keywords = {
            "coding": ["implement", "code", "develop", "program", "write"],
            "debugging": ["debug", "fix", "error", "bug", "issue", "problem"],
            "performance": ["optimize", "performance", "slow", "speed", "memory"],
            "architecture": ["architecture", "design", "structure", "pattern"],
            "integration": ["integrate", "api", "service", "connect"],
            "deployment": ["deploy", "release", "production", "publish"],
            "analysis": ["analyze", "review", "investigate", "examine"]
        }
        
        for task_type, keywords in task_keywords.items():
            if any(keyword in description_lower for keyword in keywords):
                return task_type
        
        return "general"
    
    def _get_collection_id(self, collection: MemoryCollection) -> str:
        """Get collection ID from database"""
        collection_model = self.session.query(MemoryCollectionModel).filter_by(
            name=collection
        ).first()
        
        if collection_model:
            return collection_model.id
        else:
            raise ValueError(f"Collection {collection} not found")
    
    def _notify_agent(self, agent: AgentRole, handoff: CrossAgentHandoffModel, 
                     notification_type: str = "new"):
        """Notify agent about handoff"""
        callbacks = self.notification_callbacks.get(agent, [])
        
        notification_data = {
            "type": notification_type,
            "handoff_id": handoff.id,
            "from_agent": handoff.from_agent.value,
            "to_agent": handoff.to_agent.value,
            "handoff_type": handoff.handoff_type,
            "priority": handoff.priority,
            "context_summary": handoff.context_summary,
            "created_at": handoff.created_at.isoformat()
        }
        
        for callback in callbacks:
            try:
                callback(notification_data)
            except Exception as e:
                print(f"Error in handoff notification callback: {e}")
    
    def _convert_handoff_to_dict(self, handoff: CrossAgentHandoffModel) -> Dict[str, Any]:
        """Convert handoff model to dictionary"""
        return {
            "id": handoff.id,
            "from_agent": handoff.from_agent.value,
            "to_agent": handoff.to_agent.value,
            "handoff_type": handoff.handoff_type,
            "context_summary": handoff.context_summary,
            "current_state": handoff.current_state,
            "next_steps": handoff.next_steps,
            "priority": handoff.priority,
            "status": handoff.status,
            "created_at": handoff.created_at,
            "acknowledged_at": handoff.acknowledged_at,
            "completed_at": handoff.completed_at,
            "memory_entry_id": str(handoff.memory_entry_id) if handoff.memory_entry_id else None
        }


# Convenience functions for agent integration
class AgentHandoffHelper:
    """Helper class for easy handoff integration"""
    
    def __init__(self, session: Session, current_agent: AgentRole):
        self.session = session
        self.current_agent = current_agent
        self.protocol_engine = HandoffProtocolEngine(session)
    
    def handoff_to_claude(self, task_description: str, completed_work: List[str],
                         next_steps: List[str], priority: HandoffPriority = HandoffPriority.MEDIUM,
                         **kwargs) -> HandoffResponse:
        """Handoff work to Claude agent"""
        context = HandoffContext(
            task_description=task_description,
            current_state=kwargs.get("current_state", {}),
            completed_work=completed_work,
            remaining_tasks=next_steps,
            blockers=kwargs.get("blockers", []),
            relevant_files=kwargs.get("relevant_files", []),
            key_decisions=kwargs.get("key_decisions", []),
            next_steps=next_steps
        )
        
        request = HandoffRequest(
            from_agent=self.current_agent,
            to_agent=AgentRole.CLAUDE,
            handoff_type=HandoffType.COMPLETION,
            priority=priority,
            context=context,
            session_id=kwargs.get("session_id", "default")
        )
        
        return self.protocol_engine.initiate_handoff(request)
    
    def handoff_to_gemini(self, task_description: str, completed_work: List[str],
                         next_steps: List[str], priority: HandoffPriority = HandoffPriority.MEDIUM,
                         **kwargs) -> HandoffResponse:
        """Handoff work to Gemini agent"""
        context = HandoffContext(
            task_description=task_description,
            current_state=kwargs.get("current_state", {}),
            completed_work=completed_work,
            remaining_tasks=next_steps,
            blockers=kwargs.get("blockers", []),
            relevant_files=kwargs.get("relevant_files", []),
            key_decisions=kwargs.get("key_decisions", []),
            next_steps=next_steps
        )
        
        request = HandoffRequest(
            from_agent=self.current_agent,
            to_agent=AgentRole.GEMINI,
            handoff_type=HandoffType.ESCALATION,
            priority=priority,
            context=context,
            session_id=kwargs.get("session_id", "default")
        )
        
        return self.protocol_engine.initiate_handoff(request)
    
    def handoff_to_cascade(self, task_description: str, completed_work: List[str],
                          next_steps: List[str], priority: HandoffPriority = HandoffPriority.HIGH,
                          **kwargs) -> HandoffResponse:
        """Handoff work to Cascade agent"""
        context = HandoffContext(
            task_description=task_description,
            current_state=kwargs.get("current_state", {}),
            completed_work=completed_work,
            remaining_tasks=next_steps,
            blockers=kwargs.get("blockers", []),
            relevant_files=kwargs.get("relevant_files", []),
            key_decisions=kwargs.get("key_decisions", []),
            next_steps=next_steps
        )
        
        request = HandoffRequest(
            from_agent=self.current_agent,
            to_agent=AgentRole.CASCADE,
            handoff_type=HandoffType.ESCALATION,
            priority=priority,
            context=context,
            session_id=kwargs.get("session_id", "default")
        )
        
        return self.protocol_engine.initiate_handoff(request)
    
    def get_my_pending_handoffs(self) -> List[Dict[str, Any]]:
        """Get handoffs pending for current agent"""
        return self.protocol_engine.get_pending_handoffs(self.current_agent)
    
    def acknowledge_handoff(self, handoff_id: str, message: str = "") -> HandoffResponse:
        """Acknowledge a handoff"""
        return self.protocol_engine.acknowledge_handoff(handoff_id, self.current_agent, message)
    
    def complete_handoff(self, handoff_id: str, summary: str, 
                        outcomes: Dict[str, Any] = None) -> HandoffResponse:
        """Complete a handoff"""
        return self.protocol_engine.complete_handoff(handoff_id, self.current_agent, summary, outcomes)


# Factory function
def create_handoff_system(session: Session, agent: AgentRole) -> Tuple[HandoffProtocolEngine, AgentHandoffHelper]:
    """Create handoff system for an agent"""
    engine = HandoffProtocolEngine(session)
    helper = AgentHandoffHelper(session, agent)
    return engine, helper