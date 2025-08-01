"""
ReAgent Cipher Memory System Client
Unified interface for all memory operations with agent-specific optimizations
"""

import json
import uuid
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from sqlalchemy.orm import Session

from .schemas import AgentRole, MemoryCollection, MemoryEntry, AgentContext
from .initialization import initialize_memory_system, MemoryEntryModel
from .templates import (
    MemoryTemplateValidator, create_architecture_memory, create_bug_fix_memory,
    create_api_integration_memory, create_feature_development_memory,
    create_coordination_memory
)
from .triggers import AutoStoreTriggerEngine, AgentActivityMonitor, TriggerEvent, TriggerEventType
from .query_engine import MemoryQueryEngine, CommonQueries, MemorySearchQuery
from .handoff_protocols import HandoffProtocolEngine, AgentHandoffHelper, HandoffRequest, HandoffContext
from .validation import MemoryValidator, MemoryHealthMonitor, run_system_check


class ReAgentMemoryClient:
    """Main client interface for ReAgent Cipher Memory System"""
    
    def __init__(self, session: Session, agent_context: AgentContext):
        self.session = session
        self.agent_context = agent_context
        
        # Initialize core components
        self.template_validator = MemoryTemplateValidator()
        self.query_engine = MemoryQueryEngine(session)
        self.common_queries = CommonQueries(self.query_engine)
        self.trigger_engine = AutoStoreTriggerEngine()
        self.activity_monitor = AgentActivityMonitor(self.trigger_engine)
        self.handoff_engine = HandoffProtocolEngine(session)
        self.handoff_helper = AgentHandoffHelper(session, agent_context.agent_role)
        self.validator = MemoryValidator(session)
        self.health_monitor = MemoryHealthMonitor(session)
        
        # Agent-specific configuration
        self._configure_for_agent()
    
    def _configure_for_agent(self):
        """Configure client for specific agent role"""
        agent_configs = {
            AgentRole.CASCADE: {
                "primary_collections": [
                    MemoryCollection.ARCHITECTURE,
                    MemoryCollection.AGENT_COORDINATION,
                    MemoryCollection.DEVELOPMENT_PROGRESS
                ],
                "auto_store_sensitivity": "high",
                "query_preferences": ["recent", "handoffs", "coordination"]
            },
            AgentRole.CLAUDE: {
                "primary_collections": [
                    MemoryCollection.DEVELOPMENT_PROGRESS,
                    MemoryCollection.BUGS_AND_FIXES,
                    MemoryCollection.API_INTEGRATION
                ],
                "auto_store_sensitivity": "medium",
                "query_preferences": ["bugs", "integration", "progress"]
            },
            AgentRole.GEMINI: {
                "primary_collections": [
                    MemoryCollection.ARCHITECTURE,
                    MemoryCollection.BUGS_AND_FIXES,
                    MemoryCollection.DEVELOPMENT_PROGRESS
                ],
                "auto_store_sensitivity": "high",
                "query_preferences": ["architecture", "bugs", "analysis"]
            }
        }
        
        self.config = agent_configs.get(self.agent_context.agent_role, agent_configs[AgentRole.CASCADE])
    
    # Core Memory Operations
    def store_memory(self, collection: MemoryCollection, title: str, content: str,
                    structured_data: Optional[Dict[str, Any]] = None,
                    tags: Optional[List[str]] = None,
                    related_memory_ids: Optional[List[str]] = None) -> str:
        """Store a new memory entry"""
        
        # Validate structured data if provided
        if structured_data:
            try:
                self.template_validator.validate_template(collection, structured_data)
            except Exception as e:
                raise ValueError(f"Template validation failed: {str(e)}")
        
        # Create memory entry
        memory_entry = MemoryEntryModel(
            collection_id=self._get_collection_id(collection),
            agent_role=self.agent_context.agent_role,
            session_id=self.agent_context.session_id,
            title=title,
            content=content,
            structured_data=structured_data,
            tags=tags or [],
            related_memory_ids=related_memory_ids or [],
            context={"workspace_key": self.agent_context.workspace_key}
        )
        
        self.session.add(memory_entry)
        self.session.commit()
        
        return str(memory_entry.id)
    
    def search_memories(self, query: str, collections: Optional[List[MemoryCollection]] = None,
                       limit: int = 10, include_related: bool = True) -> Dict[str, Any]:
        """Search memories with agent-optimized results"""
        
        # Use agent's focus areas if no collections specified
        if not collections:
            collections = self.agent_context.focus_areas
        
        search_query = MemorySearchQuery(
            query=query,
            collections=collections,
            agent_roles=[self.agent_context.agent_role],
            limit=limit,
            include_context=True
        )
        
        results = self.query_engine.search(search_query, self.agent_context.agent_role)
        
        # Add related memories if requested
        if include_related and results.entries:
            for entry in results.entries[:3]:  # Only for top 3 results
                related = self.query_engine.find_related_memories(entry["id"], limit=3)
                entry["related_memories"] = related
        
        return {
            "results": [dict(entry) for entry in results.entries],
            "total_count": results.total_count,
            "query_time_ms": results.query_time_ms,
            "relevance_scores": results.relevance_scores
        }
    
    def get_recent_memories(self, collection: Optional[MemoryCollection] = None,
                          days: int = 7, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent memories for agent"""
        if collection:
            return self.common_queries.get_recent_architecture_decisions(
                self.agent_context.agent_role, days, limit
            ) if collection == MemoryCollection.ARCHITECTURE else self.query_engine.find_recent_by_collection(
                collection, self.agent_context.agent_role, days, limit
            )
        else:
            # Get recent from agent's focus areas
            all_recent = []
            for focus_collection in self.agent_context.focus_areas:
                recent = self.query_engine.find_recent_by_collection(
                    focus_collection, self.agent_context.agent_role, days, limit // len(self.agent_context.focus_areas)
                )
                all_recent.extend(recent)
            
            # Sort by creation date and limit
            all_recent.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return all_recent[:limit]
    
    # Template-Based Memory Creation
    def store_architecture_decision(self, decision_title: str, category: str, priority: str,
                                  **kwargs) -> str:
        """Store architectural decision memory"""
        template = create_architecture_memory(
            agent=self.agent_context.agent_role,
            decision_title=decision_title,
            category=category,
            priority=priority,
            **kwargs
        )
        
        return self.store_memory(
            collection=MemoryCollection.ARCHITECTURE,
            title=decision_title,
            content=f"Architectural decision: {decision_title}",
            structured_data=template,
            tags=["architecture", category, priority]
        )
    
    def store_bug_fix(self, bug_title: str, severity: str, category: str, **kwargs) -> str:
        """Store bug fix memory"""
        template = create_bug_fix_memory(
            agent=self.agent_context.agent_role,
            bug_title=bug_title,
            severity=severity,
            category=category,
            **kwargs
        )
        
        return self.store_memory(
            collection=MemoryCollection.BUGS_AND_FIXES,
            title=bug_title,
            content=f"Bug fix: {bug_title}",
            structured_data=template,
            tags=["bug_fix", severity, category]
        )
    
    def store_api_integration(self, service: str, status: str, **kwargs) -> str:
        """Store API integration memory"""
        template = create_api_integration_memory(
            agent=self.agent_context.agent_role,
            service=service,
            status=status,
            **kwargs
        )
        
        return self.store_memory(
            collection=MemoryCollection.API_INTEGRATION,
            title=f"{service} Integration",
            content=f"API integration for {service}: {status}",
            structured_data=template,
            tags=["api_integration", service.lower(), status]
        )
    
    def store_feature_development(self, feature_title: str, category: str, priority: str, **kwargs) -> str:
        """Store feature development memory"""
        template = create_feature_development_memory(
            agent=self.agent_context.agent_role,
            feature_title=feature_title,
            category=category,
            priority=priority,
            **kwargs
        )
        
        return self.store_memory(
            collection=MemoryCollection.DEVELOPMENT_PROGRESS,
            title=feature_title,
            content=f"Feature development: {feature_title}",
            structured_data=template,
            tags=["feature_development", category, priority]
        )
    
    def store_coordination_event(self, event_title: str, event_type: str,
                               target_agents: List[str], **kwargs) -> str:
        """Store agent coordination memory"""
        template = create_coordination_memory(
            agent=self.agent_context.agent_role,
            event_title=event_title,
            event_type=event_type,
            initiating_agent=self.agent_context.agent_role.value,
            target_agents=target_agents,
            **kwargs
        )
        
        return self.store_memory(
            collection=MemoryCollection.AGENT_COORDINATION,
            title=event_title,
            content=f"Agent coordination: {event_title}",
            structured_data=template,
            tags=["coordination", event_type] + target_agents
        )
    
    # Auto-Store Integration
    def monitor_file_changes(self, file_paths: List[str], content: str) -> List[str]:
        """Monitor file changes and auto-store relevant memories"""
        templates = self.activity_monitor.monitor_file_changes(
            self.agent_context.agent_role,
            self.agent_context.session_id,
            file_paths,
            content
        )
        
        stored_ids = []
        for template_data in templates:
            try:
                memory_id = self.store_memory(
                    collection=template_data["collection"],
                    title=template_data["template"].get("decision", {}).get("title", "Auto-detected change"),
                    content=f"Auto-detected: {content[:200]}...",
                    structured_data=template_data["template"],
                    tags=["auto_detected", template_data["trigger_name"]]
                )
                stored_ids.append(memory_id)
            except Exception as e:
                print(f"Failed to store auto-detected memory: {e}")
        
        return stored_ids
    
    def monitor_error_detection(self, error_content: str, file_paths: List[str] = None) -> List[str]:
        """Monitor error detection and auto-store bug memories"""
        templates = self.activity_monitor.monitor_error_detection(
            self.agent_context.agent_role,
            self.agent_context.session_id,
            error_content,
            file_paths or []
        )
        
        stored_ids = []
        for template_data in templates:
            try:
                memory_id = self.store_memory(
                    collection=template_data["collection"],
                    title=template_data["template"].get("bug_identification", {}).get("title", "Auto-detected error"),
                    content=error_content,
                    structured_data=template_data["template"],
                    tags=["auto_detected", "error", template_data["trigger_name"]]
                )
                stored_ids.append(memory_id)
            except Exception as e:
                print(f"Failed to store auto-detected error: {e}")
        
        return stored_ids
    
    def monitor_solution_implementation(self, solution_content: str, file_paths: List[str]) -> List[str]:
        """Monitor solution implementation and auto-store fix memories"""
        templates = self.activity_monitor.monitor_solution_implementation(
            self.agent_context.agent_role,
            self.agent_context.session_id,
            solution_content,
            file_paths
        )
        
        stored_ids = []
        for template_data in templates:
            try:
                memory_id = self.store_memory(
                    collection=template_data["collection"],
                    title=template_data["template"].get("solution", {}).get("approach", "Solution implemented"),
                    content=solution_content,
                    structured_data=template_data["template"],
                    tags=["auto_detected", "solution", template_data["trigger_name"]]
                )
                stored_ids.append(memory_id)
            except Exception as e:
                print(f"Failed to store auto-detected solution: {e}")
        
        return stored_ids
    
    # Agent Handoff Operations
    def handoff_to_agent(self, target_agent: AgentRole, task_description: str,
                        completed_work: List[str], next_steps: List[str],
                        priority: str = "medium", **kwargs) -> Dict[str, Any]:
        """Initiate handoff to another agent"""
        if target_agent == AgentRole.CLAUDE:
            response = self.handoff_helper.handoff_to_claude(
                task_description, completed_work, next_steps, priority, **kwargs
            )
        elif target_agent == AgentRole.GEMINI:
            response = self.handoff_helper.handoff_to_gemini(
                task_description, completed_work, next_steps, priority, **kwargs
            )
        elif target_agent == AgentRole.CASCADE:
            response = self.handoff_helper.handoff_to_cascade(
                task_description, completed_work, next_steps, priority, **kwargs
            )
        else:
            raise ValueError(f"Unknown target agent: {target_agent}")
        
        return {
            "handoff_id": response.handoff_id,
            "status": response.status.value,
            "message": response.message,
            "estimated_completion": response.estimated_completion
        }
    
    def get_pending_handoffs(self) -> List[Dict[str, Any]]:
        """Get handoffs pending for current agent"""
        return self.handoff_helper.get_my_pending_handoffs()
    
    def acknowledge_handoff(self, handoff_id: str, message: str = "") -> Dict[str, Any]:
        """Acknowledge a handoff"""
        response = self.handoff_helper.acknowledge_handoff(handoff_id, message)
        return {
            "handoff_id": handoff_id,
            "status": response.status.value,
            "message": response.message
        }
    
    def complete_handoff(self, handoff_id: str, summary: str, 
                        outcomes: Dict[str, Any] = None) -> Dict[str, Any]:
        """Complete a handoff"""
        response = self.handoff_helper.complete_handoff(handoff_id, summary, outcomes or {})
        return {
            "handoff_id": handoff_id,
            "status": response.status.value,
            "message": response.message
        }
    
    # Query Shortcuts for Agents
    def get_context_for_session(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get full context for current or specified session"""
        target_session = session_id or self.agent_context.session_id
        return self.common_queries.get_session_context(target_session, limit=50)
    
    def find_similar_bugs(self, description: str) -> List[Dict[str, Any]]:
        """Find similar bugs or issues"""
        return self.common_queries.search_similar_issues(description, limit=10)
    
    def get_api_status(self, service: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get API integration status"""
        return self.common_queries.get_api_integration_status(service, limit=15)
    
    def get_current_progress(self) -> List[Dict[str, Any]]:
        """Get current development progress"""
        return self.common_queries.get_current_development_progress(
            self.agent_context.agent_role, limit=10
        )
    
    def get_recent_handoffs(self, days: int = 3) -> List[Dict[str, Any]]:
        """Get recent agent handoffs"""
        return self.common_queries.get_recent_agent_handoffs(days=days)
    
    # System Health and Validation
    def get_system_health(self) -> Dict[str, Any]:
        """Get current system health"""
        return run_system_check(self.session)
    
    def validate_memories(self, memory_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Validate specific memories or run system validation"""
        if memory_ids:
            # Validate specific memories
            issues = []
            for memory_id in memory_ids:
                entry = self.session.query(MemoryEntryModel).filter_by(id=memory_id).first()
                if entry:
                    entry_issues = self.validator.validate_memory_entry(entry)
                    issues.extend(entry_issues)
            
            return {
                "validated_count": len(memory_ids),
                "issues_found": len(issues),
                "issues": [
                    {
                        "id": issue.id,
                        "severity": issue.severity.value,
                        "title": issue.title,
                        "description": issue.description
                    } for issue in issues
                ]
            }
        else:
            # Run full system validation
            report = self.validator.run_full_validation()
            return report.summary()
    
    # Utility Methods
    def _get_collection_id(self, collection: MemoryCollection) -> str:
        """Get collection ID from database"""
        from .initialization import MemoryCollectionModel
        collection_model = self.session.query(MemoryCollectionModel).filter_by(
            name=collection
        ).first()
        
        if collection_model:
            return collection_model.id
        else:
            raise ValueError(f"Collection {collection} not found")
    
    def get_agent_statistics(self) -> Dict[str, Any]:
        """Get statistics for current agent"""
        # Memory counts by collection
        collection_stats = {}
        for collection in self.agent_context.focus_areas:
            count = self.session.query(MemoryEntryModel).filter(
                MemoryEntryModel.agent_role == self.agent_context.agent_role,
                MemoryEntryModel.collection_id == self._get_collection_id(collection)
            ).count()
            collection_stats[collection.value] = count
        
        # Recent activity
        recent_cutoff = datetime.utcnow() - timedelta(days=7)
        recent_count = self.session.query(MemoryEntryModel).filter(
            MemoryEntryModel.agent_role == self.agent_context.agent_role,
            MemoryEntryModel.created_at >= recent_cutoff
        ).count()
        
        # Handoff statistics
        from .initialization import CrossAgentHandoffModel
        handoffs_sent = self.session.query(CrossAgentHandoffModel).filter_by(
            from_agent=self.agent_context.agent_role
        ).count()
        
        handoffs_received = self.session.query(CrossAgentHandoffModel).filter_by(
            to_agent=self.agent_context.agent_role
        ).count()
        
        return {
            "agent_role": self.agent_context.agent_role.value,
            "session_id": self.agent_context.session_id,
            "collection_stats": collection_stats,
            "recent_activity_7d": recent_count,
            "total_memories": sum(collection_stats.values()),
            "handoffs_sent": handoffs_sent,
            "handoffs_received": handoffs_received
        }


# Factory functions for easy client creation
def create_claude_client(session: Session, session_id: str, task: Optional[str] = None) -> ReAgentMemoryClient:
    """Create memory client for Claude agent"""
    context = AgentContext.create_claude_context(session_id, task)
    return ReAgentMemoryClient(session, context)


def create_cascade_client(session: Session, session_id: str, task: Optional[str] = None) -> ReAgentMemoryClient:
    """Create memory client for Cascade agent"""
    context = AgentContext.create_cascade_context(session_id, task)
    return ReAgentMemoryClient(session, context)


def create_gemini_client(session: Session, session_id: str, task: Optional[str] = None) -> ReAgentMemoryClient:
    """Create memory client for Gemini agent"""
    context = AgentContext.create_gemini_context(session_id, task)
    return ReAgentMemoryClient(session, context)


def initialize_memory_system_complete(session: Session) -> Dict[str, Any]:
    """Initialize complete memory system"""
    return initialize_memory_system(session)


# CLI Integration Helper
class MemorySystemCLI:
    """CLI helper for memory system operations"""
    
    @staticmethod
    def parse_command(command: str, args: List[str]) -> Dict[str, Any]:
        """Parse memory CLI commands"""
        if command == "cipher_memory_search":
            return {
                "action": "search",
                "query": args[0] if args else "",
                "collection": args[1] if len(args) > 1 else None,
                "limit": int(args[2]) if len(args) > 2 else 10
            }
        
        elif command == "cipher_extract_and_operate_memory":
            return {
                "action": "store",
                "content": args[0] if args else "",
                "collection": args[1] if len(args) > 1 else None
            }
        
        else:
            return {"action": "unknown", "command": command}
    
    @staticmethod
    def execute_command(client: ReAgentMemoryClient, parsed_command: Dict[str, Any]) -> Dict[str, Any]:
        """Execute parsed memory command"""
        action = parsed_command.get("action")
        
        if action == "search":
            return client.search_memories(
                query=parsed_command.get("query", ""),
                collections=[MemoryCollection(parsed_command["collection"])] if parsed_command.get("collection") else None,
                limit=parsed_command.get("limit", 10)
            )
        
        elif action == "store":
            # Simple content storage - would need more sophisticated parsing for structured data
            memory_id = client.store_memory(
                collection=MemoryCollection(parsed_command.get("collection", "development_progress")),
                title="CLI Memory Entry",
                content=parsed_command.get("content", ""),
                tags=["cli_entry"]
            )
            return {"memory_id": memory_id, "status": "stored"}
        
        else:
            return {"error": f"Unknown action: {action}"}