"""
ReAgent Cipher Memory System
Comprehensive memory protocols for cross-agent coordination and context preservation
"""

# Legacy ByteRover compatibility imports
from .client import ByteRoverMemoryClient
from .hooks import MemoryHooks
from .coordinator import AgentMemoryCoordinator

# New Cipher Memory System imports
from .schemas import (
    AgentRole, MemoryCollection, MemoryEntry, AgentContext,
    MemorySearchQuery, MemorySearchResult, CrossAgentHandoff
)

from .initialization import (
    MemoryCollectionModel, MemoryEntryModel, CrossAgentHandoffModel,
    AutoStoreTriggerModel, MemoryQueryLogModel,
    MemoryCollectionInitializer, create_memory_tables, initialize_memory_system
)

from .templates import (
    MemoryTemplate, ArchitecturalDecisionTemplate, BugFixTemplate,
    APIIntegrationTemplate, FeatureDevelopmentTemplate, AgentCoordinationTemplate,
    MemoryTemplateValidator, Priority, Status,
    create_architecture_memory, create_bug_fix_memory, create_api_integration_memory,
    create_feature_development_memory, create_coordination_memory
)

from .triggers import (
    TriggerEventType, TriggerEvent, TriggerPattern, AutoStoreTriggerEngine,
    AgentActivityMonitor, create_auto_store_system
)

from .query_engine import (
    QueryType, SortOrder, QueryOptimization, MemoryQueryBuilder,
    MemoryQueryEngine, CommonQueries, create_query_engine
)

from .handoff_protocols import (
    HandoffType, HandoffStatus, HandoffPriority, HandoffContext,
    HandoffRequest, HandoffResponse, AgentCapabilityMatrix,
    HandoffProtocolEngine, AgentHandoffHelper, create_handoff_system
)

from .validation import (
    ValidationSeverity, ValidationCategory, ValidationIssue, ValidationReport,
    MemoryValidator, MemoryHealthMonitor, create_validation_system,
    run_system_check, run_full_validation
)

from .client import (
    ReAgentMemoryClient, MemorySystemCLI,
    create_claude_client, create_cascade_client, create_gemini_client,
    initialize_memory_system_complete
)

# Expose Cipher provider factory when available
try:
    from .cipher_provider import CipherMemoryProvider  # noqa: F401
except Exception:
    CipherMemoryProvider = None  # type: ignore


# Legacy compatibility
__all__ = [
    # Core schemas
    "AgentRole", "MemoryCollection", "MemoryEntry", "AgentContext",
    "MemorySearchQuery", "MemorySearchResult", "CrossAgentHandoff",
    
    # Database models
    "MemoryCollectionModel", "MemoryEntryModel", "CrossAgentHandoffModel",
    "AutoStoreTriggerModel", "MemoryQueryLogModel",
    
    # Templates
    "MemoryTemplate", "ArchitecturalDecisionTemplate", "BugFixTemplate",
    "APIIntegrationTemplate", "FeatureDevelopmentTemplate", "AgentCoordinationTemplate",
    "MemoryTemplateValidator", "Priority", "Status",
    
    # Template factory functions
    "create_architecture_memory", "create_bug_fix_memory", "create_api_integration_memory",
    "create_feature_development_memory", "create_coordination_memory",
    
    # Triggers
    "TriggerEventType", "TriggerEvent", "TriggerPattern", "AutoStoreTriggerEngine",
    "AgentActivityMonitor",
    
    # Query engine
    "QueryType", "SortOrder", "MemoryQueryBuilder", "MemoryQueryEngine", "CommonQueries",
    
    # Handoffs
    "HandoffType", "HandoffStatus", "HandoffPriority", "HandoffContext",
    "HandoffRequest", "HandoffResponse", "HandoffProtocolEngine", "AgentHandoffHelper",
    
    # Validation
    "ValidationSeverity", "ValidationCategory", "ValidationIssue", "ValidationReport",
    "MemoryValidator", "MemoryHealthMonitor",
    
    # Main client
    "ReAgentMemoryClient", "MemorySystemCLI",
    
    # Factory functions
    "create_claude_client", "create_cascade_client", "create_gemini_client",
    "create_auto_store_system", "create_query_engine", "create_handoff_system",
    "create_validation_system",
    
    # Initialization functions
    "create_memory_tables", "initialize_memory_system", "initialize_memory_system_complete",
    "run_system_check", "run_full_validation"
]


# Version information
__version__ = "1.0.0"
__author__ = "ReAgent Development Team"
__description__ = "Cipher Memory Protocols for ReAgent Agentic Development Stack"


def get_version_info():
    """Get version and component information"""
    return {
        "version": __version__,
        "author": __author__,
        "description": __description__,
        "components": {
            "schemas": "Core data schemas and agent contexts",
            "initialization": "Database setup and collection initialization", 
            "templates": "Structured memory templates with validation",
            "triggers": "Auto-store triggers and activity monitoring",
            "query_engine": "Advanced memory search and retrieval",
            "handoff_protocols": "Cross-agent handoff coordination",
            "validation": "Memory validation and consistency checking",
            "client": "Unified memory system client interface"
        },
        "supported_agents": ["Claude", "Gemini", "Cascade"],
        "memory_collections": [
            "Architecture", "Bugs and Fixes", "API Integration",
            "Development Progress", "Agent Coordination"
        ]
    }


# Quick setup function for new installations
def quick_setup(session, agent_role: str = "claude", session_id: str = "default") -> 'ReAgentMemoryClient':
    """
    Quick setup for ReAgent Memory System
    
    Args:
        session: SQLAlchemy session
        agent_role: Agent role ("claude", "gemini", "cascade")
        session_id: Session identifier
    
    Returns:
        Configured memory client ready for use
    """
    # Initialize database tables
    from sqlalchemy import create_engine
    engine = session.get_bind()
    create_memory_tables(engine)
    
    # Initialize memory system
    init_result = initialize_memory_system(session)
    
    # Create appropriate client
    if agent_role.lower() == "claude":
        client = create_claude_client(session, session_id)
    elif agent_role.lower() == "gemini":
        client = create_gemini_client(session, session_id)
    elif agent_role.lower() == "cascade":
        client = create_cascade_client(session, session_id)
    else:
        raise ValueError(f"Unknown agent role: {agent_role}")
    
    return client


# Health check function
def health_check(session) -> dict:
    """
    Quick health check of memory system
    
    Args:
        session: SQLAlchemy session
    
    Returns:
        Health status dictionary
    """
    return run_system_check(session)