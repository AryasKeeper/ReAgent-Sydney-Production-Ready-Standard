"""
Memory schemas for ByteRover integration
"""

from typing import Dict, List, Optional, Any, Literal
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


class AgentRole(str, Enum):
    """Agent roles in the ReAgent development stack"""
    CASCADE = "cascade"  # Senior Overseeing Developer
    CLAUDE = "claude"    # Frontline Hands-On Developer
    GEMINI = "gemini"    # Senior Debugging & Optimization Engineer


class MemoryCollection(str, Enum):
    """Memory collection types based on ReAgent Cipher Memory Protocols"""
    ARCHITECTURE = "architecture"
    BUGS_AND_FIXES = "bugs_and_fixes"
    API_INTEGRATION = "api_integration"
    DEVELOPMENT_PROGRESS = "development_progress"
    AGENT_COORDINATION = "agent_coordination"


class MemoryEntry(BaseModel):
    """Individual memory entry for ByteRover storage"""
    id: Optional[str] = None
    collection: MemoryCollection
    agent_role: AgentRole
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    title: str
    content: str
    context: Dict[str, Any] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    related_memories: List[str] = Field(default_factory=list)
    workspace_key: str = "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c"
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AgentContext(BaseModel):
    """Agent context for memory operations"""
    agent_role: AgentRole
    session_id: str
    workspace_key: str = "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c"
    current_task: Optional[str] = None
    focus_areas: List[MemoryCollection] = Field(default_factory=list)
    
    @classmethod
    def create_claude_context(cls, session_id: str, task: Optional[str] = None) -> "AgentContext":
        """Create context for Claude CLI agent"""
        return cls(
            agent_role=AgentRole.CLAUDE,
            session_id=session_id,
            current_task=task,
            focus_areas=[
                MemoryCollection.DEVELOPMENT_PROGRESS,
                MemoryCollection.BUGS_AND_FIXES,
                MemoryCollection.API_INTEGRATION,
                MemoryCollection.AGENT_COORDINATION
            ]
        )
    
    @classmethod 
    def create_cascade_context(cls, session_id: str, task: Optional[str] = None) -> "AgentContext":
        """Create context for Cascade IDE agent"""
        return cls(
            agent_role=AgentRole.CASCADE,
            session_id=session_id,
            current_task=task,
            focus_areas=[
                MemoryCollection.ARCHITECTURE,
                MemoryCollection.AGENT_COORDINATION,
                MemoryCollection.DEVELOPMENT_PROGRESS
            ]
        )
    
    @classmethod
    def create_gemini_context(cls, session_id: str, task: Optional[str] = None) -> "AgentContext":
        """Create context for Gemini CLI agent"""
        return cls(
            agent_role=AgentRole.GEMINI,
            session_id=session_id,
            current_task=task,
            focus_areas=[
                MemoryCollection.ARCHITECTURE,
                MemoryCollection.BUGS_AND_FIXES,
                MemoryCollection.DEVELOPMENT_PROGRESS
            ]
        )


class MemorySearchQuery(BaseModel):
    """Search query for memory retrieval"""
    query: str
    collections: Optional[List[MemoryCollection]] = None
    agent_roles: Optional[List[AgentRole]] = None
    limit: int = 10
    include_context: bool = True
    time_range: Optional[Dict[str, datetime]] = None


class MemorySearchResult(BaseModel):
    """Result of memory search operation"""
    entries: List[MemoryEntry]
    total_count: int
    query_time_ms: float
    relevance_scores: Optional[List[float]] = None


class CrossAgentHandoff(BaseModel):
    """Cross-agent handoff context"""
    from_agent: AgentRole
    to_agent: AgentRole
    handoff_type: Literal["completion", "escalation", "coordination"]
    context: str
    current_state: Dict[str, Any]
    next_steps: List[str]
    priority: Literal["low", "medium", "high"] = "medium"
    timestamp: datetime = Field(default_factory=datetime.utcnow)