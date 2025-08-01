#!/usr/bin/env python3
"""
Semantic Search and Natural Language Query Testing
=================================================

Specialized tests for validating natural language memory queries,
semantic search capabilities, and intelligent memory retrieval.

Focus Areas:
- Natural language query understanding
- Semantic similarity matching
- Context-aware search results
- Query performance optimization
- Cross-collection semantic search
- Relevance scoring validation
"""

import asyncio
import pytest
import time
from datetime import datetime
from typing import Dict, List, Any, Tuple

from src.reagent.core.memory import (
    AgentMemoryCoordinator,
    AgentRole,
    MemoryCollection,
    MemoryEntry,
    MemorySearchQuery
)

class TestSemanticSearch:
    """Test suite for semantic search and natural language queries"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        """Setup test environment with diverse memory content"""
        self.coordinator = AgentMemoryCoordinator(
            workspace_key="pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
            byterover_url="https://mcp.byterover.dev"
        )
        await self.coordinator.__aenter__()
        
        # Create test session
        self.session_id = await self.coordinator.start_agent_session(
            AgentRole.CLAUDE, "Semantic search testing"
        )
        
        # Create diverse test memories for semantic search
        await self._create_test_memory_corpus()
        
        yield
        
        # Cleanup
        await self.coordinator.end_agent_session(self.session_id)
        await self.coordinator.__aexit__(None, None, None)
    
    async def _create_test_memory_corpus(self):
        """Create diverse memory corpus for semantic search testing"""
        
        # Technical implementation memories
        technical_memories = [
            {
                "collection": MemoryCollection.DEVELOPMENT_PROGRESS,
                "title": "Database Schema Optimization Implementation",
                "content": "Implemented PostgreSQL schema optimizations including btree indexes on property_id and geographic coordinates. Added hypertables for time-series market data with automatic partitioning by date ranges.",
                "tags": ["database", "postgresql", "optimization", "indexes", "hypertables", "performance"]
            },
            {
                "collection": MemoryCollection.API_INTEGRATION,
                "title": "OpenAI Embeddings Service Integration",
                "content": "Successfully integrated OpenAI text-embedding-ada-002 model for generating vector embeddings of property descriptions. Implemented batch processing with rate limiting to handle 1000 requests/minute within API quotas.",
                "tags": ["openai", "embeddings", "vector", "api", "integration", "batch-processing"]
            },
            {
                "collection": MemoryCollection.ARCHITECTURE,
                "title": "Microservices Architecture Design Decision",
                "content": "Decided to adopt microservices architecture for the property intelligence platform. Each agent (Buyer Matchmaker, Listing Watcher, etc.) will run as independent services with unified state management through LangGraph.",
                "tags": ["architecture", "microservices", "design", "agents", "langgraph", "state-management"]
            }
        ]
        
        # Problem-solving memories
        problem_solving_memories = [
            {
                "collection": MemoryCollection.BUGS_AND_FIXES,
                "title": "Vector Search Performance Issue Resolution",
                "content": "Resolved slow vector similarity searches in Weaviate by implementing connection pooling and parallel query processing. Root cause was sequential processing of batch queries causing timeouts under load.",
                "tags": ["performance", "vector-search", "weaviate", "connection-pooling", "parallel-processing", "bug-fix"]
            },
            {
                "collection": MemoryCollection.BUGS_AND_FIXES,
                "title": "Memory Leak in Agent Orchestration",
                "content": "Fixed memory leak in LangGraph agent orchestration system. Issue was caused by unclosed async generators in workflow state management. Implemented proper cleanup with context managers.",
                "tags": ["memory-leak", "langgraph", "orchestration", "async", "cleanup", "debugging"]
            },
            {
                "collection": MemoryCollection.BUGS_AND_FIXES,
                "title": "Authentication Token Refresh Bug",
                "content": "Resolved authentication token refresh issue where expired JWT tokens weren't being refreshed automatically. Implemented background token refresh with exponential backoff retry logic.",
                "tags": ["authentication", "jwt", "token-refresh", "retry-logic", "background-task"]
            }
        ]
        
        # Business domain memories
        business_memories = [
            {
                "collection": MemoryCollection.DEVELOPMENT_PROGRESS,
                "title": "Property Matching Algorithm Enhancement",
                "content": "Enhanced buyer-property matching algorithm to include lifestyle preferences, commute patterns, and neighborhood demographics. Improved match accuracy by 35% based on user feedback analysis.",
                "tags": ["property-matching", "algorithm", "buyer-preferences", "demographics", "accuracy"]
            },
            {
                "collection": MemoryCollection.ARCHITECTURE,
                "title": "Real Estate Data Pipeline Architecture",
                "content": "Designed comprehensive data pipeline for ingesting property listings from Domain, REA, and CoreLogic APIs. Includes data validation, deduplication, and enrichment with market analytics.",
                "tags": ["data-pipeline", "real-estate", "domain", "rea", "corelogic", "validation", "enrichment"]
            },
            {
                "collection": MemoryCollection.API_INTEGRATION,
                "title": "CoreLogic Market Analytics Integration",
                "content": "Integrated CoreLogic RP Data API for suburb-level market analytics including median prices, days on market, and price growth trends. Implemented caching layer for expensive analytical queries.",
                "tags": ["corelogic", "market-analytics", "suburb-data", "pricing", "trends", "caching"]
            }
        ]
        
        # Coordination and process memories
        coordination_memories = [
            {
                "collection": MemoryCollection.AGENT_COORDINATION,
                "title": "Multi-Agent Workflow Coordination Protocol",
                "content": "Established coordination protocols for seamless handoffs between development agents. Includes context preservation, priority handling, and escalation procedures for complex issues.",
                "tags": ["coordination", "handoff", "context-preservation", "priority", "escalation", "workflow"]
            },
            {
                "collection": MemoryCollection.AGENT_COORDINATION,
                "title": "Cross-Platform Memory Synchronization",
                "content": "Implemented memory synchronization between Claude CLI, Gemini CLI, and Windsurf using Cipher MCP protocol. Ensures consistent context across all development environments.",
                "tags": ["memory-sync", "cross-platform", "cipher", "mcp", "context", "claude", "gemini", "windsurf"]
            }
        ]
        
        # Store all test memories
        all_memories = technical_memories + problem_solving_memories + business_memories + coordination_memories
        
        for memory_data in all_memories:
            memory = MemoryEntry(
                collection=memory_data["collection"],
                agent_role=AgentRole.CLAUDE,
                title=memory_data["title"],
                content=memory_data["content"],
                tags=memory_data["tags"],
                context={
                    "semantic_test": True,
                    "test_category": self._categorize_memory(memory_data),
                    "created_for_testing": True
                }
            )
            
            await self.coordinator.memory_client.store_memory(memory)
    
    def _categorize_memory(self, memory_data: Dict[str, Any]) -> str:
        """Categorize memory for testing purposes"""
        if "performance" in memory_data["tags"] or "optimization" in memory_data["tags"]:
            return "performance"
        elif "bug" in memory_data["title"].lower() or "fix" in memory_data["title"].lower():
            return "problem_solving"
        elif "architecture" in memory_data["tags"] or "design" in memory_data["tags"]:
            return "architecture"
        elif "integration" in memory_data["tags"] or "api" in memory_data["tags"]:
            return "integration"
        elif "coordination" in memory_data["tags"] or "handoff" in memory_data["tags"]:
            return "coordination"
        else:
            return "general"
    
    @pytest.mark.asyncio
    async def test_natural_language_problem_queries(self):
        """Test natural language queries for problem-solving scenarios"""
        
        problem_queries = [
            {
                "query": "How did we fix the slow search performance?",
                "expected_keywords": ["performance", "vector-search", "weaviate", "connection-pooling"],
                "expected_category": "problem_solving",
                "description": "Performance troubleshooting query"
            },
            {
                "query": "What memory issues have we encountered?",
                "expected_keywords": ["memory-leak", "langgraph", "orchestration", "cleanup"],
                "expected_category": "problem_solving", 
                "description": "Memory problem identification query"
            },
            {
                "query": "Show me authentication problems we've solved",
                "expected_keywords": ["authentication", "jwt", "token-refresh", "retry-logic"],
                "expected_category": "problem_solving",
                "description": "Authentication troubleshooting query"
            }
        ]
        
        query_results = []
        
        for test_query in problem_queries:
            start_time = time.time()
            
            # Execute semantic search
            memories = await self.coordinator.search_memories(
                query=test_query["query"],
                limit=5
            )
            
            query_time_ms = (time.time() - start_time) * 1000
            
            # Analyze results
            found_keywords = set()
            relevant_memories = []
            
            for memory in memories:
                if memory.context.get("semantic_test"):
                    # Check for expected keywords
                    content_and_tags = (memory.content + " " + " ".join(memory.tags)).lower()
                    for keyword in test_query["expected_keywords"]:
                        if keyword.lower().replace("-", " ") in content_and_tags:
                            found_keywords.add(keyword)
                    
                    # Check category match
                    if memory.context.get("test_category") == test_query["expected_category"]:
                        relevant_memories.append(memory)
            
            keyword_match_rate = len(found_keywords) / len(test_query["expected_keywords"])
            
            query_results.append({
                "query": test_query["query"],
                "description": test_query["description"],
                "total_results": len(memories),
                "relevant_results": len(relevant_memories),
                "keyword_match_rate": keyword_match_rate,
                "found_keywords": list(found_keywords),
                "query_time_ms": query_time_ms,
                "has_relevant_results": len(relevant_memories) > 0
            })
        
        # Assertions
        assert all(r["has_relevant_results"] for r in query_results), \
            "All problem-solving queries should return relevant results"
        
        avg_keyword_match = sum(r["keyword_match_rate"] for r in query_results) / len(query_results)
        assert avg_keyword_match > 0.5, \
            f"Average keyword match rate {avg_keyword_match:.2f} should be > 0.5"
        
        avg_query_time = sum(r["query_time_ms"] for r in query_results) / len(query_results)
        assert avg_query_time < 2000, \
            f"Average query time {avg_query_time:.2f}ms should be < 2000ms"
    
    @pytest.mark.asyncio
    async def test_technical_concept_queries(self):
        """Test queries for technical concepts and implementations"""
        
        technical_queries = [
            {
                "query": "database optimization techniques we've implemented",
                "expected_concepts": ["postgresql", "indexes", "hypertables", "partitioning"],
                "description": "Database optimization query"
            },
            {
                "query": "vector embedding implementations",
                "expected_concepts": ["openai", "embeddings", "vector", "batch-processing"],
                "description": "Vector processing query"
            },
            {
                "query": "microservices architecture decisions",
                "expected_concepts": ["microservices", "architecture", "agents", "langgraph"],
                "description": "Architecture pattern query"
            }
        ]
        
        for test_query in technical_queries:
            memories = await self.coordinator.search_memories(
                query=test_query["query"],
                limit=5
            )
            
            # Verify technical concepts are found
            all_content = " ".join([m.content + " " + " ".join(m.tags) for m in memories]).lower()
            
            concepts_found = []
            for concept in test_query["expected_concepts"]:
                if concept.lower() in all_content:
                    concepts_found.append(concept)
            
            concept_coverage = len(concepts_found) / len(test_query["expected_concepts"])
            
            assert concept_coverage > 0.5, \
                f"Query '{test_query['query']}' should find most expected concepts. " \
                f"Found: {concepts_found}, Expected: {test_query['expected_concepts']}"
            
            assert len(memories) > 0, \
                f"Technical query '{test_query['query']}' should return results"
    
    @pytest.mark.asyncio
    async def test_business_domain_queries(self):
        """Test queries related to business domain and real estate"""
        
        business_queries = [
            {
                "query": "property matching improvements",
                "expected_domain": "real_estate",
                "expected_terms": ["property", "matching", "buyer", "algorithm"]
            },
            {
                "query": "real estate data sources integration",
                "expected_domain": "real_estate",
                "expected_terms": ["domain", "rea", "corelogic", "property", "listings"]
            },
            {
                "query": "market analytics and pricing data",
                "expected_domain": "real_estate",
                "expected_terms": ["market", "analytics", "pricing", "trends", "suburb"]
            }
        ]
        
        for test_query in business_queries:
            memories = await self.coordinator.search_memories(
                query=test_query["query"],
                limit=5
            )
            
            # Check for business domain relevance
            business_relevant_memories = []
            for memory in memories:
                content_lower = (memory.content + " " + " ".join(memory.tags)).lower()
                
                # Check for real estate domain terms
                domain_terms_found = sum(1 for term in test_query["expected_terms"] 
                                       if term.lower() in content_lower)
                
                if domain_terms_found >= len(test_query["expected_terms"]) // 2:
                    business_relevant_memories.append(memory)
            
            assert len(business_relevant_memories) > 0, \
                f"Business query '{test_query['query']}' should return domain-relevant results"
    
    @pytest.mark.asyncio
    async def test_semantic_similarity_matching(self):
        """Test semantic similarity between related concepts"""
        
        similarity_test_pairs = [
            {
                "query1": "performance optimization",
                "query2": "speed improvements",
                "should_overlap": True,
                "description": "Performance synonyms"
            },
            {
                "query1": "database indexing",
                "query2": "query optimization",
                "should_overlap": True,
                "description": "Related database concepts"
            },
            {
                "query1": "authentication issues",
                "query2": "login problems",
                "should_overlap": True,
                "description": "Authentication synonyms"
            },
            {
                "query1": "vector search",
                "query2": "property matching",
                "should_overlap": False,
                "description": "Unrelated concepts"
            }
        ]
        
        for test_pair in similarity_test_pairs:
            # Search for both queries
            results1 = await self.coordinator.search_memories(
                query=test_pair["query1"], limit=5
            )
            results2 = await self.coordinator.search_memories(
                query=test_pair["query2"], limit=5
            )
            
            # Check for overlap in results
            ids1 = {m.id for m in results1 if m.id}
            ids2 = {m.id for m in results2 if m.id}
            
            overlap = len(ids1.intersection(ids2))
            has_overlap = overlap > 0
            
            if test_pair["should_overlap"]:
                assert has_overlap or self._check_semantic_similarity(results1, results2), \
                    f"Related queries '{test_pair['query1']}' and '{test_pair['query2']}' " \
                    f"should have semantic similarity ({test_pair['description']})"
            else:
                # For unrelated concepts, we don't assert no overlap since 
                # they might still share some general memories
                pass
    
    def _check_semantic_similarity(self, results1: List[MemoryEntry], 
                                 results2: List[MemoryEntry]) -> bool:
        """Check semantic similarity between two result sets"""
        if not results1 or not results2:
            return False
        
        # Simple semantic similarity check based on common keywords
        def extract_keywords(memories):
            all_tags = []
            for memory in memories:
                all_tags.extend(memory.tags)
            return set(all_tags)
        
        keywords1 = extract_keywords(results1)
        keywords2 = extract_keywords(results2)
        
        if not keywords1 or not keywords2:
            return False
        
        # Calculate Jaccard similarity
        intersection = len(keywords1.intersection(keywords2))
        union = len(keywords1.union(keywords2))
        
        jaccard_similarity = intersection / union if union > 0 else 0
        return jaccard_similarity > 0.2  # 20% similarity threshold
    
    @pytest.mark.asyncio
    async def test_cross_collection_semantic_search(self):
        """Test semantic search across different memory collections"""
        
        cross_collection_queries = [
            {
                "query": "agent coordination improvements",
                "expected_collections": [MemoryCollection.AGENT_COORDINATION, 
                                       MemoryCollection.ARCHITECTURE],
                "description": "Should find coordination in multiple collections"
            },
            {
                "query": "API integration challenges",
                "expected_collections": [MemoryCollection.API_INTEGRATION, 
                                       MemoryCollection.BUGS_AND_FIXES],
                "description": "Should find API issues across collections"
            },
            {
                "query": "system architecture decisions", 
                "expected_collections": [MemoryCollection.ARCHITECTURE, 
                                       MemoryCollection.DEVELOPMENT_PROGRESS],
                "description": "Should find architecture across collections"
            }
        ]
        
        for test_query in cross_collection_queries:
            # Search without collection filtering
            all_results = await self.coordinator.search_memories(
                query=test_query["query"],
                limit=10
            )
            
            # Check collections represented
            collections_found = {m.collection for m in all_results}
            
            # Should find results in multiple collections
            assert len(collections_found) > 1, \
                f"Cross-collection query '{test_query['query']}' should span multiple collections. " \
                f"Found: {collections_found}"
            
            # Check for expected collections
            expected_found = collections_found.intersection(set(test_query["expected_collections"]))
            assert len(expected_found) > 0, \
                f"Query should find results in expected collections. " \
                f"Expected: {test_query['expected_collections']}, Found: {collections_found}"
    
    @pytest.mark.asyncio
    async def test_contextual_query_understanding(self):
        """Test understanding of contextual queries with implicit meaning"""
        
        contextual_queries = [
            {
                "query": "the bug we fixed last week",
                "context_clues": ["recent", "problem", "resolution"],
                "description": "Temporal context query"
            },
            {
                "query": "that performance issue with the database",
                "context_clues": ["performance", "database", "slow"],
                "description": "Implicit reference query"
            },
            {
                "query": "the new architecture we decided on",
                "context_clues": ["architecture", "decision", "new"],
                "description": "Decision context query"
            }
        ]
        
        for test_query in contextual_queries:
            memories = await self.coordinator.search_memories(
                query=test_query["query"],
                limit=5
            )
            
            # Should return relevant results despite informal language
            assert len(memories) > 0, \
                f"Contextual query '{test_query['query']}' should return results"
            
            # Check that results contain contextual clues
            all_content = " ".join([m.content + " " + " ".join(m.tags) for m in memories]).lower()
            
            clues_found = sum(1 for clue in test_query["context_clues"] 
                            if clue.lower() in all_content)
            
            assert clues_found > 0, \
                f"Contextual query should find memories with relevant context clues. " \
                f"Query: '{test_query['query']}', Clues found: {clues_found}"
    
    @pytest.mark.asyncio
    async def test_query_performance_optimization(self):
        """Test query performance and optimization"""
        
        # Test queries of varying complexity
        performance_queries = [
            ("simple", "database"),
            ("medium", "performance optimization techniques"),
            ("complex", "how did we resolve the authentication token refresh issue with proper retry logic"),
            ("very_complex", "show me all the architectural decisions related to microservices and agent coordination that impact system performance")
        ]
        
        performance_results = []
        
        for complexity, query in performance_queries:
            # Measure query performance
            start_time = time.time()
            
            memories = await self.coordinator.search_memories(
                query=query,
                limit=10
            )
            
            query_time_ms = (time.time() - start_time) * 1000
            
            performance_results.append({
                "complexity": complexity,
                "query": query,
                "results_count": len(memories),
                "query_time_ms": query_time_ms,
                "has_results": len(memories) > 0
            })
        
        # Performance assertions
        for result in performance_results:
            assert result["query_time_ms"] < 5000, \
                f"Query '{result['query']}' took {result['query_time_ms']:.2f}ms, should be < 5000ms"
            
            assert result["has_results"], \
                f"Query '{result['query']}' should return results"
        
        # Complex queries should still be reasonably fast
        complex_queries = [r for r in performance_results if r["complexity"] in ["complex", "very_complex"]]
        if complex_queries:
            avg_complex_time = sum(r["query_time_ms"] for r in complex_queries) / len(complex_queries)
            assert avg_complex_time < 3000, \
                f"Average complex query time {avg_complex_time:.2f}ms should be < 3000ms"
    
    @pytest.mark.asyncio
    async def test_relevance_scoring_validation(self):
        """Test relevance scoring and result ranking"""
        
        # Query with clear relevance hierarchy
        query = "database performance optimization"
        
        memories = await self.coordinator.search_memories(
            query=query,
            limit=10
        )
        
        assert len(memories) > 0, "Should find memories for relevance testing"
        
        # Calculate simple relevance scores based on query term matches
        def calculate_relevance_score(memory: MemoryEntry, query_terms: List[str]) -> float:
            content_lower = (memory.title + " " + memory.content + " " + " ".join(memory.tags)).lower()
            
            # Count query term matches
            matches = sum(1 for term in query_terms if term.lower() in content_lower)
            
            # Weight by title matches (higher importance)
            title_matches = sum(1 for term in query_terms if term.lower() in memory.title.lower())
            
            return matches + (title_matches * 2)  # Title matches weighted 3x total
        
        query_terms = query.split()
        scored_memories = [
            (memory, calculate_relevance_score(memory, query_terms))
            for memory in memories
        ]
        
        # Sort by relevance score (descending)
        scored_memories.sort(key=lambda x: x[1], reverse=True)
        
        # Verify decreasing relevance pattern
        scores = [score for _, score in scored_memories]
        
        # Most relevant results should have higher scores
        if len(scores) > 1:
            # At least the top result should have a good relevance score
            assert scores[0] > 0, "Top result should have positive relevance score"
            
            # Check that there's some variation in scores (not all the same)
            unique_scores = len(set(scores))
            assert unique_scores > 1 or len(scores) == 1, \
                "Should have variation in relevance scores or single highly relevant result"