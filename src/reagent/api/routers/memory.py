"""
FastAPI endpoints for ByteRover memory layer operations
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
import logging

from ...core.memory import (
    AgentMemoryCoordinator,
    AgentRole,
    MemoryCollection,
    MemoryEntry,
    CrossAgentHandoff
)
from ...core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/memory", tags=["memory"])

# Global memory coordinator instance
_memory_coordinator: Optional[AgentMemoryCoordinator] = None


async def get_memory_coordinator() -> AgentMemoryCoordinator:
    """Dependency to get memory coordinator instance"""
    global _memory_coordinator
    
    if _memory_coordinator is None:
        _memory_coordinator = AgentMemoryCoordinator(
            workspace_key=settings.byterover.workspace_key,
            byterover_url=settings.byterover.api_url
        )
        await _memory_coordinator.__aenter__()
    
    return _memory_coordinator


@router.post("/sessions/start")
async def start_agent_session(
    agent_role: str,
    task_description: Optional[str] = None,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Start a new agent memory session"""
    try:
        # Validate agent role
        try:
            role = AgentRole(agent_role.lower())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid agent role: {agent_role}")
        
        session_id = await memory_coordinator.start_agent_session(role, task_description)
        
        return {
            "status": "success",
            "session_id": session_id,
            "agent_role": role.value,
            "task_description": task_description
        }
        
    except Exception as e:
        logger.error(f"Error starting agent session: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions/{session_id}/end")
