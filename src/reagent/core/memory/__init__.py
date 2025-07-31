"""
ByteRover Memory Layer Integration for ReAgent Sydney

This module provides the memory layer integration using ByteRover SDK
to enable cross-agent memory coordination between Cascade IDE, Claude CLI,
and Gemini CLI agents.
"""

from .client import ByteRoverMemoryClient
from .hooks import MemoryHooks
from .coordinator import AgentMemoryCoordinator
from .schemas import (
    MemoryEntry, 
    MemoryCollection, 
    AgentContext,
    AgentRole,
    MemorySearchQuery,
    MemorySearchResult,
    CrossAgentHandoff
)

__all__ = [
    "ByteRoverMemoryClient",
    "MemoryHooks", 
    "AgentMemoryCoordinator",
    "MemoryEntry",
    "MemoryCollection",
    "AgentContext",
    "AgentRole",
    "MemorySearchQuery",
    "MemorySearchResult",
    "CrossAgentHandoff"
]