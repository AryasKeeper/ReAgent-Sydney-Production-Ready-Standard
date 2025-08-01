"""
ReAgent Cipher Memory Collections Initialization
Database schema and collection setup for structured memory protocols
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from sqlalchemy import (
    Column, String, Text, DateTime, JSON, Integer, 
    ForeignKey, Index, Boolean, Float, Enum as SQLEnum
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from sqlalchemy.dialects.postgresql import UUID, ARRAY
import uuid
from enum import Enum

from .schemas import AgentRole, MemoryCollection

Base = declarative_base()


class MemoryCollectionModel(Base):
    """Memory collection metadata and configuration"""
    __tablename__ = "memory_collections"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(SQLEnum(MemoryCollection), unique=True, nullable=False)
    display_name = Column(String(100), nullable=False)
    description = Column(Text)
    retention_days = Column(Integer)  # None for permanent retention
    primary_agents = Column(ARRAY(SQLEnum(AgentRole)))
    auto_store_enabled = Column(Boolean, default=True)
    schema_version = Column(String(10), default="1.0")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    entries = relationship("MemoryEntryModel", back_populates="collection_ref")
    triggers = relationship("AutoStoreTriggerModel", back_populates="collection_ref")
    
    __table_args__ = (
        Index('idx_memory_collections_name', 'name'),
    )


class MemoryEntryModel(Base):
    """Individual memory entries with structured data"""
    __tablename__ = "memory_entries"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_id = Column(UUID(as_uuid=True), ForeignKey('memory_collections.id'), nullable=False)
    agent_role = Column(SQLEnum(AgentRole), nullable=False)
    session_id = Column(String(100))
    
    # Core content
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    structured_data = Column(JSON)  # Template-specific structured data
    
    # Metadata
    context = Column(JSON)
    tags = Column(ARRAY(String))
    related_memory_ids = Column(ARRAY(UUID))
    
    # Timestamps and retention
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = Column(DateTime)  # Based on collection retention policy
    
    # Search and relevance
    search_vector = Column(Text)  # For full-text search
    relevance_score = Column(Float, default=0.0)
    access_count = Column(Integer, default=0)
    last_accessed_at = Column(DateTime)
    
    # Relationships
    collection_ref = relationship("MemoryCollectionModel", back_populates="entries")
    handoffs = relationship("CrossAgentHandoffModel", 
                          foreign_keys="CrossAgentHandoffModel.memory_entry_id",
                          back_populates="memory_entry")
    
    __table_args__ = (
        Index('idx_memory_entries_collection_agent', 'collection_id', 'agent_role'),
        Index('idx_memory_entries_session', 'session_id'),
        Index('idx_memory_entries_created', 'created_at'),
        Index('idx_memory_entries_tags', 'tags', postgresql_using='gin'),
        Index('idx_memory_entries_search', 'search_vector', postgresql_using='gin'),
    )


class AutoStoreTriggerModel(Base):
    """Auto-store trigger configurations for different events"""
    __tablename__ = "auto_store_triggers"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_id = Column(UUID(as_uuid=True), ForeignKey('memory_collections.id'), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    
    # Trigger conditions
    event_patterns = Column(JSON)  # Event matching patterns
    agent_roles = Column(ARRAY(SQLEnum(AgentRole)))  # Which agents trigger this
    file_patterns = Column(ARRAY(String))  # File path patterns
    keyword_patterns = Column(ARRAY(String))  # Content keywords
    
    # Trigger behavior
    is_active = Column(Boolean, default=True)
    priority = Column(Integer, default=100)  # Lower = higher priority
    template_type = Column(String(50))  # Which template to use
    auto_tags = Column(ARRAY(String))  # Tags to auto-add
    
    # Statistics
    trigger_count = Column(Integer, default=0)
    last_triggered_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    collection_ref = relationship("MemoryCollectionModel", back_populates="triggers")
    
    __table_args__ = (
        Index('idx_auto_store_triggers_collection', 'collection_id'),
        Index('idx_auto_store_triggers_active', 'is_active'),
    )


class CrossAgentHandoffModel(Base):
    """Cross-agent handoff tracking and coordination"""
    __tablename__ = "cross_agent_handoffs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    memory_entry_id = Column(UUID(as_uuid=True), ForeignKey('memory_entries.id'))
    
    # Handoff details
    from_agent = Column(SQLEnum(AgentRole), nullable=False)
    to_agent = Column(SQLEnum(AgentRole), nullable=False)
    handoff_type = Column(String(20))  # completion, escalation, coordination
    
    # Context and state
    context_summary = Column(Text)
    current_state = Column(JSON)
    next_steps = Column(ARRAY(String))
    priority = Column(String(10), default="medium")
    
    # Status tracking
    status = Column(String(20), default="pending")  # pending, acknowledged, completed
    acknowledged_at = Column(DateTime)
    completed_at = Column(DateTime)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    memory_entry = relationship("MemoryEntryModel", back_populates="handoffs")
    
    __table_args__ = (
        Index('idx_handoffs_from_to_agent', 'from_agent', 'to_agent'),
        Index('idx_handoffs_status', 'status'),
        Index('idx_handoffs_priority', 'priority'),
        Index('idx_handoffs_created', 'created_at'),
    )


class MemoryQueryLogModel(Base):
    """Query performance and usage analytics"""
    __tablename__ = "memory_query_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Query details
    agent_role = Column(SQLEnum(AgentRole), nullable=False)
    session_id = Column(String(100))
    query_text = Column(Text)
    collections_searched = Column(ARRAY(SQLEnum(MemoryCollection)))
    
    # Performance metrics
    query_time_ms = Column(Float)
    results_count = Column(Integer)
    cache_hit = Column(Boolean, default=False)
    
    # Context
    context_tags = Column(ARRAY(String))
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_query_logs_agent', 'agent_role'),
        Index('idx_query_logs_timestamp', 'timestamp'),
        Index('idx_query_logs_performance', 'query_time_ms'),
    )


class MemoryCollectionInitializer:
    """Initialize memory collections with proper configuration"""
    
    COLLECTION_CONFIGS = {
        MemoryCollection.ARCHITECTURE: {
            "display_name": "Architecture Decisions",
            "description": "Architectural decisions, design patterns, system structure",
            "retention_days": None,  # Permanent
            "primary_agents": [AgentRole.GEMINI, AgentRole.CASCADE],
            "auto_store_patterns": [
                "directory structure changes",
                "import path refactoring", 
                "module reorganization",
                "design pattern implementations"
            ]
        },
        MemoryCollection.BUGS_AND_FIXES: {
            "display_name": "Bugs and Fixes",
            "description": "Bug reports, solutions, debugging context",
            "retention_days": 180,  # 6 months
            "primary_agents": [AgentRole.CLAUDE, AgentRole.GEMINI, AgentRole.CASCADE],
            "auto_store_patterns": [
                "error discoveries",
                "solution implementations", 
                "debugging sessions",
                "performance issues"
            ]
        },
        MemoryCollection.API_INTEGRATION: {
            "display_name": "API Integration",
            "description": "API keys, integration status, external service configurations",
            "retention_days": None,  # Permanent
            "primary_agents": [AgentRole.CLAUDE, AgentRole.CASCADE],
            "auto_store_patterns": [
                "API key updates",
                "integration completions",
                "service configurations", 
                "rate limiting issues"
            ]
        },
        MemoryCollection.DEVELOPMENT_PROGRESS: {
            "display_name": "Development Progress",
            "description": "Feature development, refactoring progress, milestone tracking",
            "retention_days": 90,  # 3 months
            "primary_agents": [AgentRole.CLAUDE, AgentRole.GEMINI, AgentRole.CASCADE],
            "auto_store_patterns": [
                "feature completions",
                "milestone achievements",
                "refactoring phases",
                "testing results"
            ]
        },
        MemoryCollection.AGENT_COORDINATION: {
            "display_name": "Agent Coordination",
            "description": "Inter-agent communication, handoffs, coordination protocols",
            "retention_days": 30,  # 1 month
            "primary_agents": [AgentRole.CASCADE],
            "auto_store_patterns": [
                "agent handoffs",
                "coordination decisions",
                "workflow transitions",
                "communication protocols"
            ]
        }
    }
    
    @classmethod
    def initialize_collections(cls, session) -> Dict[str, str]:
        """Initialize all memory collections with configurations"""
        results = {}
        
        for collection_type, config in cls.COLLECTION_CONFIGS.items():
            # Check if collection already exists
            existing = session.query(MemoryCollectionModel).filter_by(
                name=collection_type
            ).first()
            
            if existing:
                results[collection_type.value] = f"Collection exists: {existing.id}"
                continue
            
            # Create new collection
            collection = MemoryCollectionModel(
                name=collection_type,
                display_name=config["display_name"],
                description=config["description"],
                retention_days=config["retention_days"],
                primary_agents=config["primary_agents"]
            )
            
            session.add(collection)
            session.flush()  # Get the ID
            
            # Create auto-store triggers
            for i, pattern in enumerate(config["auto_store_patterns"]):
                trigger = AutoStoreTriggerModel(
                    collection_id=collection.id,
                    name=f"{collection_type.value}_{i+1}",
                    description=f"Auto-store for: {pattern}",
                    event_patterns={"keywords": [pattern]},
                    agent_roles=config["primary_agents"],
                    keyword_patterns=[pattern],
                    priority=100 + i
                )
                session.add(trigger)
            
            results[collection_type.value] = f"Created: {collection.id}"
        
        session.commit()
        return results
    
    @classmethod
    def setup_retention_policies(cls, session) -> Dict[str, str]:
        """Set up automated retention policies"""
        results = {}
        
        for collection in session.query(MemoryCollectionModel).all():
            if collection.retention_days is None:
                results[collection.name.value] = "Permanent retention"
                continue
            
            # Calculate expiration for existing entries
            cutoff_date = datetime.utcnow() - timedelta(days=collection.retention_days)
            
            expired_count = session.query(MemoryEntryModel).filter(
                MemoryEntryModel.collection_id == collection.id,
                MemoryEntryModel.created_at < cutoff_date,
                MemoryEntryModel.expires_at.is_(None)
            ).count()
            
            # Set expiration dates
            session.query(MemoryEntryModel).filter(
                MemoryEntryModel.collection_id == collection.id,
                MemoryEntryModel.expires_at.is_(None)
            ).update({
                "expires_at": MemoryEntryModel.created_at + timedelta(days=collection.retention_days)
            }, synchronize_session=False)
            
            results[collection.name.value] = f"Updated {expired_count} entries with retention policy"
        
        session.commit()
        return results


def create_memory_tables(engine):
    """Create all memory-related database tables"""
    Base.metadata.create_all(engine)


def initialize_memory_system(session) -> Dict[str, Any]:
    """Complete memory system initialization"""
    initializer = MemoryCollectionInitializer()
    
    results = {
        "collections": initializer.initialize_collections(session),
        "retention_policies": initializer.setup_retention_policies(session),
        "initialization_completed_at": datetime.utcnow().isoformat()
    }
    
    return results