async def end_agent_session(
    session_id: str,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """End an agent memory session"""
    try:
        await memory_coordinator.end_agent_session(session_id)
        
        return {
            "status": "success",
            "session_id": session_id,
            "message": "Session ended successfully"
        }
        
    except Exception as e:
        logger.error(f"Error ending agent session: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}/context")
async def get_session_context(
    session_id: str,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Get context for a specific session"""
    try:
        context = await memory_coordinator.get_session_context(session_id)
        
        if not context:
            raise HTTPException(status_code=404, detail="Session not found")
        
        return {
            "status": "success",
            "context": {
                "agent_role": context.agent_role.value,
                "session_id": context.session_id,
                "workspace_key": context.workspace_key[:20] + "..." if context.workspace_key else None,
                "current_task": context.current_task,
                "focus_areas": [area.value for area in context.focus_areas]
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting session context: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search")
async def search_memories(
    query: str,
    collections: Optional[List[str]] = None,
    agent_roles: Optional[List[str]] = None,
    limit: int = 10,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Search memories"""
    try:
        # Validate collections
        memory_collections = None
        if collections:
            try:
                memory_collections = [MemoryCollection(c) for c in collections]
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"Invalid collection: {e}")
        
        # Validate agent roles
        validated_roles = None
        if agent_roles:
            try:
                validated_roles = [AgentRole(r.lower()) for r in agent_roles]
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"Invalid agent role: {e}")
        
        memories = await memory_coordinator.search_memories(
            query=query,
            collections=memory_collections,
            agent_roles=validated_roles,
            limit=limit
        )
        
        return {
            "status": "success",
            "memories": [
                {
                    "id": m.id,
                    "collection": m.collection.value,
                    "agent_role": m.agent_role.value,
                    "title": m.title,
                    "content": m.content,
                    "timestamp": m.timestamp.isoformat(),
                    "tags": m.tags,
                    "context": m.context
                }
                for m in memories
            ],
            "count": len(memories)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error searching memories: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/context/{agent_role}/recent")
async def get_recent_context(
    agent_role: str,
    hours_back: int = 24,
    limit: int = 10,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Get recent context for an agent"""
    try:
        # Validate agent role
        try:
            role = AgentRole(agent_role.lower())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid agent role: {agent_role}")
        
        memories = await memory_coordinator.get_recent_context(
            agent_role=role,
            hours_back=hours_back,
            limit=limit
        )
        
        return {
            "status": "success",
            "agent_role": role.value,
            "hours_back": hours_back,
            "memories": [
                {
                    "id": m.id,
                    "collection": m.collection.value,
                    "title": m.title,
                    "content": m.content,
                    "timestamp": m.timestamp.isoformat(),
                    "tags": m.tags
                }
                for m in memories
            ],
            "count": len(memories)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting recent context: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/handoff")
async def initiate_handoff(
    from_session: str,
    to_agent: str,
    handoff_type: str,
    context_description: str,
    current_state: Dict[str, Any],
    next_steps: List[str],
    priority: str = "medium",
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Initiate handoff between agents"""
    try:
        # Validate target agent
        try:
            target_agent = AgentRole(to_agent.lower())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid target agent: {to_agent}")
        
        # Validate priority
        if priority not in ["low", "medium", "high"]:
            raise HTTPException(status_code=400, detail="Priority must be 'low', 'medium', or 'high'")
        
        handoff_id = await memory_coordinator.initiate_handoff(
            from_session=from_session,
            to_agent=target_agent,
            handoff_type=handoff_type,
            context_description=context_description,
            current_state=current_state,
            next_steps=next_steps,
            priority=priority
        )
        
        return {
            "status": "success",
            "handoff_id": handoff_id,
            "to_agent": target_agent.value,
            "priority": priority
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error initiating handoff: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/handoffs/{agent_role}")
async def get_pending_handoffs(
    agent_role: str,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Get pending handoffs for an agent"""
    try:
        # Validate agent role
        try:
            role = AgentRole(agent_role.lower())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid agent role: {agent_role}")
        
        handoffs = await memory_coordinator.get_pending_handoffs(role)
        
        return {
            "status": "success",
            "agent_role": role.value,
            "handoffs": [
                {
                    "from_agent": h.from_agent.value,
                    "handoff_type": h.handoff_type,
                    "context": h.context,
                    "current_state": h.current_state,
                    "next_steps": h.next_steps,
                    "priority": h.priority,
                    "timestamp": h.timestamp.isoformat()
                }
                for h in handoffs
            ],
            "count": len(handoffs)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting pending handoffs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/decisions/architectural")
async def store_architectural_decision(
    decision: str,
    rationale: str,
    impact: str,
    files_affected: Optional[List[str]] = None,
    context: Optional[Dict[str, Any]] = None,
    background_tasks: BackgroundTasks,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Store architectural decision"""
    try:
        # Store asynchronously in background
        background_tasks.add_task(
            memory_coordinator.store_architectural_decision,
            decision, rationale, impact, files_affected, context
        )
        
        return {
            "status": "success",
            "message": "Architectural decision stored",
            "decision": decision
        }
        
    except Exception as e:
        logger.error(f"Error storing architectural decision: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/fixes/bug")
async def store_bug_fix(
    bug_description: str,
    root_cause: str,
    solution: str,
    files_modified: Optional[List[str]] = None,
    test_results: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
    background_tasks: BackgroundTasks,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Store bug fix"""
    try:
        # Store asynchronously in background
        background_tasks.add_task(
            memory_coordinator.store_bug_fix,
            bug_description, root_cause, solution, files_modified, test_results, context
        )
        
        return {
            "status": "success",
            "message": "Bug fix stored",
            "bug_description": bug_description[:100] + "..." if len(bug_description) > 100 else bug_description
        }
        
    except Exception as e:
        logger.error(f"Error storing bug fix: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/integrations/api")
async def store_api_integration_status(
    service_name: str,
    status: str,
    configuration: Optional[Dict[str, Any]] = None,
    issues: Optional[List[str]] = None,
    next_steps: Optional[List[str]] = None,
    context: Optional[Dict[str, Any]] = None,
    background_tasks: BackgroundTasks,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Store API integration status"""
    try:
        # Store asynchronously in background
        background_tasks.add_task(
            memory_coordinator.store_api_integration_status,
            service_name, status, configuration, issues, next_steps, context
        )
        
        return {
            "status": "success",
            "message": "API integration status stored",
            "service_name": service_name,
            "integration_status": status
        }
        
    except Exception as e:
        logger.error(f"Error storing API integration status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/progress")
async def store_development_progress(
    milestone: str,
    progress_description: str,
    completion_percentage: Optional[float] = None,
    blockers: Optional[List[str]] = None,
    next_tasks: Optional[List[str]] = None,
    context: Optional[Dict[str, Any]] = None,
    background_tasks: BackgroundTasks,
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Store development progress"""
    try:
        # Store asynchronously in background
        background_tasks.add_task(
            memory_coordinator.store_development_progress,
            milestone, progress_description, completion_percentage, 
            blockers, next_tasks, context
        )
        
        return {
            "status": "success",
            "message": "Development progress stored",
            "milestone": milestone,
            "completion": completion_percentage
        }
        
    except Exception as e:
        logger.error(f"Error storing development progress: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def memory_health_check(
    memory_coordinator: AgentMemoryCoordinator = Depends(get_memory_coordinator)
):
    """Check health of memory system"""
    try:
        health_status = await memory_coordinator.health_check()
        
        # Determine overall health
        overall_healthy = health_status.get("byterover_connected", False)
        
        return JSONResponse(
            status_code=200 if overall_healthy else 503,
            content={
                "status": "healthy" if overall_healthy else "unhealthy",
                "details": health_status
            }
        )
        
    except Exception as e:
        logger.error(f"Error checking memory health: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )