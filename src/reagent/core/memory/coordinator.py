"""
Agent Memory Coordinator for ReAgent Sydney

Coordinates memory operations between agents and provides
unified memory interface for the multi-agent system.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import uuid

from .client import ByteRoverMemoryClient
from .hooks import MemoryHooks
from .schemas import (
    AgentContext, 
    AgentRole, 
    MemoryEntry,
    MemoryCollection,
    MemorySearchQuery,
    CrossAgentHandoff
)

logger = logging.getLogger(__name__)


class AgentMemoryCoordinator:
    """Coordinates memory operations between ReAgent agents"""
    
    def __init__(
        self,
        workspace_key: str = "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
        byterover_url: str = "https://mcp.byterover.dev"
    ):
        self.workspace_key = workspace_key
        self.memory_client = ByteRoverMemoryClient(
            base_url=byterover_url,
            workspace_key=workspace_key
        )
        self.memory_hooks = MemoryHooks(self.memory_client)
        self._active_sessions: Dict[str, AgentContext] = {}
        self._handoff_queue: List[CrossAgentHandoff] = []
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.memory_client.__aenter__()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.memory_client.__aexit__(exc_type, exc_val, exc_tb)
    
    async def start_agent_session(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None
    ) -> str:
        """Start a new agent session with memory context"""
        session_id = str(uuid.uuid4())
        
        # Create appropriate context based on agent role
        if agent_role == AgentRole.CLAUDE:
            context = AgentContext.create_claude_context(session_id, task_description)
        elif agent_role == AgentRole.CASCADE:
            context = AgentContext.create_cascade_context(session_id, task_description)
        elif agent_role == AgentRole.GEMINI:
            context = AgentContext.create_gemini_context(session_id, task_description)
        else:
            raise ValueError(f"Unknown agent role: {agent_role}")
        
        self._active_sessions[session_id] = context
        self.memory_hooks.push_context(context)
        
        # Store session start memory
        await self.memory_hooks.store_development_progress(
            milestone=f"Session Started - {agent_role.value}",
            progress_description=f"Started new {agent_role.value} session with task: {task_description or 'General development'}",
            completion_percentage=0,
            context={"session_start": True, "task_description": task_description}
        )
        
        logger.info(f"Started {agent_role.value} session: {session_id}")
        return session_id
    
    async def end_agent_session(self, session_id: str):
        """End an agent session"""
        if session_id in self._active_sessions:
            context = self._active_sessions[session_id]
            
            # Store session end memory
            await self.memory_hooks.store_development_progress(
                milestone=f"Session Ended - {context.agent_role.value}",
                progress_description=f"Ended {context.agent_role.value} session",
                completion_percentage=100,
                context={"session_end": True}
            )
            
            del self._active_sessions[session_id]
            self.memory_hooks.pop_context()
            logger.info(f"Ended {context.agent_role.value} session: {session_id}")
    
    async def get_session_context(self, session_id: str) -> Optional[AgentContext]:
        """Get context for a specific session"""
        return self._active_sessions.get(session_id)
    
    async def initiate_handoff(
        self,
        from_session: str,
        to_agent: AgentRole,
        handoff_type: str,
        context_description: str,
        current_state: Dict[str, Any],
        next_steps: List[str],
        priority: str = "medium"
    ) -> str:
        """Initiate handoff between agents"""
        from_context = self._active_sessions.get(from_session)
        if not from_context:
            raise ValueError(f"Session {from_session} not found")
        
        handoff = CrossAgentHandoff(
            from_agent=from_context.agent_role,
            to_agent=to_agent,
            handoff_type=handoff_type,
            context=context_description,
            current_state=current_state,
            next_steps=next_steps,
            priority=priority
        )
        
        # Store handoff in memory
        await self.memory_hooks.store_agent_handoff(handoff)
        
        # Add to handoff queue
        self._handoff_queue.append(handoff)
        
        logger.info(f"Initiated handoff: {from_context.agent_role.value} -> {to_agent.value}")
        return f"handoff_{uuid.uuid4()}"
    
    async def get_pending_handoffs(self, to_agent: AgentRole) -> List[CrossAgentHandoff]:
        """Get pending handoffs for a specific agent"""
        return [h for h in self._handoff_queue if h.to_agent == to_agent]
    
    async def acknowledge_handoff(self, handoff_id: str, new_session_id: str):
        """Acknowledge receipt of handoff by target agent"""
        # Remove from queue (simplified implementation)
        # In production, you'd match by proper handoff ID
        self._handoff_queue.clear()
        
        # Store acknowledgment
        if new_session_id in self._active_sessions:
            context = self._active_sessions[new_session_id]
            await self.memory_hooks.store_development_progress(
                milestone="Handoff Acknowledged",
                progress_description=f"Acknowledged handoff and started working on delegated task",
                completion_percentage=10,
                context={"handoff_acknowledged": True, "handoff_id": handoff_id}
            )
    
    async def search_memories(
        self,
        query: str,
        collections: Optional[List[MemoryCollection]] = None,
        agent_roles: Optional[List[AgentRole]] = None,
        limit: int = 10
    ) -> List[MemoryEntry]:
        """Search memories with filtering"""
        search_query = MemorySearchQuery(
            query=query,
            collections=collections,
            agent_roles=agent_roles,
            limit=limit
        )
        
        result = await self.memory_client.search_memories(search_query)
        return result.entries
    
    async def get_recent_context(
        self,
        agent_role: AgentRole,
        hours_back: int = 24,
        limit: int = 10
    ) -> List[MemoryEntry]:
        """Get recent context for an agent"""
        time_range = {
            "start": datetime.utcnow() - timedelta(hours=hours_back),
            "end": datetime.utcnow()
        }
        
        search_query = MemorySearchQuery(
            query=f"recent context for {agent_role.value}",
            agent_roles=[agent_role],
            time_range=time_range,
            limit=limit
        )
        
        result = await self.memory_client.search_memories(search_query)
        return result.entries
    
    async def get_related_memories(
        self,
        memory_id: str,
        limit: int = 5
    ) -> List[MemoryEntry]:
        """Get memories related to a specific memory"""
        # This would use the related_memories field in practice
        # For now, return empty list
        return []
    
    async def store_architectural_decision(
        self,
        decision: str,
        rationale: str,
        impact: str,
        files_affected: List[str] = None,
        context: Dict[str, Any] = None
    ):
        """Store architectural decision (convenience method)"""
        await self.memory_hooks.store_architectural_decision(
            decision, rationale, impact, files_affected, context
        )
    
    async def store_bug_fix(
        self,
        bug_description: str,
        root_cause: str,
        solution: str,
        files_modified: List[str] = None,
        test_results: str = None,
        context: Dict[str, Any] = None
    ):
        """Store bug fix (convenience method)"""
        await self.memory_hooks.store_bug_fix(
            bug_description, root_cause, solution, files_modified, test_results, context
        )
    
    async def store_api_integration_status(
        self,
        service_name: str,
        status: str,
        configuration: Dict[str, Any] = None,
        issues: List[str] = None,
        next_steps: List[str] = None,
        context: Dict[str, Any] = None
    ):
        """Store API integration status (convenience method)"""
        await self.memory_hooks.store_api_integration_status(
            service_name, status, configuration, issues, next_steps, context
        )
    
    async def store_development_progress(
        self,
        milestone: str,
        progress_description: str,
        completion_percentage: float = None,
        blockers: List[str] = None,
        next_tasks: List[str] = None,
        context: Dict[str, Any] = None
    ):
        """Store development progress (convenience method)"""
        await self.memory_hooks.store_development_progress(
            milestone, progress_description, completion_percentage, 
            blockers, next_tasks, context
        )
    
    async def health_check(self) -> Dict[str, Any]:
        """Check health of memory system"""
        byterover_healthy = await self.memory_client.health_check()
        
        return {
            "byterover_connected": byterover_healthy,
            "active_sessions": len(self._active_sessions),
            "pending_handoffs": len(self._handoff_queue),
            "memory_hooks_enabled": self.memory_hooks._enabled,
            "workspace_key": self.workspace_key[:20] + "..." if self.workspace_key else None
        }
    
    def get_memory_hooks(self) -> MemoryHooks:
        """Get memory hooks instance for decorators"""
        return self.memory_hooks