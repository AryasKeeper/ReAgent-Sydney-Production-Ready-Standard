"""
ReAgent Cipher MCP Aggregator
Cross-platform memory coordination with conflict resolution strategies
"""

import asyncio
import logging
import json
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, asdict
from pathlib import Path

from pydantic import BaseModel, Field, validator
import hashlib
import uuid


class ConflictResolutionStrategy(str, Enum):
    """Conflict resolution strategies for memory aggregation"""
    PREFIX = "prefix"
    MERGE = "merge" 
    ANALYSIS_PRIORITY = "analysis_priority"
    TIMESTAMP = "timestamp"
    AGENT_PRIORITY = "agent_priority"
    VALIDATION_REQUIRED = "validation_required"


class AgentPriority(str, Enum):
    """Agent priority levels for conflict resolution"""
    CLAUDE = "claude"      # Frontline developer
    CASCADE = "cascade"    # Strategic oversight
    GEMINI = "gemini"      # Deep analysis


class MemoryPriority(str, Enum):
    """Memory entry priority levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class MemoryEntry:
    """Standardized memory entry structure"""
    id: str
    agent: str
    platform: str
    collection: str
    content: str
    metadata: Dict[str, Any]
    timestamp: datetime
    priority: MemoryPriority
    hash: str
    
    def __post_init__(self):
        if not self.hash:
            self.hash = self._compute_hash()
    
    def _compute_hash(self) -> str:
        """Compute content hash for deduplication"""
        content_str = f"{self.content}{json.dumps(self.metadata, sort_keys=True)}"
        return hashlib.sha256(content_str.encode()).hexdigest()[:16]


@dataclass
class ConflictContext:
    """Context for conflict resolution decisions"""
    entries: List[MemoryEntry]
    collection: str
    conflict_type: str
    timestamp: datetime
    resolution_strategy: ConflictResolutionStrategy
    metadata: Dict[str, Any]


class MCPAggregatorConfig(BaseModel):
    """Configuration for MCP aggregator"""
    conflict_resolution_strategy: ConflictResolutionStrategy = ConflictResolutionStrategy.PREFIX
    agent_priority_order: List[AgentPriority] = [AgentPriority.CASCADE, AgentPriority.CLAUDE, AgentPriority.GEMINI]
    merge_validation_required: bool = True
    deduplication_enabled: bool = True
    compression_enabled: bool = True
    retention_days: int = 90
    
    # Platform-specific settings
    platform_weights: Dict[str, float] = Field(default_factory=lambda: {
        "windsurf-cascade": 1.0,    # Strategic oversight
        "claude-cli": 0.8,          # Implementation focus  
        "gemini-cli": 0.9           # Analysis depth
    })
    
    # Collection-specific strategies
    collection_strategies: Dict[str, ConflictResolutionStrategy] = Field(default_factory=lambda: {
        "architecture": ConflictResolutionStrategy.VALIDATION_REQUIRED,
        "bugs_and_fixes": ConflictResolutionStrategy.PREFIX,
        "api_integration": ConflictResolutionStrategy.AGENT_PRIORITY,
        "development_progress": ConflictResolutionStrategy.TIMESTAMP,
        "agent_coordination": ConflictResolutionStrategy.MERGE
    })


class MCPAggregator:
    """
    MCP Memory Aggregator with Advanced Conflict Resolution
    
    Coordinates memory operations across Claude CLI, Windsurf Cascade, and Gemini CLI
    with intelligent conflict resolution and cross-platform synchronization.
    """
    
    def __init__(self, config: MCPAggregatorConfig):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.active_agents: Dict[str, datetime] = {}
        self.memory_buffer: Dict[str, List[MemoryEntry]] = {}
        self.conflict_history: List[ConflictContext] = []
        
    async def store_memory(self, 
                          agent: str,
                          platform: str,
                          collection: str,
                          content: str,
                          metadata: Optional[Dict[str, Any]] = None,
                          priority: MemoryPriority = MemoryPriority.MEDIUM) -> str:
        """Store memory with conflict detection and resolution"""
        
        if metadata is None:
            metadata = {}
            
        # Create memory entry
        entry = MemoryEntry(
            id=str(uuid.uuid4()),
            agent=agent,
            platform=platform,
            collection=collection,
            content=content,
            metadata=metadata,
            timestamp=datetime.utcnow(),
            priority=priority,
            hash=""
        )
        
        # Check for conflicts
        conflicts = await self._detect_conflicts(entry)
        
        if conflicts:
            self.logger.info(f"Detected {len(conflicts)} conflicts for {collection}")
            resolved_entry = await self._resolve_conflicts(entry, conflicts)
            return await self._persist_memory(resolved_entry)
        else:
            return await self._persist_memory(entry)
    
    async def search_memory(self,
                           query: str,
                           collections: Optional[List[str]] = None,
                           agents: Optional[List[str]] = None,
                           limit: int = 10,
                           include_metadata: bool = True) -> List[Dict[str, Any]]:
        """Search memory across all platforms with aggregation"""
        
        # This would interface with the actual vector store (Qdrant)
        # For now, returning structure for implementation
        results = []
        
        # Apply cross-platform aggregation logic
        aggregated_results = await self._aggregate_search_results(results, query)
        
        return aggregated_results[:limit]
    
    async def _detect_conflicts(self, entry: MemoryEntry) -> List[MemoryEntry]:
        """Detect potential conflicts with existing memories"""
        conflicts = []
        
        # Get recent entries from same collection
        buffer_key = f"{entry.collection}:{entry.agent}"
        if buffer_key not in self.memory_buffer:
            self.memory_buffer[buffer_key] = []
        
        recent_entries = self.memory_buffer[buffer_key]
        
        for existing in recent_entries:
            if self._is_conflicting(entry, existing):
                conflicts.append(existing)
        
        return conflicts
    
    def _is_conflicting(self, entry1: MemoryEntry, entry2: MemoryEntry) -> bool:
        """Determine if two memory entries conflict"""
        
        # Different agents writing to same collection within timeframe
        if (entry1.collection == entry2.collection and 
            entry1.agent != entry2.agent and
            abs((entry1.timestamp - entry2.timestamp).total_seconds()) < 300):  # 5 minutes
            return True
            
        # Similar content hash (potential duplicate)
        if entry1.hash == entry2.hash:
            return True
            
        # Platform-specific conflicts
        if self._has_platform_conflict(entry1, entry2):
            return True
            
        return False
    
    def _has_platform_conflict(self, entry1: MemoryEntry, entry2: MemoryEntry) -> bool:
        """Check for platform-specific conflicts"""
        
        # Cross-platform coordination conflicts
        coordination_collections = ["agent_coordination", "architecture"]
        
        if (entry1.collection in coordination_collections and
            entry1.platform != entry2.platform and
            entry1.collection == entry2.collection):
            return True
            
        return False
    
    async def _resolve_conflicts(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve conflicts using configured strategy"""
        
        strategy = self.config.collection_strategies.get(
            entry.collection, 
            self.config.conflict_resolution_strategy
        )
        
        context = ConflictContext(
            entries=[entry] + conflicts,
            collection=entry.collection,
            conflict_type="content_overlap",
            timestamp=datetime.utcnow(),
            resolution_strategy=strategy,
            metadata={}
        )
        
        # Apply resolution strategy
        if strategy == ConflictResolutionStrategy.PREFIX:
            resolved = await self._resolve_with_prefix(entry, conflicts)
        elif strategy == ConflictResolutionStrategy.MERGE:
            resolved = await self._resolve_with_merge(entry, conflicts)
        elif strategy == ConflictResolutionStrategy.ANALYSIS_PRIORITY:
            resolved = await self._resolve_with_analysis_priority(entry, conflicts)
        elif strategy == ConflictResolutionStrategy.AGENT_PRIORITY:
            resolved = await self._resolve_with_agent_priority(entry, conflicts)
        elif strategy == ConflictResolutionStrategy.VALIDATION_REQUIRED:
            resolved = await self._resolve_with_validation(entry, conflicts)
        else:  # TIMESTAMP
            resolved = await self._resolve_with_timestamp(entry, conflicts)
        
        # Store conflict resolution history
        self.conflict_history.append(context)
        
        return resolved
    
    async def _resolve_with_prefix(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve by adding agent prefix to content"""
        
        entry.content = f"[{entry.agent.upper()}] {entry.content}"
        entry.metadata["conflict_resolution"] = "prefix"
        entry.metadata["original_conflicts"] = len(conflicts)
        
        return entry
    
    async def _resolve_with_merge(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve by merging content from multiple agents"""
        
        all_entries = [entry] + conflicts
        merged_content = []
        
        for e in sorted(all_entries, key=lambda x: x.timestamp):
            merged_content.append(f"[{e.agent}] {e.content}")
        
        entry.content = "\n".join(merged_content)
        entry.metadata["conflict_resolution"] = "merge"
        entry.metadata["merged_agents"] = [e.agent for e in all_entries]
        
        return entry
    
    async def _resolve_with_analysis_priority(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve by prioritizing deep analysis agents"""
        
        analysis_agents = ["gemini", "cascade"]
        all_entries = [entry] + conflicts
        
        # Sort by analysis capability
        sorted_entries = sorted(all_entries, key=lambda x: (
            x.agent in analysis_agents,
            x.priority.value,
            x.timestamp
        ), reverse=True)
        
        winning_entry = sorted_entries[0]
        winning_entry.metadata["conflict_resolution"] = "analysis_priority"
        winning_entry.metadata["competing_entries"] = len(conflicts)
        
        return winning_entry
    
    async def _resolve_with_agent_priority(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve using configured agent priority order"""
        
        all_entries = [entry] + conflicts
        priority_map = {agent.value: i for i, agent in enumerate(self.config.agent_priority_order)}
        
        # Sort by agent priority
        sorted_entries = sorted(all_entries, key=lambda x: (
            priority_map.get(x.agent, 999),
            x.priority.value,
            x.timestamp
        ))
        
        winning_entry = sorted_entries[0]
        winning_entry.metadata["conflict_resolution"] = "agent_priority"
        winning_entry.metadata["priority_order"] = self.config.agent_priority_order
        
        return winning_entry
    
    async def _resolve_with_validation(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve with validation requirements - may require human input"""
        
        if self.config.merge_validation_required:
            # In a real implementation, this might trigger a validation workflow
            # For now, merge with validation metadata
            entry.content = f"[VALIDATION_REQUIRED] {entry.content}"
            entry.metadata["conflict_resolution"] = "validation_required"
            entry.metadata["requires_human_review"] = True
            entry.metadata["conflict_count"] = len(conflicts)
            
        return entry
    
    async def _resolve_with_timestamp(self, entry: MemoryEntry, conflicts: List[MemoryEntry]) -> MemoryEntry:
        """Resolve by taking the most recent entry"""
        
        all_entries = [entry] + conflicts
        latest_entry = max(all_entries, key=lambda x: x.timestamp)
        
        latest_entry.metadata["conflict_resolution"] = "timestamp"
        latest_entry.metadata["superseded_entries"] = len(conflicts)
        
        return latest_entry
    
    async def _persist_memory(self, entry: MemoryEntry) -> str:
        """Persist memory entry to vector store"""
        
        # Add to buffer for conflict detection
        buffer_key = f"{entry.collection}:{entry.agent}"
        if buffer_key not in self.memory_buffer:
            self.memory_buffer[buffer_key] = []
        
        self.memory_buffer[buffer_key].append(entry)
        
        # Keep buffer size manageable
        if len(self.memory_buffer[buffer_key]) > 100:
            self.memory_buffer[buffer_key] = self.memory_buffer[buffer_key][-50:]
        
        # In real implementation, persist to Qdrant
        self.logger.info(f"Persisted memory entry {entry.id} for {entry.agent}")
        
        return entry.id
    
    async def _aggregate_search_results(self, results: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
        """Aggregate and rank search results across platforms"""
        
        # Apply platform weights
        for result in results:
            platform = result.get("platform", "unknown")
            weight = self.config.platform_weights.get(platform, 1.0)
            result["score"] = result.get("score", 0.0) * weight
        
        # Sort by weighted score
        results.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        
        # Deduplicate based on content hash
        if self.config.deduplication_enabled:
            results = self._deduplicate_results(results)
        
        return results
    
    def _deduplicate_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate results based on content hash"""
        seen_hashes = set()
        deduplicated = []
        
        for result in results:
            content_hash = result.get("hash", "")
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                deduplicated.append(result)
        
        return deduplicated
    
    async def get_conflict_report(self) -> Dict[str, Any]:
        """Generate conflict resolution report"""
        
        recent_conflicts = [c for c in self.conflict_history 
                          if c.timestamp > datetime.utcnow() - timedelta(hours=24)]
        
        strategy_counts = {}
        for conflict in recent_conflicts:
            strategy = conflict.resolution_strategy.value
            strategy_counts[strategy] = strategy_counts.get(strategy, 0) + 1
        
        return {
            "total_conflicts_24h": len(recent_conflicts),
            "resolution_strategies": strategy_counts,
            "most_common_collection": max(
                (c.collection for c in recent_conflicts), 
                key=lambda x: sum(1 for c in recent_conflicts if c.collection == x),
                default="none"
            ),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """Health check for aggregator"""
        
        return {
            "status": "healthy",
            "active_agents": len(self.active_agents),
            "memory_buffer_size": sum(len(entries) for entries in self.memory_buffer.values()),
            "conflict_history_size": len(self.conflict_history),
            "config": {
                "strategy": self.config.conflict_resolution_strategy.value,
                "deduplication": self.config.deduplication_enabled,
                "compression": self.config.compression_enabled
            },
            "timestamp": datetime.utcnow().isoformat()
        }