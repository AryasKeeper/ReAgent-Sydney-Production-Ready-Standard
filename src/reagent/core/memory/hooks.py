"""
Memory hooks for automatic memory capture in ReAgent agents

These hooks automatically capture critical events and store them
in ByteRover memory layer for cross-agent coordination.
"""

import asyncio
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from functools import wraps
import inspect

from .client import ByteRoverMemoryClient
from .schemas import (
    MemoryEntry, 
    MemoryCollection, 
    AgentContext,
    AgentRole,
    CrossAgentHandoff
)

logger = logging.getLogger(__name__)


class MemoryHooks:
    """Automatic memory capture hooks for ReAgent agents"""
    
    def __init__(self, memory_client: ByteRoverMemoryClient):
        self.memory_client = memory_client
        self._enabled = True
        self._context_stack: List[AgentContext] = []
    
    @property
    def current_context(self) -> Optional[AgentContext]:
        """Get current agent context"""
        return self._context_stack[-1] if self._context_stack else None
    
    def push_context(self, context: AgentContext):
        """Push new agent context onto stack"""
        self._context_stack.append(context)
        logger.debug(f"Pushed context for {context.agent_role.value}")
    
    def pop_context(self) -> Optional[AgentContext]:
        """Pop agent context from stack"""
        if self._context_stack:
            context = self._context_stack.pop()
            logger.debug(f"Popped context for {context.agent_role.value}")
            return context
        return None
    
    def enable(self):
        """Enable memory hooks"""
        self._enabled = True
        logger.info("Memory hooks enabled")
    
    def disable(self):
        """Disable memory hooks"""
        self._enabled = False
        logger.info("Memory hooks disabled")
    
    async def store_architectural_decision(
        self,
        decision: str,
        rationale: str,
        impact: str,
        files_affected: List[str] = None,
        context: Dict[str, Any] = None
    ):
        """Store architectural decision memory"""
        if not self._enabled or not self.current_context:
            return
        
        memory = MemoryEntry(
            collection=MemoryCollection.ARCHITECTURE,
            agent_role=self.current_context.agent_role,
            title=f"Architectural Decision: {decision}",
            content=f"""
Decision: {decision}

Rationale: {rationale}

Expected Impact: {impact}

Files Affected: {files_affected or []}
            """.strip(),
            context={
                "decision_type": "architectural",
                "files_affected": files_affected or [],
                "impact_assessment": impact,
                **(context or {})
            },
            tags=["architecture", "decision", f"agent_{self.current_context.agent_role.value}"]
        )
        
        await self.memory_client.store_memory(memory)
        logger.info(f"Stored architectural decision: {decision}")
    
    async def store_bug_fix(
        self,
        bug_description: str,
        root_cause: str,
        solution: str,
        files_modified: List[str] = None,
        test_results: str = None,
        context: Dict[str, Any] = None
    ):
        """Store bug fix memory"""
        if not self._enabled or not self.current_context:
            return
        
        memory = MemoryEntry(
            collection=MemoryCollection.BUGS_AND_FIXES,
            agent_role=self.current_context.agent_role,
            title=f"Bug Fix: {bug_description[:100]}...",
            content=f"""
Bug Description: {bug_description}

Root Cause: {root_cause}

Solution: {solution}

Files Modified: {files_modified or []}

Test Results: {test_results or "Not specified"}
            """.strip(),
            context={
                "bug_type": "fix",
                "files_modified": files_modified or [],
                "resolution_status": "resolved",
                "test_results": test_results,
                **(context or {})
            },
            tags=["bug_fix", "resolved", f"agent_{self.current_context.agent_role.value}"]
        )
        
        await self.memory_client.store_memory(memory)
        logger.info(f"Stored bug fix: {bug_description[:50]}...")
    
    async def store_api_integration_status(
        self,
        service_name: str,
        status: str,
        configuration: Dict[str, Any] = None,
        issues: List[str] = None,
        next_steps: List[str] = None,
        context: Dict[str, Any] = None
    ):
        """Store API integration status memory"""
        if not self._enabled or not self.current_context:
            return
        
        memory = MemoryEntry(
            collection=MemoryCollection.API_INTEGRATION,
            agent_role=self.current_context.agent_role,
            title=f"API Integration: {service_name} - {status}",
            content=f"""
Service: {service_name}
Status: {status}

Configuration:
{configuration or "Not specified"}

Issues:
{issues or "None reported"}

Next Steps:
{next_steps or "None specified"}
            """.strip(),
            context={
                "service_name": service_name,
                "integration_status": status,
                "configuration": configuration or {},
                "issues": issues or [],
                "next_steps": next_steps or [],
                **(context or {})
            },
            tags=["api_integration", service_name.lower(), status, f"agent_{self.current_context.agent_role.value}"]
        )
        
        await self.memory_client.store_memory(memory)
        logger.info(f"Stored API integration status: {service_name} - {status}")
    
    async def store_development_progress(
        self,
        milestone: str,
        progress_description: str,
        completion_percentage: float = None,
        blockers: List[str] = None,
        next_tasks: List[str] = None,
        context: Dict[str, Any] = None
    ):
        """Store development progress memory"""
        if not self._enabled or not self.current_context:
            return
        
        memory = MemoryEntry(
            collection=MemoryCollection.DEVELOPMENT_PROGRESS,
            agent_role=self.current_context.agent_role,
            title=f"Progress: {milestone}",
            content=f"""
Milestone: {milestone}

Progress Description: {progress_description}

Completion: {completion_percentage}%

Blockers: {blockers or "None"}

Next Tasks: {next_tasks or "Not specified"}
            """.strip(),
            context={
                "milestone": milestone,
                "completion_percentage": completion_percentage,
                "blockers": blockers or [],
                "next_tasks": next_tasks or [],
                **(context or {})
            },
            tags=["development_progress", "milestone", f"agent_{self.current_context.agent_role.value}"]
        )
        
        await self.memory_client.store_memory(memory)
        logger.info(f"Stored development progress: {milestone}")
    
    async def store_agent_handoff(self, handoff: CrossAgentHandoff):
        """Store agent handoff memory"""
        if not self._enabled:
            return
        
        await self.memory_client.store_handoff(handoff)
        logger.info(f"Stored agent handoff: {handoff.from_agent.value} -> {handoff.to_agent.value}")
    
    def auto_capture_errors(self, func):
        """Decorator to automatically capture errors as bug memories"""
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if self._enabled and self.current_context:
                    await self.store_bug_fix(
                        bug_description=f"Error in {func.__name__}: {str(e)}",
                        root_cause=f"Exception: {type(e).__name__}",
                        solution="Error captured automatically, needs investigation",
                        context={
                            "function_name": func.__name__,
                            "error_type": type(e).__name__,
                            "stack_trace": str(e),
                            "auto_captured": True
                        }
                    )
                raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if self._enabled and self.current_context:
                    # Schedule async memory storage
                    asyncio.create_task(self.store_bug_fix(
                        bug_description=f"Error in {func.__name__}: {str(e)}",
                        root_cause=f"Exception: {type(e).__name__}",
                        solution="Error captured automatically, needs investigation",
                        context={
                            "function_name": func.__name__,
                            "error_type": type(e).__name__,
                            "stack_trace": str(e),
                            "auto_captured": True
                        }
                    ))
                raise
        
        # Return appropriate wrapper based on function type
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    def auto_capture_progress(self, milestone: str):
        """Decorator to automatically capture progress milestones"""
        def decorator(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                start_time = datetime.utcnow()
                try:
                    result = await func(*args, **kwargs)
                    if self._enabled and self.current_context:
                        duration = (datetime.utcnow() - start_time).total_seconds()
                        await self.store_development_progress(
                            milestone=milestone,
                            progress_description=f"Completed {func.__name__} successfully",
                            completion_percentage=100,
                            context={
                                "function_name": func.__name__,
                                "execution_time_seconds": duration,
                                "auto_captured": True
                            }
                        )
                    return result
                except Exception as e:
                    if self._enabled and self.current_context:
                        duration = (datetime.utcnow() - start_time).total_seconds()
                        await self.store_development_progress(
                            milestone=milestone,
                            progress_description=f"Failed {func.__name__}: {str(e)}",
                            completion_percentage=0,
                            blockers=[str(e)],
                            context={
                                "function_name": func.__name__,
                                "execution_time_seconds": duration,
                                "auto_captured": True,
                                "failed": True
                            }
                        )
                    raise
            
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                start_time = datetime.utcnow()
                try:
                    result = func(*args, **kwargs)
                    if self._enabled and self.current_context:
                        duration = (datetime.utcnow() - start_time).total_seconds()
                        asyncio.create_task(self.store_development_progress(
                            milestone=milestone,
                            progress_description=f"Completed {func.__name__} successfully",
                            completion_percentage=100,
                            context={
                                "function_name": func.__name__,
                                "execution_time_seconds": duration,
                                "auto_captured": True
                            }
                        ))
                    return result
                except Exception as e:
                    if self._enabled and self.current_context:
                        duration = (datetime.utcnow() - start_time).total_seconds()
                        asyncio.create_task(self.store_development_progress(
                            milestone=milestone,
                            progress_description=f"Failed {func.__name__}: {str(e)}",
                            completion_percentage=0,
                            blockers=[str(e)],
                            context={
                                "function_name": func.__name__,
                                "execution_time_seconds": duration,
                                "auto_captured": True,
                                "failed": True
                            }
                        ))
                    raise
            
            # Return appropriate wrapper based on function type
            if inspect.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator