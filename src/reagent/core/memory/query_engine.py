"""
ReAgent Cipher Memory Query Engine
Advanced query patterns and retrieval functions with optimization
"""

import re
import json
from typing import Dict, List, Optional, Any, Union, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
from sqlalchemy import and_, or_, text, func, desc, asc
from sqlalchemy.orm import Session
from sqlalchemy.sql import select

from .schemas import AgentRole, MemoryCollection, MemorySearchQuery, MemorySearchResult
from .initialization import MemoryEntryModel, MemoryCollectionModel, CrossAgentHandoffModel
from .templates import MemoryTemplateValidator


class QueryType(str, Enum):
    """Types of memory queries"""
    SEMANTIC = "semantic"          # Content-based similarity search
    KEYWORD = "keyword"            # Keyword matching
    TEMPORAL = "temporal"          # Time-based queries
    AGENT_SPECIFIC = "agent_specific"  # Agent role-based
    COLLECTION_FOCUSED = "collection_focused"  # Collection-specific
    CROSS_REFERENCE = "cross_reference"  # Related memories
    HANDOFF_CONTEXT = "handoff_context"  # Handoff-related


class SortOrder(str, Enum):
    """Sort order options"""
    RELEVANCE = "relevance"        # By relevance score
    RECENT = "recent"             # Most recent first
    OLDEST = "oldest"             # Oldest first
    ACCESSED = "accessed"         # Most accessed first
    PRIORITY = "priority"         # By priority/severity


@dataclass
class QueryOptimization:
    """Query optimization settings"""
    use_cache: bool = True
    cache_ttl_seconds: int = 300
    max_results: int = 100
    include_related: bool = True
    boost_recent: bool = True
    boost_agent_specific: bool = True
    relevance_threshold: float = 0.1


class MemoryQueryBuilder:
    """Advanced query builder for memory search"""
    
    def __init__(self, session: Session):
        self.session = session
        self.base_query = None
        self.filters = []
        self.sort_criteria = []
        self.optimization = QueryOptimization()
    
    def for_agent(self, agent_role: AgentRole) -> 'MemoryQueryBuilder':
        """Filter by agent role"""
        self.filters.append(MemoryEntryModel.agent_role == agent_role)
        return self
    
    def in_collections(self, collections: List[MemoryCollection]) -> 'MemoryQueryBuilder':
        """Filter by collections"""
        collection_ids = self.session.query(MemoryCollectionModel.id).filter(
            MemoryCollectionModel.name.in_(collections)
        ).subquery()
        
        self.filters.append(MemoryEntryModel.collection_id.in_(collection_ids))
        return self
    
    def with_keywords(self, keywords: List[str]) -> 'MemoryQueryBuilder':
        """Filter by keywords in tags or content"""
        keyword_conditions = []
        
        for keyword in keywords:
            # Search in tags array
            tag_condition = MemoryEntryModel.tags.any(keyword)
            
            # Search in content (case-insensitive)
            content_condition = MemoryEntryModel.content.ilike(f'%{keyword}%')
            
            # Search in title
            title_condition = MemoryEntryModel.title.ilike(f'%{keyword}%')
            
            # Search in structured_data JSON
            json_condition = MemoryEntryModel.structured_data.op('?|')(
                [keyword.lower(), keyword.title(), keyword.upper()]
            )
            
            keyword_conditions.append(
                or_(tag_condition, content_condition, title_condition, json_condition)
            )
        
        if keyword_conditions:
            self.filters.append(or_(*keyword_conditions))
        
        return self
    
    def in_time_range(self, start_date: datetime, end_date: datetime) -> 'MemoryQueryBuilder':
        """Filter by time range"""
        self.filters.append(
            and_(
                MemoryEntryModel.created_at >= start_date,
                MemoryEntryModel.created_at <= end_date
            )
        )
        return self
    
    def recent_days(self, days: int) -> 'MemoryQueryBuilder':
        """Filter by recent days"""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        self.filters.append(MemoryEntryModel.created_at >= cutoff_date)
        return self
    
    def with_session(self, session_id: str) -> 'MemoryQueryBuilder':
        """Filter by session ID"""
        self.filters.append(MemoryEntryModel.session_id == session_id)
        return self
    
    def with_minimum_relevance(self, threshold: float) -> 'MemoryQueryBuilder':
        """Filter by minimum relevance score"""
        self.filters.append(MemoryEntryModel.relevance_score >= threshold)
        return self
    
    def related_to(self, memory_ids: List[str]) -> 'MemoryQueryBuilder':
        """Find memories related to given memory IDs"""
        related_conditions = []
        
        for memory_id in memory_ids:
            # Direct relationship
            related_conditions.append(MemoryEntryModel.id == memory_id)
            
            # Referenced in related_memory_ids
            related_conditions.append(
                MemoryEntryModel.related_memory_ids.any(memory_id)
            )
        
        if related_conditions:
            self.filters.append(or_(*related_conditions))
        
        return self
    
    def exclude_expired(self) -> 'MemoryQueryBuilder':
        """Exclude expired memories"""
        self.filters.append(
            or_(
                MemoryEntryModel.expires_at.is_(None),
                MemoryEntryModel.expires_at > datetime.utcnow()
            )
        )
        return self
    
    def sort_by(self, order: SortOrder) -> 'MemoryQueryBuilder':
        """Add sort criteria"""
        if order == SortOrder.RELEVANCE:
            self.sort_criteria.append(desc(MemoryEntryModel.relevance_score))
        elif order == SortOrder.RECENT:
            self.sort_criteria.append(desc(MemoryEntryModel.created_at))
        elif order == SortOrder.OLDEST:
            self.sort_criteria.append(asc(MemoryEntryModel.created_at))
        elif order == SortOrder.ACCESSED:
            self.sort_criteria.append(desc(MemoryEntryModel.access_count))
        elif order == SortOrder.PRIORITY:
            # Extract priority from structured_data JSON
            priority_order = func.coalesce(
                MemoryEntryModel.structured_data.op('->')('priority'),
                '"medium"'
            )
            self.sort_criteria.append(
                desc(func.case(
                    (priority_order == '"critical"', 4),
                    (priority_order == '"high"', 3),
                    (priority_order == '"medium"', 2),
                    (priority_order == '"low"', 1),
                    else_=2
                ))
            )
        
        return self
    
    def limit(self, count: int) -> 'MemoryQueryBuilder':
        """Limit results"""
        self.optimization.max_results = count
        return self
    
    def build_query(self):
        """Build the SQLAlchemy query"""
        query = self.session.query(MemoryEntryModel)
        
        # Apply filters
        if self.filters:
            query = query.filter(and_(*self.filters))
        
        # Apply sorting
        if self.sort_criteria:
            query = query.order_by(*self.sort_criteria)
        else:
            # Default sort by relevance and recency
            query = query.order_by(
                desc(MemoryEntryModel.relevance_score),
                desc(MemoryEntryModel.created_at)
            )
        
        # Apply limit
        if self.optimization.max_results:
            query = query.limit(self.optimization.max_results)
        
        return query
    
    def execute(self) -> List[MemoryEntryModel]:
        """Execute query and return results"""
        query = self.build_query()
        
        # Update access statistics
        results = query.all()
        for result in results:
            result.access_count = (result.access_count or 0) + 1
            result.last_accessed_at = datetime.utcnow()
        
        self.session.commit()
        return results


class MemoryQueryEngine:
    """Main query engine with intelligent pattern matching"""
    
    def __init__(self, session: Session):
        self.session = session
        self.query_cache = {}
        self.common_patterns = self._load_common_patterns()
    
    def search(self, query: MemorySearchQuery, agent_context: Optional[AgentRole] = None) -> MemorySearchResult:
        """Main search interface"""
        start_time = datetime.utcnow()
        
        # Build query
        builder = MemoryQueryBuilder(self.session)
        
        # Apply agent context
        if agent_context:
            builder = builder.for_agent(agent_context)
        
        # Apply collection filters
        if query.collections:
            builder = builder.in_collections(query.collections)
        
        # Apply agent role filters
        if query.agent_roles:
            agent_conditions = [builder.for_agent(role) for role in query.agent_roles]
            # This is simplified - in practice you'd need to handle multiple agent filters
        
        # Apply time range
        if query.time_range:
            start_date = query.time_range.get('start')
            end_date = query.time_range.get('end')
            if start_date and end_date:
                builder = builder.in_time_range(start_date, end_date)
        
        # Parse and apply query text
        keywords = self._extract_keywords(query.query)
        if keywords:
            builder = builder.with_keywords(keywords)
        
        # Apply sorting and limits
        builder = builder.sort_by(SortOrder.RELEVANCE).limit(query.limit)
        
        # Exclude expired memories
        builder = builder.exclude_expired()
        
        # Execute query
        results = builder.execute()
        
        # Calculate relevance scores
        self._calculate_relevance_scores(results, query.query, agent_context)
        
        # Sort by final relevance score
        results.sort(key=lambda r: r.relevance_score or 0, reverse=True)
        
        # Create search result
        query_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        return MemorySearchResult(
            entries=[self._convert_to_memory_entry(r) for r in results],
            total_count=len(results),
            query_time_ms=query_time,
            relevance_scores=[r.relevance_score or 0 for r in results]
        )
    
    def find_recent_by_collection(self, collection: MemoryCollection, 
                                agent_role: Optional[AgentRole] = None,
                                days: int = 7, limit: int = 10) -> List[Dict[str, Any]]:
        """Find recent memories in a collection"""
        builder = MemoryQueryBuilder(self.session)
        builder = builder.in_collections([collection]).recent_days(days).limit(limit)
        
        if agent_role:
            builder = builder.for_agent(agent_role)
        
        results = builder.execute()
        return [self._convert_to_dict(r) for r in results]
    
    def find_by_keywords(self, keywords: List[str], 
                       collections: Optional[List[MemoryCollection]] = None,
                       limit: int = 10) -> List[Dict[str, Any]]:
        """Find memories by keywords"""
        builder = MemoryQueryBuilder(self.session)
        builder = builder.with_keywords(keywords).limit(limit)
        
        if collections:
            builder = builder.in_collections(collections)
        
        results = builder.execute()
        return [self._convert_to_dict(r) for r in results]
    
    def find_related_memories(self, memory_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find memories related to a specific memory"""
        # Get the base memory
        base_memory = self.session.query(MemoryEntryModel).filter_by(id=memory_id).first()
        if not base_memory:
            return []
        
        # Find directly related memories
        builder = MemoryQueryBuilder(self.session)
        builder = builder.related_to([memory_id]).limit(limit * 2)
        
        direct_related = builder.execute()
        
        # Find memories with similar tags or content
        if base_memory.tags:
            similar_builder = MemoryQueryBuilder(self.session)
            similar_builder = similar_builder.with_keywords(base_memory.tags).limit(limit)
            similar_related = similar_builder.execute()
            
            # Combine and deduplicate
            all_related = {r.id: r for r in direct_related + similar_related}
            # Remove the original memory
            all_related.pop(memory_id, None)
            
            results = list(all_related.values())[:limit]
        else:
            results = [r for r in direct_related if r.id != memory_id][:limit]
        
        return [self._convert_to_dict(r) for r in results]
    
    def find_handoff_context(self, from_agent: AgentRole, to_agent: AgentRole,
                           days: int = 7) -> List[Dict[str, Any]]:
        """Find handoff context between agents"""
        # Find direct handoffs
        handoffs = self.session.query(CrossAgentHandoffModel).filter(
            and_(
                CrossAgentHandoffModel.from_agent == from_agent,
                CrossAgentHandoffModel.to_agent == to_agent,
                CrossAgentHandoffModel.created_at >= datetime.utcnow() - timedelta(days=days)
            )
        ).order_by(desc(CrossAgentHandoffModel.created_at)).limit(5).all()
        
        # Find related memory entries
        memory_ids = [h.memory_entry_id for h in handoffs if h.memory_entry_id]
        
        builder = MemoryQueryBuilder(self.session)
        if memory_ids:
            builder = builder.related_to(memory_ids)
        else:
            # Fallback: find recent memories from source agent
            builder = builder.for_agent(from_agent).recent_days(days)
        
        results = builder.limit(10).execute()
        
        return {
            'handoffs': [self._convert_handoff_to_dict(h) for h in handoffs],
            'related_memories': [self._convert_to_dict(r) for r in results]
        }
    
    def find_by_pattern(self, pattern_name: str, **kwargs) -> List[Dict[str, Any]]:
        """Find memories using predefined patterns"""
        if pattern_name not in self.common_patterns:
            raise ValueError(f"Unknown pattern: {pattern_name}")
        
        pattern = self.common_patterns[pattern_name]
        builder = MemoryQueryBuilder(self.session)
        
        # Apply pattern configuration
        if 'collections' in pattern:
            builder = builder.in_collections(pattern['collections'])
        
        if 'keywords' in pattern:
            builder = builder.with_keywords(pattern['keywords'])
        
        if 'recent_days' in pattern:
            builder = builder.recent_days(pattern['recent_days'])
        
        if 'agent_roles' in pattern:
            # For now, just use the first agent role
            if pattern['agent_roles']:
                builder = builder.for_agent(pattern['agent_roles'][0])
        
        # Apply custom parameters
        if 'limit' in kwargs:
            builder = builder.limit(kwargs['limit'])
        else:
            builder = builder.limit(pattern.get('default_limit', 10))
        
        results = builder.execute()
        return [self._convert_to_dict(r) for r in results]
    
    def _load_common_patterns(self) -> Dict[str, Dict[str, Any]]:
        """Load common query patterns"""
        return {
            'recent_architecture': {
                'collections': [MemoryCollection.ARCHITECTURE],
                'recent_days': 30,
                'keywords': ['decision', 'structure', 'pattern'],
                'default_limit': 5
            },
            'pending_bugs': {
                'collections': [MemoryCollection.BUGS_AND_FIXES],
                'keywords': ['pending', 'unresolved', 'investigation'],
                'recent_days': 14,
                'default_limit': 10
            },
            'api_integrations': {
                'collections': [MemoryCollection.API_INTEGRATION],
                'keywords': ['operational', 'configured', 'testing'],
                'recent_days': 60,
                'default_limit': 10
            },
            'current_progress': {
                'collections': [MemoryCollection.DEVELOPMENT_PROGRESS],
                'keywords': ['in_progress', 'development', 'feature'],
                'recent_days': 7,
                'default_limit': 5
            },
            'recent_handoffs': {
                'collections': [MemoryCollection.AGENT_COORDINATION],
                'keywords': ['handoff', 'transition', 'coordination'],
                'recent_days': 3,
                'default_limit': 5
            },
            'critical_issues': {
                'collections': [MemoryCollection.BUGS_AND_FIXES, MemoryCollection.ARCHITECTURE],
                'keywords': ['critical', 'urgent', 'high'],
                'recent_days': 30,
                'default_limit': 5
            }
        }
    
    def _extract_keywords(self, query_text: str) -> List[str]:
        """Extract keywords from query text"""
        # Remove common stop words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        
        # Extract words (alphanumeric sequences)
        words = re.findall(r'\b\w+\b', query_text.lower())
        
        # Filter stop words and short words
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        return keywords
    
    def _calculate_relevance_scores(self, results: List[MemoryEntryModel], 
                                  query_text: str, agent_context: Optional[AgentRole]):
        """Calculate relevance scores for search results"""
        query_keywords = set(self._extract_keywords(query_text))
        
        for result in results:
            score = 0.0
            
            # Keyword matching in title (higher weight)
            if result.title:
                title_keywords = set(self._extract_keywords(result.title))
                title_matches = len(query_keywords.intersection(title_keywords))
                score += title_matches * 2.0
            
            # Keyword matching in content
            if result.content:
                content_keywords = set(self._extract_keywords(result.content))
                content_matches = len(query_keywords.intersection(content_keywords))
                score += content_matches * 1.0
            
            # Tag matching (high weight)
            if result.tags:
                tag_matches = len(query_keywords.intersection(set(result.tags)))
                score += tag_matches * 1.5
            
            # Agent context boost
            if agent_context and result.agent_role == agent_context:
                score += 1.0
            
            # Recency boost (recent memories get slight boost)
            days_old = (datetime.utcnow() - result.created_at).days
            if days_old < 7:
                score += 0.5
            elif days_old < 30:
                score += 0.2
            
            # Access frequency boost
            if result.access_count and result.access_count > 3:
                score += 0.3
            
            # Normalize score
            max_possible_score = len(query_keywords) * 2.0 + 2.0  # Max title + agent + recency
            if max_possible_score > 0:
                score = score / max_possible_score
            
            result.relevance_score = min(score, 1.0)  # Cap at 1.0
    
    def _convert_to_memory_entry(self, model: MemoryEntryModel) -> Dict[str, Any]:
        """Convert database model to memory entry dict"""
        return {
            'id': str(model.id),
            'collection': model.collection_ref.name.value if model.collection_ref else None,
            'agent_role': model.agent_role.value,
            'title': model.title,
            'content': model.content,
            'structured_data': model.structured_data,
            'context': model.context,
            'tags': model.tags or [],
            'related_memory_ids': [str(rid) for rid in (model.related_memory_ids or [])],
            'created_at': model.created_at,
            'updated_at': model.updated_at,
            'relevance_score': model.relevance_score,
            'access_count': model.access_count
        }
    
    def _convert_to_dict(self, model: MemoryEntryModel) -> Dict[str, Any]:
        """Convert model to dictionary"""
        return self._convert_to_memory_entry(model)
    
    def _convert_handoff_to_dict(self, handoff: CrossAgentHandoffModel) -> Dict[str, Any]:
        """Convert handoff model to dictionary"""
        return {
            'id': str(handoff.id),
            'from_agent': handoff.from_agent.value,
            'to_agent': handoff.to_agent.value,
            'handoff_type': handoff.handoff_type,
            'context_summary': handoff.context_summary,
            'current_state': handoff.current_state,
            'next_steps': handoff.next_steps,
            'status': handoff.status,
            'priority': handoff.priority,
            'created_at': handoff.created_at,
            'acknowledged_at': handoff.acknowledged_at,
            'completed_at': handoff.completed_at
        }


# Predefined query functions for common patterns
class CommonQueries:
    """Common query patterns for easy access"""
    
    def __init__(self, query_engine: MemoryQueryEngine):
        self.engine = query_engine
    
    def get_recent_architecture_decisions(self, agent_role: Optional[AgentRole] = None, 
                                        days: int = 30, limit: int = 5) -> List[Dict[str, Any]]:
        """Get recent architectural decisions"""
        return self.engine.find_recent_by_collection(
            MemoryCollection.ARCHITECTURE, agent_role, days, limit
        )
    
    def get_unresolved_bugs(self, agent_role: Optional[AgentRole] = None,
                          limit: int = 10) -> List[Dict[str, Any]]:
        """Get unresolved bugs and issues"""
        return self.engine.find_by_keywords(
            ['unresolved', 'pending', 'investigation', 'bug'],
            [MemoryCollection.BUGS_AND_FIXES],
            limit
        )
    
    def get_api_integration_status(self, service: Optional[str] = None,
                                 limit: int = 10) -> List[Dict[str, Any]]:
        """Get API integration status"""
        keywords = ['operational', 'configured', 'testing', 'integration']
        if service:
            keywords.append(service)
        
        return self.engine.find_by_keywords(
            keywords,
            [MemoryCollection.API_INTEGRATION],
            limit
        )
    
    def get_current_development_progress(self, agent_role: Optional[AgentRole] = None,
                                       limit: int = 5) -> List[Dict[str, Any]]:
        """Get current development progress"""
        return self.engine.find_by_keywords(
            ['in_progress', 'development', 'feature', 'current'],
            [MemoryCollection.DEVELOPMENT_PROGRESS],
            limit
        )
    
    def get_recent_agent_handoffs(self, from_agent: Optional[AgentRole] = None,
                                to_agent: Optional[AgentRole] = None,
                                days: int = 7) -> List[Dict[str, Any]]:
        """Get recent agent handoffs"""
        if from_agent and to_agent:
            return self.engine.find_handoff_context(from_agent, to_agent, days)
        else:
            return self.engine.find_recent_by_collection(
                MemoryCollection.AGENT_COORDINATION, None, days, 10
            )
    
    def search_similar_issues(self, description: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search for similar issues or bugs"""
        keywords = self.engine._extract_keywords(description)
        return self.engine.find_by_keywords(
            keywords,
            [MemoryCollection.BUGS_AND_FIXES],
            limit
        )
    
    def get_session_context(self, session_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Get all memories from a specific session"""
        builder = MemoryQueryBuilder(self.engine.session)
        results = builder.with_session(session_id).limit(limit).execute()
        return [self.engine._convert_to_dict(r) for r in results]


# Convenience functions for CLI integration
def create_query_engine(session: Session) -> Tuple[MemoryQueryEngine, CommonQueries]:
    """Create query engine with common queries"""
    engine = MemoryQueryEngine(session)
    common = CommonQueries(engine)
    return engine, common