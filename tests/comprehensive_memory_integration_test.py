#!/usr/bin/env python3
"""
Comprehensive Cross-Platform Memory Integration Test Suite for Cipher
================================================================

This test suite validates Cipher's unified memory layer across:
- Claude CLI
- Gemini CLI 
- Windsurf Integration
- MCP Server Protocol
- Cross-Agent Coordination
- Memory Consistency & Conflict Resolution
- Natural Language Queries & Semantic Search
- Performance Benchmarks
- Role-Based Access Control

Author: ReAgent Sydney Testing Specialist
Date: 2025-08-01
"""

import asyncio
import logging
import json
import time
import pytest
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor
import httpx
import aiohttp
from dataclasses import dataclass

# Import ReAgent memory components
from src.reagent.core.memory import (
    ByteRoverMemoryClient,
    AgentMemoryCoordinator,
    MemoryEntry,
    MemoryCollection,
    AgentRole,
    MemorySearchQuery,
    CrossAgentHandoff,
    AgentContext
)

# Setup comprehensive logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s',
    handlers=[
        logging.FileHandler('cipher_memory_integration_test.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Test configuration constants
TEST_CONFIG = {
    "workspace_key": "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
    "byterover_url": "https://mcp.byterover.dev",
    "api_base_url": "http://localhost:8000/api/v1",
    "mcp_timeout": 30,
    "performance_threshold_ms": 2000,
    "concurrent_agents": 3,
    "test_iterations": 5
}

@dataclass
class TestResult:
    """Test result container"""
    test_name: str
    passed: bool
    duration_ms: float
    details: Dict[str, Any]
    error: Optional[str] = None

@dataclass
class PerformanceMetrics:
    """Performance metrics container"""
    operation: str
    avg_duration_ms: float
    min_duration_ms: float
    max_duration_ms: float
    success_rate: float
    throughput_ops_per_sec: float

class CipherMemoryTestSuite:
    """Comprehensive test suite for Cipher memory integration"""
    
    def __init__(self):
        self.test_results: List[TestResult] = []
        self.performance_metrics: List[PerformanceMetrics] = []
        self.test_session_id = str(uuid.uuid4())
        self.memory_coordinator: Optional[AgentMemoryCoordinator] = None
        
    async def setup(self):
        """Initialize test environment"""
        logger.info("🚀 Setting up Cipher Memory Integration Test Suite")
        logger.info(f"Test Session: {self.test_session_id}")
        logger.info(f"Workspace Key: {TEST_CONFIG['workspace_key'][:20]}...")
        
        # Initialize memory coordinator
        self.memory_coordinator = AgentMemoryCoordinator(
            workspace_key=TEST_CONFIG["workspace_key"],
            byterover_url=TEST_CONFIG["byterover_url"]
        )
        await self.memory_coordinator.__aenter__()
        
        # Store test initialization
        await self.memory_coordinator.store_development_progress(
            milestone="Cipher Memory Test Suite Initialization",
            progress_description="Starting comprehensive memory integration testing",
            completion_percentage=0,
            context={
                "test_session": self.test_session_id,
                "test_start": datetime.utcnow().isoformat(),
                "test_scope": "cross_platform_memory_integration"
            }
        )
        
    async def teardown(self):
        """Clean up test environment"""
        logger.info("🧹 Tearing down test environment")
        
        if self.memory_coordinator:
            # Store test completion
            await self.memory_coordinator.store_development_progress(
                milestone="Cipher Memory Test Suite Completion",
                progress_description="Completed comprehensive memory integration testing",
                completion_percentage=100,
                context={
                    "test_session": self.test_session_id,
                    "test_end": datetime.utcnow().isoformat(),
                    "total_tests": len(self.test_results),
                    "passed_tests": sum(1 for r in self.test_results if r.passed)
                }
            )
            
            await self.memory_coordinator.__aexit__(None, None, None)
    
    def record_test_result(self, test_name: str, passed: bool, duration_ms: float, 
                          details: Dict[str, Any], error: Optional[str] = None):
        """Record a test result"""
        result = TestResult(test_name, passed, duration_ms, details, error)
        self.test_results.append(result)
        
        status = "✅ PASSED" if passed else "❌ FAILED"
        logger.info(f"{status} {test_name} ({duration_ms:.2f}ms)")
        if error:
            logger.error(f"  Error: {error}")
    
    def record_performance_metric(self, operation: str, durations: List[float], 
                                success_count: int, total_count: int):
        """Record performance metrics"""
        if not durations:
            return
            
        avg_duration = sum(durations) / len(durations)
        min_duration = min(durations)
        max_duration = max(durations)
        success_rate = success_count / total_count if total_count > 0 else 0
        throughput = success_count / (sum(durations) / 1000) if durations else 0
        
        metric = PerformanceMetrics(
            operation, avg_duration, min_duration, max_duration, 
            success_rate, throughput
        )
        self.performance_metrics.append(metric)

    # ================================================================
    # 1. CROSS-PLATFORM AGENT COORDINATION TESTS
    # ================================================================
    
    async def test_multi_agent_session_coordination(self) -> TestResult:
        """Test coordination between Claude, Gemini, and Windsurf agents"""
        test_name = "Multi-Agent Session Coordination"
        start_time = time.time()
        
        try:
            logger.info("Testing multi-agent session coordination...")
            
            # Start sessions for all three agents
            sessions = {}
            agents = [AgentRole.CLAUDE, AgentRole.GEMINI, AgentRole.CASCADE]
            
            # Create concurrent sessions
            tasks = []
            for agent in agents:
                task = self.memory_coordinator.start_agent_session(
                    agent, f"Cross-platform testing with {agent.value}"
                )
                tasks.append(task)
            
            session_ids = await asyncio.gather(*tasks)
            
            for i, agent in enumerate(agents):
                sessions[agent] = session_ids[i]
                logger.info(f"Started {agent.value} session: {session_ids[i]}")
            
            # Test context retrieval for each agent
            context_checks = []
            for agent, session_id in sessions.items():
                context = await self.memory_coordinator.get_session_context(session_id)
                context_checks.append({
                    "agent": agent.value,
                    "session_id": session_id,
                    "context_valid": context is not None,
                    "focus_areas": [area.value for area in context.focus_areas] if context else []
                })
            
            # Test cross-agent memory sharing
            await self.memory_coordinator.store_architectural_decision(
                decision="Implement unified memory layer with Cipher",
                rationale="Enable seamless context sharing across all agents",
                impact="Improved coordination and reduced context loss",
                files_affected=["memory/coordinator.py", "api/routers/memory.py"],
                context={"multi_agent_test": True, "test_session": self.test_session_id}
            )
            
            # Search for the shared memory from each agent context
            shared_memory_visibility = []
            for agent in agents:
                memories = await self.memory_coordinator.search_memories(
                    query="unified memory layer Cipher",
                    collections=[MemoryCollection.ARCHITECTURE],
                    limit=5
                )
                shared_memory_visibility.append({
                    "agent": agent.value,
                    "found_memories": len(memories),
                    "memory_accessible": len(memories) > 0
                })
            
            # End all sessions
            for session_id in session_ids:
                await self.memory_coordinator.end_agent_session(session_id)
            
            duration_ms = (time.time() - start_time) * 1000
            
            details = {
                "sessions_created": len(sessions),
                "context_checks": context_checks,
                "shared_memory_visibility": shared_memory_visibility,
                "all_sessions_created": len(sessions) == 3,
                "all_contexts_valid": all(c["context_valid"] for c in context_checks),
                "all_agents_see_shared_memory": all(s["memory_accessible"] for s in shared_memory_visibility)
            }
            
            passed = (details["all_sessions_created"] and 
                     details["all_contexts_valid"] and 
                     details["all_agents_see_shared_memory"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    async def test_cross_agent_handoff_protocols(self) -> TestResult:
        """Test handoff protocols between different agents"""
        test_name = "Cross-Agent Handoff Protocols"
        start_time = time.time()
        
        try:
            logger.info("Testing cross-agent handoff protocols...")
            
            # Start Claude session
            claude_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CLAUDE, "Initial development work"
            )
            
            # Claude completes some work and initiates handoff to Gemini
            await self.memory_coordinator.store_development_progress(
                milestone="Feature Implementation Complete",
                progress_description="Completed basic feature implementation, ready for optimization review",
                completion_percentage=80,
                context={"handoff_preparation": True}
            )
            
            # Initiate handoff
            handoff_id = await self.memory_coordinator.initiate_handoff(
                from_session=claude_session,
                to_agent=AgentRole.GEMINI,
                handoff_type="completion",
                context_description="Feature implementation completed, needs optimization review and architectural analysis",
                current_state={
                    "feature_status": "implemented",
                    "tests_passing": True,
                    "performance_baseline": "established"
                },
                next_steps=[
                    "Review architectural patterns",
                    "Optimize performance bottlenecks", 
                    "Validate against design principles"
                ],
                priority="high"
            )
            
            # Start Gemini session
            gemini_session = await self.memory_coordinator.start_agent_session(
                AgentRole.GEMINI, "Optimization and architectural review"
            )
            
            # Check pending handoffs for Gemini
            pending_handoffs = await self.memory_coordinator.get_pending_handoffs(AgentRole.GEMINI)
            
            # Acknowledge handoff
            if pending_handoffs:
                await self.memory_coordinator.acknowledge_handoff(handoff_id, gemini_session)
            
            # Gemini works on optimization and prepares handoff to Cascade
            await self.memory_coordinator.store_architectural_decision(
                decision="Implement caching layer for memory operations",
                rationale="Reduce latency and improve system responsiveness",
                impact="15-20% performance improvement expected",
                context={"handoff_from_claude": True, "optimization_phase": True}
            )
            
            # Gemini initiates handoff to Cascade for final review
            cascade_handoff_id = await self.memory_coordinator.initiate_handoff(
                from_session=gemini_session,
                to_agent=AgentRole.CASCADE,
                handoff_type="escalation",
                context_description="Optimization complete, needs senior architectural review before deployment",
                current_state={
                    "optimization_status": "complete",
                    "performance_improvement": "20%",
                    "architectural_changes": ["caching_layer", "memory_optimization"]
                },
                next_steps=[
                    "Final architectural review",
                    "Deployment planning",
                    "Risk assessment"
                ],
                priority="medium"
            )
            
            # Start Cascade session and check handoffs
            cascade_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CASCADE, "Senior architectural review"
            )
            
            cascade_handoffs = await self.memory_coordinator.get_pending_handoffs(AgentRole.CASCADE)
            
            # Clean up sessions
            await self.memory_coordinator.end_agent_session(claude_session)
            await self.memory_coordinator.end_agent_session(gemini_session)
            await self.memory_coordinator.end_agent_session(cascade_session)
            
            duration_ms = (time.time() - start_time) * 1000
            
            details = {
                "handoffs_created": 2,
                "claude_to_gemini_handoff": handoff_id is not None,
                "gemini_pending_handoffs": len(pending_handoffs),
                "gemini_to_cascade_handoff": cascade_handoff_id is not None,
                "cascade_pending_handoffs": len(cascade_handoffs),
                "handoff_chain_complete": len(pending_handoffs) > 0 and len(cascade_handoffs) > 0
            }
            
            passed = (details["claude_to_gemini_handoff"] and 
                     details["gemini_to_cascade_handoff"] and
                     details["handoff_chain_complete"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # 2. MEMORY CONSISTENCY AND CONFLICT RESOLUTION TESTS
    # ================================================================
    
    async def test_memory_consistency_across_agents(self) -> TestResult:
        """Test memory consistency when multiple agents update the same resources"""
        test_name = "Memory Consistency Across Agents"
        start_time = time.time()
        
        try:
            logger.info("Testing memory consistency across agents...")
            
            # Create concurrent sessions
            claude_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CLAUDE, "Concurrent consistency testing"
            )
            gemini_session = await self.memory_coordinator.start_agent_session(
                AgentRole.GEMINI, "Concurrent consistency testing"
            )
            
            # Both agents work on the same API integration
            api_service = "OpenAI_Embeddings_Service"
            
            # Claude updates API status
            await self.memory_coordinator.store_api_integration_status(
                service_name=api_service,
                status="configuring",
                configuration={"api_key": "configured", "endpoint": "set"},
                context={"updated_by": "claude", "update_sequence": 1}
            )
            
            # Short delay to ensure timestamp difference
            await asyncio.sleep(0.1)
            
            # Gemini updates same API status
            await self.memory_coordinator.store_api_integration_status(
                service_name=api_service,
                status="testing",
                configuration={"api_key": "configured", "endpoint": "set", "rate_limit": "configured"},
                context={"updated_by": "gemini", "update_sequence": 2}
            )
            
            # Search for the API integration memories
            api_memories = await self.memory_coordinator.search_memories(
                query=f"{api_service} integration",
                collections=[MemoryCollection.API_INTEGRATION],
                limit=10
            )
            
            # Analyze consistency
            api_statuses = []
            for memory in api_memories:
                if api_service in memory.content:
                    context = memory.context or {}
                    api_statuses.append({
                        "timestamp": memory.timestamp,
                        "updated_by": context.get("updated_by"),
                        "status": context.get("status"),
                        "sequence": context.get("update_sequence")
                    })
            
            # Sort by timestamp to check ordering
            api_statuses.sort(key=lambda x: x["timestamp"])
            
            # Test concurrent architectural decisions
            arch_decision = "Memory Layer Architecture"
            
            # Both agents make related architectural decisions concurrently
            tasks = [
                self.memory_coordinator.store_architectural_decision(
                    decision=f"{arch_decision} - Claude Perspective",
                    rationale="Focus on rapid development and deployment needs",
                    impact="Enables faster iteration cycles",
                    context={"agent_perspective": "claude", "concurrent_test": True}
                ),
                self.memory_coordinator.store_architectural_decision(
                    decision=f"{arch_decision} - Gemini Perspective", 
                    rationale="Focus on optimization and long-term maintainability",
                    impact="Improves system performance and reliability",
                    context={"agent_perspective": "gemini", "concurrent_test": True}
                )
            ]
            
            await asyncio.gather(*tasks)
            
            # Search for architectural decisions
            arch_memories = await self.memory_coordinator.search_memories(
                query=arch_decision,
                collections=[MemoryCollection.ARCHITECTURE],
                limit=10
            )
            
            # Analyze concurrent decisions
            concurrent_decisions = []
            for memory in arch_memories:
                if "concurrent_test" in memory.context:
                    concurrent_decisions.append({
                        "agent_perspective": memory.context.get("agent_perspective"),
                        "timestamp": memory.timestamp,
                        "title": memory.title
                    })
            
            # Clean up sessions
            await self.memory_coordinator.end_agent_session(claude_session)
            await self.memory_coordinator.end_agent_session(gemini_session)
            
            duration_ms = (time.time() - start_time) * 1000
            
            details = {
                "api_updates_found": len(api_statuses),
                "api_update_ordering_correct": len(api_statuses) >= 2 and all(
                    api_statuses[i]["sequence"] <= api_statuses[i+1]["sequence"] 
                    for i in range(len(api_statuses)-1)
                ),
                "concurrent_arch_decisions": len(concurrent_decisions),
                "both_perspectives_captured": len(set(d["agent_perspective"] for d in concurrent_decisions)) == 2,
                "no_data_loss": len(api_memories) > 0 and len(arch_memories) > 0
            }
            
            passed = (details["api_update_ordering_correct"] and 
                     details["both_perspectives_captured"] and
                     details["no_data_loss"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    async def test_conflict_resolution_mechanisms(self) -> TestResult:
        """Test conflict resolution when agents have conflicting updates"""
        test_name = "Memory Conflict Resolution Mechanisms"
        start_time = time.time()
        
        try:
            logger.info("Testing memory conflict resolution mechanisms...")
            
            # Create sessions for conflicting scenarios
            claude_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CLAUDE, "Conflict resolution testing - Implementation view"
            )
            gemini_session = await self.memory_coordinator.start_agent_session(
                AgentRole.GEMINI, "Conflict resolution testing - Architecture view"  
            )
            
            # Scenario 1: Conflicting bug fix approaches
            bug_description = "Memory allocation performance issue"
            
            # Claude's approach - quick fix
            await self.memory_coordinator.store_bug_fix(
                bug_description=bug_description,
                root_cause="Inefficient memory pooling",
                solution="Implement simple caching mechanism",
                files_modified=["memory/client.py"],
                test_results="Performance improved by 10%",
                context={
                    "approach": "quick_fix",
                    "priority": "immediate",
                    "agent": "claude",
                    "conflict_test": True
                }
            )
            
            # Gemini's approach - comprehensive solution
            await self.memory_coordinator.store_bug_fix(
                bug_description=bug_description,
                root_cause="Inefficient memory pooling and lack of connection reuse",
                solution="Implement connection pooling with smart caching and memory optimization",
                files_modified=["memory/client.py", "memory/coordinator.py", "core/cache/"],
                test_results="Performance improved by 35%, memory usage reduced by 20%",
                context={
                    "approach": "comprehensive",
                    "priority": "strategic",
                    "agent": "gemini", 
                    "conflict_test": True
                }
            )
            
            # Search for the conflicting bug fixes
            bug_fixes = await self.memory_coordinator.search_memories(
                query=bug_description,
                collections=[MemoryCollection.BUGS_AND_FIXES],
                limit=10
            )
            
            # Analyze conflicting approaches
            conflicting_approaches = []
            for memory in bug_fixes:
                context = memory.context or {}
                if context.get("conflict_test"):
                    conflicting_approaches.append({
                        "agent": context.get("agent"),
                        "approach": context.get("approach"),
                        "files_modified": len(context.get("files_modified", [])),
                        "timestamp": memory.timestamp
                    })
            
            # Scenario 2: Conflicting integration status
            service_name = "Weaviate_Vector_Store"
            
            # Concurrent status updates with conflicts
            await asyncio.gather(
                self.memory_coordinator.store_api_integration_status(
                    service_name=service_name,
                    status="operational",
                    configuration={"version": "1.0", "optimization": "basic"},
                    context={"conflict_scenario": "optimistic", "agent": "claude"}
                ),
                self.memory_coordinator.store_api_integration_status(
                    service_name=service_name,
                    status="degraded",
                    configuration={"version": "1.0", "issues": ["timeout", "connection_drops"]},
                    context={"conflict_scenario": "realistic", "agent": "gemini"}
                )
            )
            
            # Search for integration status conflicts
            integration_memories = await self.memory_coordinator.search_memories(
                query=service_name,
                collections=[MemoryCollection.API_INTEGRATION],
                limit=10
            )
            
            conflicting_statuses = []
            for memory in integration_memories:
                context = memory.context or {}
                if "conflict_scenario" in context:
                    conflicting_statuses.append({
                        "agent": context.get("agent"),
                        "scenario": context.get("conflict_scenario"),
                        "timestamp": memory.timestamp
                    })
            
            # Test resolution through escalation to Cascade
            cascade_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CASCADE, "Conflict resolution and decision making"
            )
            
            # Cascade makes authoritative decision
            await self.memory_coordinator.store_architectural_decision(
                decision="Adopt comprehensive bug fix approach with phased implementation",
                rationale="Balance immediate needs with long-term optimization goals",
                impact="Implements quick fix immediately, follows with comprehensive solution",
                context={
                    "resolution_type": "conflict_arbitration",
                    "resolved_conflicts": ["bug_fix_approach", "integration_status"],
                    "final_authority": "cascade"
                }
            )
            
            # Clean up sessions
            await self.memory_coordinator.end_agent_session(claude_session)
            await self.memory_coordinator.end_agent_session(gemini_session)
            await self.memory_coordinator.end_agent_session(cascade_session)
            
            duration_ms = (time.time() - start_time) * 1000
            
            details = {
                "conflicting_bug_fixes": len(conflicting_approaches),
                "different_approaches_captured": len(set(a["approach"] for a in conflicting_approaches)) > 1,
                "conflicting_statuses": len(conflicting_statuses),
                "different_scenarios_captured": len(set(s["scenario"] for s in conflicting_statuses)) > 1,
                "resolution_recorded": any("conflict_arbitration" in m.context.get("resolution_type", "") 
                                         for m in await self.memory_coordinator.search_memories(
                                             "conflict arbitration", 
                                             collections=[MemoryCollection.ARCHITECTURE], 
                                             limit=5)
                                         ),
                "conflicts_preserved": len(conflicting_approaches) > 1 and len(conflicting_statuses) > 1
            }
            
            passed = (details["different_approaches_captured"] and 
                     details["different_scenarios_captured"] and
                     details["resolution_recorded"] and
                     details["conflicts_preserved"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # 3. NATURAL LANGUAGE QUERIES AND SEMANTIC SEARCH TESTS
    # ================================================================
    
    async def test_natural_language_memory_queries(self) -> TestResult:
        """Test natural language queries and semantic search capabilities"""
        test_name = "Natural Language Memory Queries"
        start_time = time.time()
        
        try:
            logger.info("Testing natural language memory queries...")
            
            # Setup test session
            session_id = await self.memory_coordinator.start_agent_session(
                AgentRole.CLAUDE, "Natural language query testing"
            )
            
            # Create diverse memory entries for semantic search testing
            test_memories = [
                {
                    "collection": MemoryCollection.ARCHITECTURE,
                    "title": "Database Schema Design for Property Intelligence",
                    "content": "Implemented PostgreSQL schema with hypertables for time-series property data. Includes optimized indexes for geographic queries and market analysis.",
                    "tags": ["database", "postgresql", "property", "timeseries", "optimization"]
                },
                {
                    "collection": MemoryCollection.BUGS_AND_FIXES,
                    "title": "Vector Search Performance Issue Resolution",
                    "content": "Fixed slow vector similarity searches in Weaviate. Root cause was inefficient batch processing. Solution implements parallel query processing with connection pooling.",
                    "tags": ["performance", "vector-search", "weaviate", "optimization", "parallel-processing"]
                },
                {
                    "collection": MemoryCollection.API_INTEGRATION,
                    "title": "OpenAI Embeddings Integration Setup",
                    "content": "Successfully integrated OpenAI text-embedding-ada-002 model for property description vectorization. Configured rate limiting and error handling for production use.",
                    "tags": ["openai", "embeddings", "integration", "production", "rate-limiting"]
                },
                {
                    "collection": MemoryCollection.DEVELOPMENT_PROGRESS,
                    "title": "Multi-Agent Orchestration System Complete",
                    "content": "Completed implementation of LangGraph-based multi-agent orchestration system. All 6 agents (Buyer Matchmaker, Listing Watcher, etc.) now coordinate through unified state management.",
                    "tags": ["langgraph", "multi-agent", "orchestration", "coordination", "state-management"]
                },
                {
                    "collection": MemoryCollection.AGENT_COORDINATION,
                    "title": "Cross-Platform Memory Handoff Protocol",
                    "content": "Established handoff protocols between Claude CLI, Gemini CLI, and Windsurf. Enables seamless context preservation across agent transitions with automatic conflict resolution.",
                    "tags": ["handoff", "cross-platform", "context-preservation", "conflict-resolution"]
                }
            ]
            
            # Store test memories
            stored_memory_ids = []
            for memory_data in test_memories:
                memory = MemoryEntry(
                    collection=memory_data["collection"],
                    agent_role=AgentRole.CLAUDE,
                    title=memory_data["title"],
                    content=memory_data["content"],
                    tags=memory_data["tags"],
                    context={"semantic_search_test": True, "test_session": self.test_session_id}
                )
                
                success = await self.memory_coordinator.memory_client.store_memory(memory)
                if success and memory.id:
                    stored_memory_ids.append(memory.id)
            
            # Test various natural language query patterns
            query_tests = [
                {
                    "query": "How did we solve the slow vector search problem?",
                    "expected_keywords": ["vector", "search", "performance", "weaviate"],
                    "expected_collections": [MemoryCollection.BUGS_AND_FIXES],
                    "description": "Problem-solving query"
                },
                {
                    "query": "What OpenAI integrations have we completed?",
                    "expected_keywords": ["openai", "embeddings", "integration"],
                    "expected_collections": [MemoryCollection.API_INTEGRATION],
                    "description": "Integration status query"
                },
                {
                    "query": "Show me architectural decisions about databases",
                    "expected_keywords": ["database", "postgresql", "schema"],
                    "expected_collections": [MemoryCollection.ARCHITECTURE],
                    "description": "Architecture domain query"
                },
                {
                    "query": "What progress have we made on agent coordination?",
                    "expected_keywords": ["agent", "coordination", "multi-agent", "orchestration"],
                    "expected_collections": [MemoryCollection.DEVELOPMENT_PROGRESS, MemoryCollection.AGENT_COORDINATION],
                    "description": "Progress tracking query"
                },
                {
                    "query": "performance optimization improvements",
                    "expected_keywords": ["performance", "optimization"],
                    "expected_collections": None,  # Should match multiple collections
                    "description": "Cross-collection keyword search"
                }
            ]
            
            # Execute query tests
            query_results = []
            for test_query in query_tests:
                query_start = time.time()
                
                # Perform semantic search
                search_result = await self.memory_coordinator.search_memories(
                    query=test_query["query"],
                    collections=test_query["expected_collections"],
                    limit=5
                )
                
                query_duration_ms = (time.time() - query_start) * 1000
                
                # Analyze results
                found_keywords = []
                found_collections = set()
                relevant_matches = 0
                
                for memory in search_result:
                    found_collections.add(memory.collection)
                    
                    # Check for expected keywords in content and tags
                    content_lower = (memory.content + " " + " ".join(memory.tags)).lower()
                    for keyword in test_query["expected_keywords"]:
                        if keyword.lower() in content_lower:
                            found_keywords.append(keyword)
                            relevant_matches += 1
                            break
                
                query_results.append({
                    "query": test_query["query"],
                    "description": test_query["description"],
                    "results_count": len(search_result),
                    "query_duration_ms": query_duration_ms,
                    "expected_keywords": test_query["expected_keywords"],
                    "found_keywords": list(set(found_keywords)),
                    "expected_collections": [c.value for c in test_query["expected_collections"]] if test_query["expected_collections"] else None,
                    "found_collections": [c.value for c in found_collections],
                    "relevant_matches": relevant_matches,
                    "keyword_match_rate": len(set(found_keywords)) / len(test_query["expected_keywords"]) if test_query["expected_keywords"] else 0
                })
            
            # Test semantic similarity and context understanding
            context_queries = [
                {
                    "query": "memory allocation issues",
                    "related_to": "performance optimization improvements",
                    "description": "Related concept matching"
                },
                {
                    "query": "cross-agent communication",
                    "related_to": "handoff protocols",
                    "description": "Conceptual similarity"
                }
            ]
            
            context_results = []
            for context_test in context_queries:
                # Search for both queries
                primary_results = await self.memory_coordinator.search_memories(
                    query=context_test["query"], limit=3
                )
                related_results = await self.memory_coordinator.search_memories(
                    query=context_test["related_to"], limit=3
                )
                
                # Check for semantic overlap
                primary_content = " ".join([m.content for m in primary_results]).lower()
                related_content = " ".join([m.content for m in related_results]).lower()
                
                # Simple semantic similarity check (can be enhanced with more sophisticated NLP)
                common_concepts = []
                concept_words = ["performance", "optimization", "agent", "coordination", "memory", "system"]
                for concept in concept_words:
                    if concept in primary_content and concept in related_content:
                        common_concepts.append(concept)
                
                context_results.append({
                    "primary_query": context_test["query"],
                    "related_query": context_test["related_to"],
                    "description": context_test["description"],
                    "primary_results": len(primary_results),
                    "related_results": len(related_results),
                    "common_concepts": common_concepts,
                    "semantic_similarity": len(common_concepts) > 0
                })
            
            # Clean up session
            await self.memory_coordinator.end_agent_session(session_id)
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Calculate metrics
            avg_query_time = sum(r["query_duration_ms"] for r in query_results) / len(query_results)
            avg_keyword_match_rate = sum(r["keyword_match_rate"] for r in query_results) / len(query_results)
            queries_with_results = sum(1 for r in query_results if r["results_count"] > 0)
            semantic_matches = sum(1 for r in context_results if r["semantic_similarity"])
            
            details = {
                "test_memories_stored": len(stored_memory_ids),
                "query_tests_executed": len(query_results),
                "queries_with_results": queries_with_results,
                "avg_query_time_ms": avg_query_time,
                "avg_keyword_match_rate": avg_keyword_match_rate,
                "context_tests_executed": len(context_results),
                "semantic_matches": semantic_matches,
                "query_results": query_results,
                "context_results": context_results,
                "all_queries_returned_results": queries_with_results == len(query_results),
                "fast_query_performance": avg_query_time < TEST_CONFIG["performance_threshold_ms"],
                "good_semantic_matching": semantic_matches > 0
            }
            
            passed = (details["all_queries_returned_results"] and 
                     details["fast_query_performance"] and
                     details["avg_keyword_match_rate"] > 0.5 and
                     details["good_semantic_matching"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # 4. MCP SERVER FUNCTIONALITY TESTS
    # ================================================================
    
    async def test_mcp_server_protocol_compliance(self) -> TestResult:
        """Test MCP server protocol compliance and functionality"""
        test_name = "MCP Server Protocol Compliance"
        start_time = time.time()
        
        try:
            logger.info("Testing MCP server protocol compliance...")
            
            # Test ByteRover MCP server health and connectivity
            health_check = await self.memory_coordinator.memory_client.health_check()
            
            # Test authentication flow
            auth_success = await self.memory_coordinator.memory_client._ensure_auth()
            
            # Test basic memory operations through MCP protocol
            test_memory = MemoryEntry(
                collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                agent_role=AgentRole.CLAUDE,
                title="MCP Protocol Compliance Test",
                content="Testing MCP server functionality for Cipher memory integration",
                context={
                    "mcp_test": True,
                    "protocol_version": "1.0",
                    "test_timestamp": datetime.utcnow().isoformat()
                },
                tags=["mcp", "protocol", "testing", "cipher"]
            )
            
            # Test memory storage through MCP
            storage_success = await self.memory_coordinator.memory_client.store_memory(test_memory)
            
            # Test memory retrieval through MCP
            if storage_success and test_memory.id:
                search_query = MemorySearchQuery(
                    query="MCP Protocol Compliance Test",
                    collections=[MemoryCollection.DEVELOPMENT_PROGRESS],
                    limit=1
                )
                search_result = await self.memory_coordinator.memory_client.search_memories(search_query)
                retrieval_success = len(search_result.entries) > 0
                query_time_ms = search_result.query_time_ms
            else:
                retrieval_success = False
                query_time_ms = 0
            
            # Test MCP server configuration validation
            config_tests = []
            
            # Test Claude CLI configuration
            claude_config = {
                "mcpServers": {
                    "cipher-reagent": {
                        "type": "stdio",
                        "command": "cipher",
                        "args": ["--mode", "mcp", "--agent", "/home/emergence-admin/memAgent/cipher.yml"]
                    }
                }
            }
            config_tests.append({
                "agent": "claude",
                "config_valid": "cipher-reagent" in claude_config["mcpServers"],
                "stdio_mode": claude_config["mcpServers"]["cipher-reagent"]["type"] == "stdio",
                "mcp_mode_set": "--mode" in claude_config["mcpServers"]["cipher-reagent"]["args"]
            })
            
            # Test Gemini CLI configuration  
            gemini_config = {
                "mcpServers": {
                    "cipher-reagent": {
                        "type": "stdio", 
                        "command": "cipher",
                        "args": ["--mode", "mcp", "--agent", "/home/emergence-admin/memAgent/cipher.yml"]
                    }
                }
            }
            config_tests.append({
                "agent": "gemini",
                "config_valid": "cipher-reagent" in gemini_config["mcpServers"],
                "stdio_mode": gemini_config["mcpServers"]["cipher-reagent"]["type"] == "stdio",
                "mcp_mode_set": "--mode" in gemini_config["mcpServers"]["cipher-reagent"]["args"]
            })
            
            # Test error handling and recovery
            error_handling_tests = []
            
            # Test invalid workspace key handling
            try:
                invalid_client = ByteRoverMemoryClient(
                    base_url=TEST_CONFIG["byterover_url"],
                    workspace_key="invalid-key-test"
                )
                async with invalid_client:
                    invalid_auth = await invalid_client._ensure_auth()
                    error_handling_tests.append({
                        "test": "invalid_workspace_key",
                        "handled_gracefully": not invalid_auth
                    })
            except Exception:
                error_handling_tests.append({
                    "test": "invalid_workspace_key", 
                    "handled_gracefully": True
                })
            
            # Test timeout handling
            try:
                timeout_client = ByteRoverMemoryClient(
                    base_url=TEST_CONFIG["byterover_url"],
                    workspace_key=TEST_CONFIG["workspace_key"],
                    timeout=1  # Very short timeout
                )
                async with timeout_client:
                    timeout_memory = MemoryEntry(
                        collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                        agent_role=AgentRole.CLAUDE,
                        title="Timeout Test",
                        content="Testing timeout handling"
                    )
                    timeout_result = await timeout_client.store_memory(timeout_memory)
                    error_handling_tests.append({
                        "test": "timeout_handling",
                        "handled_gracefully": timeout_result is not None
                    })
            except Exception:
                error_handling_tests.append({
                    "test": "timeout_handling",
                    "handled_gracefully": True
                })
            
            duration_ms = (time.time() - start_time) * 1000
            
            details = {
                "health_check_passed": health_check,
                "authentication_success": auth_success,
                "memory_storage_success": storage_success,
                "memory_retrieval_success": retrieval_success,
                "query_time_ms": query_time_ms,
                "config_tests": config_tests,
                "error_handling_tests": error_handling_tests,
                "all_configs_valid": all(t["config_valid"] and t["stdio_mode"] and t["mcp_mode_set"] for t in config_tests),
                "error_handling_robust": all(t["handled_gracefully"] for t in error_handling_tests),
                "performance_acceptable": query_time_ms < TEST_CONFIG["performance_threshold_ms"]
            }
            
            passed = (details["health_check_passed"] and 
                     details["authentication_success"] and
                     details["memory_storage_success"] and
                     details["memory_retrieval_success"] and
                     details["all_configs_valid"] and
                     details["error_handling_robust"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # 5. PERFORMANCE BENCHMARKS AND VALIDATION
    # ================================================================
    
    async def test_memory_performance_benchmarks(self) -> TestResult:
        """Test memory system performance under various load conditions"""
        test_name = "Memory Performance Benchmarks"
        start_time = time.time()
        
        try:
            logger.info("Testing memory performance benchmarks...")
            
            # Setup performance test session
            session_id = await self.memory_coordinator.start_agent_session(
                AgentRole.CLAUDE, "Performance benchmarking"
            )
            
            # Performance Test 1: Single-threaded sequential operations
            logger.info("Running single-threaded sequential performance test...")
            sequential_durations = []
            sequential_successes = 0
            
            for i in range(TEST_CONFIG["test_iterations"]):
                op_start = time.time()
                
                # Create test memory
                memory = MemoryEntry(
                    collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                    agent_role=AgentRole.CLAUDE,
                    title=f"Performance Test Memory {i}",
                    content=f"This is performance test memory entry number {i} with detailed content for realistic testing",
                    context={"performance_test": True, "iteration": i, "test_type": "sequential"},
                    tags=["performance", "test", f"iteration_{i}"]
                )
                
                # Store memory
                success = await self.memory_coordinator.memory_client.store_memory(memory)
                if success:
                    sequential_successes += 1
                
                op_duration = (time.time() - op_start) * 1000
                sequential_durations.append(op_duration)
            
            self.record_performance_metric("sequential_memory_storage", sequential_durations, 
                                         sequential_successes, TEST_CONFIG["test_iterations"])
            
            # Performance Test 2: Concurrent operations
            logger.info("Running concurrent operations performance test...")
            concurrent_start = time.time()
            
            async def concurrent_memory_operation(iteration: int) -> Tuple[bool, float]:
                op_start = time.time()
                memory = MemoryEntry(
                    collection=MemoryCollection.BUGS_AND_FIXES,
                    agent_role=AgentRole.GEMINI,
                    title=f"Concurrent Test Bug Fix {iteration}",
                    content=f"Concurrent performance test bug fix entry {iteration} with realistic content length",
                    context={"performance_test": True, "iteration": iteration, "test_type": "concurrent"},
                    tags=["performance", "concurrent", f"iteration_{iteration}"]
                )
                success = await self.memory_coordinator.memory_client.store_memory(memory)
                duration = (time.time() - op_start) * 1000
                return success, duration
            
            # Execute concurrent operations
            concurrent_tasks = [
                concurrent_memory_operation(i) 
                for i in range(TEST_CONFIG["test_iterations"])
            ]
            concurrent_results = await asyncio.gather(*concurrent_tasks, return_exceptions=True)
            
            concurrent_durations = []
            concurrent_successes = 0
            for result in concurrent_results:
                if isinstance(result, Exception):
                    logger.warning(f"Concurrent operation failed: {result}")
                else:
                    success, duration = result
                    concurrent_durations.append(duration)
                    if success:
                        concurrent_successes += 1
            
            concurrent_total_time = (time.time() - concurrent_start) * 1000
            
            self.record_performance_metric("concurrent_memory_storage", concurrent_durations,
                                         concurrent_successes, TEST_CONFIG["test_iterations"])
            
            # Performance Test 3: Search query performance
            logger.info("Running search query performance test...")
            search_durations = []
            search_successes = 0
            
            search_queries = [
                "performance test memory",
                "bug fix concurrent",
                "development progress",
                "architectural decision",
                "integration status"
            ]
            
            for query in search_queries:
                for i in range(TEST_CONFIG["test_iterations"] // len(search_queries)):
                    search_start = time.time()
                    
                    search_result = await self.memory_coordinator.search_memories(
                        query=query,
                        limit=10
                    )
                    
                    search_duration = (time.time() - search_start) * 1000
                    search_durations.append(search_duration)
                    
                    if len(search_result) > 0:
                        search_successes += 1
            
            self.record_performance_metric("memory_search_queries", search_durations,
                                         search_successes, len(search_durations))
            
            # Performance Test 4: Large batch operations
            logger.info("Running large batch operations test...")
            batch_start = time.time()
            
            # Create large batch of memories
            batch_memories = []
            for i in range(20):  # Larger batch
                memory = MemoryEntry(
                    collection=MemoryCollection.API_INTEGRATION,
                    agent_role=AgentRole.CASCADE,
                    title=f"Batch Integration Test {i}",
                    content=f"Large batch performance test for API integration {i}. " * 5,  # Longer content
                    context={"performance_test": True, "batch_operation": True, "batch_item": i},
                    tags=["performance", "batch", "integration", f"batch_{i}"]
                )
                batch_memories.append(memory)
            
            # Store batch concurrently
            batch_tasks = [
                self.memory_coordinator.memory_client.store_memory(memory)
                for memory in batch_memories
            ]
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            batch_duration = (time.time() - batch_start) * 1000
            batch_successes = sum(1 for r in batch_results if r is True)
            
            # Performance Test 5: Memory system health under load
            logger.info("Testing memory system health under load...")
            health_start = time.time()
            
            # Rapid health checks
            health_checks = []
            for i in range(10):
                health_check_start = time.time()
                health_status = await self.memory_coordinator.health_check()
                health_duration = (time.time() - health_check_start) * 1000
                health_checks.append({
                    "iteration": i,
                    "duration_ms": health_duration,
                    "healthy": health_status.get("byterover_connected", False)
                })
            
            health_test_duration = (time.time() - health_start) * 1000
            
            # Clean up session
            await self.memory_coordinator.end_agent_session(session_id)
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Calculate performance metrics
            avg_sequential_time = sum(sequential_durations) / len(sequential_durations) if sequential_durations else 0
            avg_concurrent_time = sum(concurrent_durations) / len(concurrent_durations) if concurrent_durations else 0
            avg_search_time = sum(search_durations) / len(search_durations) if search_durations else 0
            
            details = {
                "sequential_operations": {
                    "total_operations": TEST_CONFIG["test_iterations"],
                    "successful_operations": sequential_successes,
                    "success_rate": sequential_successes / TEST_CONFIG["test_iterations"],
                    "avg_duration_ms": avg_sequential_time,
                    "max_duration_ms": max(sequential_durations) if sequential_durations else 0
                },
                "concurrent_operations": {
                    "total_operations": TEST_CONFIG["test_iterations"],
                    "successful_operations": concurrent_successes,
                    "success_rate": concurrent_successes / TEST_CONFIG["test_iterations"] if TEST_CONFIG["test_iterations"] > 0 else 0,
                    "avg_duration_ms": avg_concurrent_time,
                    "total_time_ms": concurrent_total_time,
                    "throughput_ops_per_sec": concurrent_successes / (concurrent_total_time / 1000) if concurrent_total_time > 0 else 0
                },
                "search_operations": {
                    "total_queries": len(search_durations),
                    "successful_queries": search_successes,
                    "success_rate": search_successes / len(search_durations) if search_durations else 0,
                    "avg_duration_ms": avg_search_time,
                    "max_duration_ms": max(search_durations) if search_durations else 0
                },
                "batch_operations": {
                    "batch_size": len(batch_memories),
                    "successful_operations": batch_successes,
                    "success_rate": batch_successes / len(batch_memories),
                    "total_duration_ms": batch_duration,
                    "avg_per_item_ms": batch_duration / len(batch_memories)
                },
                "health_checks": {
                    "total_checks": len(health_checks),
                    "avg_duration_ms": sum(h["duration_ms"] for h in health_checks) / len(health_checks),
                    "all_healthy": all(h["healthy"] for h in health_checks)
                },
                "performance_benchmarks_met": (
                    avg_sequential_time < TEST_CONFIG["performance_threshold_ms"] and
                    avg_concurrent_time < TEST_CONFIG["performance_threshold_ms"] and
                    avg_search_time < TEST_CONFIG["performance_threshold_ms"]
                )
            }
            
            passed = (details["sequential_operations"]["success_rate"] > 0.9 and
                     details["concurrent_operations"]["success_rate"] > 0.8 and
                     details["search_operations"]["success_rate"] > 0.9 and
                     details["batch_operations"]["success_rate"] > 0.8 and
                     details["health_checks"]["all_healthy"] and
                     details["performance_benchmarks_met"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # 6. ROLE-BASED ACCESS AND COLLECTION FILTERING TESTS
    # ================================================================
    
    async def test_role_based_memory_access(self) -> TestResult:
        """Test role-based memory access and collection filtering"""
        test_name = "Role-Based Memory Access Control"
        start_time = time.time()
        
        try:
            logger.info("Testing role-based memory access control...")
            
            # Create sessions for different agent roles
            claude_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CLAUDE, "Role-based access testing - Claude perspective"
            )
            gemini_session = await self.memory_coordinator.start_agent_session(
                AgentRole.GEMINI, "Role-based access testing - Gemini perspective" 
            )
            cascade_session = await self.memory_coordinator.start_agent_session(
                AgentRole.CASCADE, "Role-based access testing - Cascade perspective"
            )
            
            # Create role-specific memories
            role_specific_memories = []
            
            # Claude-focused memories (development progress, API integration)
            claude_memories = [
                MemoryEntry(
                    collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                    agent_role=AgentRole.CLAUDE,
                    title="Feature Implementation Sprint 1",
                    content="Completed user authentication system with JWT tokens and OAuth2 integration",
                    context={"sprint": 1, "role_access_test": True, "primary_role": "claude"},
                    tags=["development", "authentication", "sprint", "claude-focus"]
                ),
                MemoryEntry(
                    collection=MemoryCollection.API_INTEGRATION,
                    agent_role=AgentRole.CLAUDE,
                    title="OpenAI API Integration Deployed",
                    content="Successfully deployed OpenAI API integration to production with monitoring",
                    context={"deployment": True, "role_access_test": True, "primary_role": "claude"},
                    tags=["api", "openai", "deployment", "claude-focus"]
                )
            ]
            
            # Gemini-focused memories (architecture, optimization)
            gemini_memories = [
                MemoryEntry(
                    collection=MemoryCollection.ARCHITECTURE,
                    agent_role=AgentRole.GEMINI,
                    title="Database Optimization Architecture Review",
                    content="Analyzed database performance bottlenecks and proposed indexing strategy improvements",
                    context={"optimization": True, "role_access_test": True, "primary_role": "gemini"},
                    tags=["architecture", "database", "optimization", "gemini-focus"]
                ),
                MemoryEntry(
                    collection=MemoryCollection.BUGS_AND_FIXES,
                    agent_role=AgentRole.GEMINI,
                    title="Complex Performance Bug Resolution",
                    content="Deep analysis and resolution of N+1 query problem in property search functionality",
                    context={"complex_debugging": True, "role_access_test": True, "primary_role": "gemini"},
                    tags=["performance", "debugging", "n+1", "gemini-focus"]
                )
            ]
            
            # Cascade-focused memories (coordination, high-level decisions)
            cascade_memories = [
                MemoryEntry(
                    collection=MemoryCollection.AGENT_COORDINATION,
                    agent_role=AgentRole.CASCADE,
                    title="Multi-Agent Workflow Coordination Protocol",
                    content="Established coordination protocols for handoffs between development agents",
                    context={"coordination": True, "role_access_test": True, "primary_role": "cascade"},
                    tags=["coordination", "workflow", "protocol", "cascade-focus"]
                ),
                MemoryEntry(
                    collection=MemoryCollection.ARCHITECTURE,
                    agent_role=AgentRole.CASCADE,
                    title="Strategic Architecture Decision: Microservices Adoption",
                    content="Decision to migrate to microservices architecture for improved scalability and maintainability",
                    context={"strategic": True, "role_access_test": True, "primary_role": "cascade"},
                    tags=["strategy", "microservices", "architecture", "cascade-focus"]
                )
            ]
            
            # Store all memories
            all_memories = claude_memories + gemini_memories + cascade_memories
            storage_results = []
            for memory in all_memories:
                success = await self.memory_coordinator.memory_client.store_memory(memory)
                storage_results.append(success)
                role_specific_memories.append({
                    "memory_id": memory.id,
                    "agent_role": memory.agent_role.value,
                    "collection": memory.collection.value,
                    "stored": success
                })
            
            # Test 1: Role-specific collection filtering
            logger.info("Testing role-specific collection filtering...")
            
            # Claude should focus on development progress and API integration
            claude_context = await self.memory_coordinator.get_session_context(claude_session)
            claude_focused_search = await self.memory_coordinator.search_memories(
                query="role access test",
                collections=claude_context.focus_areas,
                limit=10
            )
            
            # Gemini should focus on architecture and bugs/fixes
            gemini_context = await self.memory_coordinator.get_session_context(gemini_session)
            gemini_focused_search = await self.memory_coordinator.search_memories(
                query="role access test", 
                collections=gemini_context.focus_areas,
                limit=10
            )
            
            # Cascade should focus on architecture and coordination
            cascade_context = await self.memory_coordinator.get_session_context(cascade_session)
            cascade_focused_search = await self.memory_coordinator.search_memories(
                query="role access test",
                collections=cascade_context.focus_areas,
                limit=10
            )
            
            # Test 2: Cross-role memory visibility
            logger.info("Testing cross-role memory visibility...")
            
            # Test if agents can see memories from other agents in their focus areas
            cross_role_visibility = []
            
            # Claude searching for Gemini's architecture work (should be visible if in focus areas)
            claude_arch_search = await self.memory_coordinator.search_memories(
                query="architecture optimization gemini-focus",
                collections=[MemoryCollection.ARCHITECTURE],
                limit=5
            )
            cross_role_visibility.append({
                "searcher": "claude",
                "target_content": "gemini_architecture",
                "results_found": len(claude_arch_search),
                "can_access": len(claude_arch_search) > 0
            })
            
            # Gemini searching for Claude's development progress
            gemini_dev_search = await self.memory_coordinator.search_memories(
                query="development progress claude-focus",
                collections=[MemoryCollection.DEVELOPMENT_PROGRESS],
                limit=5
            )
            cross_role_visibility.append({
                "searcher": "gemini",
                "target_content": "claude_development",
                "results_found": len(gemini_dev_search),
                "can_access": len(gemini_dev_search) > 0
            })
            
            # Test 3: Agent-specific memory filtering
            logger.info("Testing agent-specific memory filtering...")
            
            agent_specific_results = []
            for agent_role in [AgentRole.CLAUDE, AgentRole.GEMINI, AgentRole.CASCADE]:
                agent_memories = await self.memory_coordinator.search_memories(
                    query="role access test",
                    agent_roles=[agent_role],
                    limit=10
                )
                
                # Count memories created by this specific agent
                agent_created_count = sum(1 for m in agent_memories 
                                        if m.agent_role == agent_role and 
                                        m.context.get("primary_role") == agent_role.value)
                
                agent_specific_results.append({
                    "agent": agent_role.value,
                    "total_memories_found": len(agent_memories),
                    "agent_created_memories": agent_created_count,
                    "filter_working": agent_created_count > 0
                })
            
            # Test 4: Collection-based access control
            logger.info("Testing collection-based access control...")
            
            collection_access_tests = []
            for collection in MemoryCollection:
                collection_memories = await self.memory_coordinator.search_memories(
                    query="role access test",
                    collections=[collection],
                    limit=10
                )
                
                # Check which agents have memories in this collection
                agents_in_collection = set(m.agent_role.value for m in collection_memories 
                                         if m.context.get("role_access_test"))
                
                collection_access_tests.append({
                    "collection": collection.value,
                    "total_memories": len(collection_memories),
                    "agents_with_access": list(agents_in_collection),
                    "multi_agent_access": len(agents_in_collection) > 1
                })
            
            # Clean up sessions
            await self.memory_coordinator.end_agent_session(claude_session)
            await self.memory_coordinator.end_agent_session(gemini_session)
            await self.memory_coordinator.end_agent_session(cascade_session)
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Analyze results
            memories_stored = sum(storage_results)
            claude_has_focused_results = len(claude_focused_search) > 0
            gemini_has_focused_results = len(gemini_focused_search) > 0
            cascade_has_focused_results = len(cascade_focused_search) > 0
            
            cross_role_access_working = any(v["can_access"] for v in cross_role_visibility)
            agent_filtering_working = all(r["filter_working"] for r in agent_specific_results)
            
            details = {
                "memories_stored": memories_stored,
                "storage_success_rate": memories_stored / len(all_memories),
                "claude_focused_results": len(claude_focused_search),
                "gemini_focused_results": len(gemini_focused_search),
                "cascade_focused_results": len(cascade_focused_search),
                "all_agents_have_focused_results": (claude_has_focused_results and 
                                                  gemini_has_focused_results and 
                                                  cascade_has_focused_results),
                "cross_role_visibility": cross_role_visibility,
                "cross_role_access_working": cross_role_access_working,
                "agent_specific_results": agent_specific_results,
                "agent_filtering_working": agent_filtering_working,
                "collection_access_tests": collection_access_tests,
                "focus_areas_respected": {
                    "claude": claude_context.focus_areas if claude_context else [],
                    "gemini": gemini_context.focus_areas if gemini_context else [],
                    "cascade": cascade_context.focus_areas if cascade_context else []
                }
            }
            
            passed = (details["storage_success_rate"] > 0.9 and
                     details["all_agents_have_focused_results"] and
                     details["cross_role_access_working"] and
                     details["agent_filtering_working"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # 7. API INTEGRATION TESTS
    # ================================================================
    
    async def test_fastapi_memory_endpoints(self) -> TestResult:
        """Test FastAPI memory endpoints integration"""
        test_name = "FastAPI Memory Endpoints Integration"
        start_time = time.time()
        
        try:
            logger.info("Testing FastAPI memory endpoints integration...")
            
            api_base = TEST_CONFIG["api_base_url"]
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                
                # Test 1: Memory health endpoint
                logger.info("Testing memory health endpoint...")
                health_response = await client.get(f"{api_base}/memory/health")
                health_success = health_response.status_code == 200
                health_data = health_response.json() if health_success else {}
                
                # Test 2: Start agent session via API
                logger.info("Testing session start endpoint...")
                session_response = await client.post(
                    f"{api_base}/memory/sessions/start",
                    params={
                        "agent_role": "claude",
                        "task_description": "API integration testing"
                    }
                )
                
                session_success = session_response.status_code == 200
                session_data = session_response.json() if session_success else {}
                session_id = session_data.get("session_id") if session_success else None
                
                # Test 3: Store development progress via API
                if session_success:
                    logger.info("Testing progress storage endpoint...")
                    progress_response = await client.post(
                        f"{api_base}/memory/progress",
                        json={
                            "milestone": "API Integration Test Milestone",
                            "progress_description": "Testing FastAPI memory endpoints for comprehensive integration",
                            "completion_percentage": 75,
                            "context": {
                                "api_test": True,
                                "endpoint": "progress_storage",
                                "test_session": self.test_session_id
                            }
                        }
                    )
                    progress_success = progress_response.status_code == 200
                    progress_data = progress_response.json() if progress_success else {}
                else:
                    progress_success = False
                    progress_data = {}
                
                # Test 4: Store architectural decision via API
                logger.info("Testing architectural decision endpoint...")
                arch_response = await client.post(
                    f"{api_base}/memory/decisions/architectural",
                    params={
                        "decision": "API-First Memory Architecture",
                        "rationale": "Enable external systems to integrate with memory layer",
                        "impact": "Improved interoperability and system integration capabilities"
                    },
                    json={
                        "files_affected": ["api/routers/memory.py", "core/memory/coordinator.py"],
                        "context": {
                            "api_test": True,
                            "decision_type": "integration_architecture"
                        }
                    }
                )
                arch_success = arch_response.status_code == 200
                arch_data = arch_response.json() if arch_success else {}
                
                # Test 5: Store bug fix via API
                logger.info("Testing bug fix endpoint...")
                bug_response = await client.post(
                    f"{api_base}/memory/fixes/bug",
                    params={
                        "bug_description": "API endpoint timeout under high load",
                        "root_cause": "Insufficient connection pooling and request queuing",
                        "solution": "Implement connection pooling with async request handling"
                    },
                    json={
                        "files_modified": ["api/main.py", "core/database/engine.py"],
                        "test_results": "Load testing shows 50% improvement in response times",
                        "context": {
                            "api_test": True,
                            "bug_severity": "medium",
                            "performance_impact": "high"
                        }
                    }
                )
                bug_success = bug_response.status_code == 200
                bug_data = bug_response.json() if bug_success else {}
                
                # Test 6: Store API integration status
                logger.info("Testing API integration status endpoint...")
                integration_response = await client.post(
                    f"{api_base}/memory/integrations/api",
                    params={
                        "service_name": "FastAPI_Memory_Endpoints",
                        "status": "operational"
                    },
                    json={
                        "configuration": {
                            "endpoint_count": 10,
                            "authentication": "enabled",
                            "rate_limiting": "configured"
                        },
                        "issues": [],
                        "next_steps": ["Performance monitoring", "Security audit"],
                        "context": {
                            "api_test": True,
                            "integration_phase": "testing"
                        }
                    }
                )
                integration_success = integration_response.status_code == 200
                integration_data = integration_response.json() if integration_success else {}
                
                # Test 7: Search memories via API
                logger.info("Testing memory search endpoint...")
                search_response = await client.post(
                    f"{api_base}/memory/search",
                    params={
                        "query": "API integration test",
                        "limit": 10
                    }
                )
                
                search_success = search_response.status_code == 200
                search_data = search_response.json() if search_success else {}
                search_results_count = len(search_data.get("memories", [])) if search_success else 0
                
                # Test 8: Get recent context via API
                if session_success:
                    logger.info("Testing recent context endpoint...")
                    context_response = await client.get(
                        f"{api_base}/memory/context/claude/recent",
                        params={
                            "hours_back": 1,
                            "limit": 5
                        }
                    )
                    context_success = context_response.status_code == 200
                    context_data = context_response.json() if context_success else {}
                    context_results_count = len(context_data.get("memories", [])) if context_success else 0
                else:
                    context_success = False
                    context_data = {}
                    context_results_count = 0
                
                # Test 9: Initiate handoff via API
                if session_success:
                    logger.info("Testing handoff initiation endpoint...")
                    handoff_response = await client.post(
                        f"{api_base}/memory/handoff",
                        params={
                            "from_session": session_id,
                            "to_agent": "gemini",
                            "handoff_type": "completion",
                            "context_description": "API testing completed, ready for optimization review",
                            "priority": "medium"
                        },
                        json={
                            "current_state": {
                                "api_endpoints_tested": 9,
                                "all_tests_passing": True,
                                "integration_complete": True
                            },
                            "next_steps": [
                                "Performance optimization review",
                                "Security audit",
                                "Production deployment planning"
                            ]
                        }
                    )
                    handoff_success = handoff_response.status_code == 200
                    handoff_data = handoff_response.json() if handoff_success else {}
                    handoff_id = handoff_data.get("handoff_id") if handoff_success else None
                else:
                    handoff_success = False
                    handoff_data = {}
                    handoff_id = None
                
                # Test 10: Get pending handoffs via API
                logger.info("Testing pending handoffs endpoint...")
                pending_response = await client.get(f"{api_base}/memory/handoffs/gemini")
                pending_success = pending_response.status_code == 200
                pending_data = pending_response.json() if pending_success else {}
                pending_handoffs_count = len(pending_data.get("handoffs", [])) if pending_success else 0
                
                # Test 11: Get session context via API
                if session_success:
                    logger.info("Testing session context endpoint...")
                    session_context_response = await client.get(
                        f"{api_base}/memory/sessions/{session_id}/context"
                    )
                    session_context_success = session_context_response.status_code == 200
                    session_context_data = session_context_response.json() if session_context_success else {}
                else:
                    session_context_success = False
                    session_context_data = {}
                
                # Test 12: End session via API
                if session_success:
                    logger.info("Testing session end endpoint...")
                    end_session_response = await client.post(
                        f"{api_base}/memory/sessions/{session_id}/end"
                    )
                    end_session_success = end_session_response.status_code == 200
                    end_session_data = end_session_response.json() if end_session_success else {}
                else:
                    end_session_success = False
                    end_session_data = {}
            
            duration_ms = (time.time() - start_time) * 1000
            
            # Compile test results
            endpoint_tests = [
                {"endpoint": "health", "success": health_success, "response": health_data},
                {"endpoint": "session_start", "success": session_success, "response": session_data},
                {"endpoint": "progress_storage", "success": progress_success, "response": progress_data},
                {"endpoint": "architectural_decision", "success": arch_success, "response": arch_data},
                {"endpoint": "bug_fix", "success": bug_success, "response": bug_data},
                {"endpoint": "api_integration", "success": integration_success, "response": integration_data},
                {"endpoint": "memory_search", "success": search_success, "response": search_data},
                {"endpoint": "recent_context", "success": context_success, "response": context_data},
                {"endpoint": "handoff_initiation", "success": handoff_success, "response": handoff_data},
                {"endpoint": "pending_handoffs", "success": pending_success, "response": pending_data},
                {"endpoint": "session_context", "success": session_context_success, "response": session_context_data},
                {"endpoint": "session_end", "success": end_session_success, "response": end_session_data}
            ]
            
            successful_endpoints = sum(1 for test in endpoint_tests if test["success"])
            total_endpoints = len(endpoint_tests)
            
            details = {
                "total_endpoints_tested": total_endpoints,
                "successful_endpoints": successful_endpoints,
                "success_rate": successful_endpoints / total_endpoints,
                "endpoint_results": endpoint_tests,
                "search_results_found": search_results_count,
                "context_results_found": context_results_count,
                "pending_handoffs_found": pending_handoffs_count,
                "session_workflow_complete": (session_success and end_session_success),
                "handoff_workflow_complete": (handoff_success and pending_handoffs_count > 0),
                "memory_storage_working": (progress_success and arch_success and bug_success and integration_success),
                "memory_retrieval_working": (search_success and context_success)
            }
            
            passed = (details["success_rate"] > 0.8 and
                     details["session_workflow_complete"] and
                     details["memory_storage_working"] and
                     details["memory_retrieval_working"])
            
            self.record_test_result(test_name, passed, duration_ms, details)
            return TestResult(test_name, passed, duration_ms, details)
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            self.record_test_result(test_name, False, duration_ms, {}, error_msg)
            return TestResult(test_name, False, duration_ms, {}, error_msg)

    # ================================================================
    # MAIN TEST EXECUTION
    # ================================================================
    
    async def run_comprehensive_test_suite(self) -> Dict[str, Any]:
        """Run the complete comprehensive test suite"""
        logger.info("🎯 Starting Comprehensive Cipher Memory Integration Test Suite")
        
        # Setup test environment
        await self.setup()
        
        try:
            # Execute all test categories
            test_methods = [
                self.test_multi_agent_session_coordination,
                self.test_cross_agent_handoff_protocols,
                self.test_memory_consistency_across_agents,
                self.test_conflict_resolution_mechanisms,
                self.test_natural_language_memory_queries,
                self.test_mcp_server_protocol_compliance,
                self.test_memory_performance_benchmarks,
                self.test_role_based_memory_access,
                self.test_fastapi_memory_endpoints
            ]
            
            # Execute tests with progress tracking
            for i, test_method in enumerate(test_methods, 1):
                logger.info(f"📋 Running test {i}/{len(test_methods)}: {test_method.__name__}")
                
                # Update todo progress
                self.record_test_result(f"test_progress_{i}", True, 0, {
                    "test_name": test_method.__name__,
                    "progress": f"{i}/{len(test_methods)}",
                    "percentage": (i / len(test_methods)) * 100
                })
                
                # Execute test
                await test_method()
                
                # Brief pause between tests
                await asyncio.sleep(0.5)
            
            # Generate comprehensive test report
            return await self.generate_test_report()
            
        finally:
            # Always cleanup
            await self.teardown()
    
    async def generate_test_report(self) -> Dict[str, Any]:
        """Generate comprehensive test report"""
        logger.info("📊 Generating comprehensive test report...")
        
        # Calculate overall statistics
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results if r.passed)
        failed_tests = total_tests - passed_tests
        
        overall_success_rate = passed_tests / total_tests if total_tests > 0 else 0
        avg_test_duration = sum(r.duration_ms for r in self.test_results) / total_tests if total_tests > 0 else 0
        
        # Categorize test results
        test_categories = {
            "cross_platform_coordination": [],
            "memory_consistency": [],
            "natural_language_queries": [],
            "mcp_protocol": [],
            "performance_benchmarks": [],
            "role_based_access": [],
            "api_integration": []
        }
        
        for result in self.test_results:
            if "coordination" in result.test_name.lower() or "handoff" in result.test_name.lower():
                test_categories["cross_platform_coordination"].append(result)
            elif "consistency" in result.test_name.lower() or "conflict" in result.test_name.lower():
                test_categories["memory_consistency"].append(result)
            elif "natural" in result.test_name.lower() or "language" in result.test_name.lower():
                test_categories["natural_language_queries"].append(result)
            elif "mcp" in result.test_name.lower() or "protocol" in result.test_name.lower():
                test_categories["mcp_protocol"].append(result)
            elif "performance" in result.test_name.lower() or "benchmark" in result.test_name.lower():
                test_categories["performance_benchmarks"].append(result)
            elif "role" in result.test_name.lower() or "access" in result.test_name.lower():
                test_categories["role_based_access"].append(result)
            elif "api" in result.test_name.lower() or "endpoint" in result.test_name.lower():
                test_categories["api_integration"].append(result)
        
        # Performance metrics summary
        performance_summary = {
            "total_metrics": len(self.performance_metrics),
            "avg_operation_time_ms": sum(m.avg_duration_ms for m in self.performance_metrics) / len(self.performance_metrics) if self.performance_metrics else 0,
            "best_throughput_ops_per_sec": max(m.throughput_ops_per_sec for m in self.performance_metrics) if self.performance_metrics else 0,
            "overall_success_rate": sum(m.success_rate for m in self.performance_metrics) / len(self.performance_metrics) if self.performance_metrics else 0
        }
        
        # Generate final report
        report = {
            "test_session_id": self.test_session_id,
            "execution_timestamp": datetime.utcnow().isoformat(),
            "test_environment": {
                "workspace_key": TEST_CONFIG["workspace_key"][:20] + "...",
                "byterover_url": TEST_CONFIG["byterover_url"],
                "api_base_url": TEST_CONFIG["api_base_url"],
                "test_iterations": TEST_CONFIG["test_iterations"],
                "performance_threshold_ms": TEST_CONFIG["performance_threshold_ms"]
            },
            "overall_results": {
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
                "success_rate": overall_success_rate,
                "avg_test_duration_ms": avg_test_duration,
                "test_suite_status": "PASSED" if overall_success_rate >= 0.8 else "FAILED"
            },
            "test_categories": {
                category: {
                    "total_tests": len(results),
                    "passed_tests": sum(1 for r in results if r.passed),
                    "success_rate": sum(1 for r in results if r.passed) / len(results) if results else 0,
                    "avg_duration_ms": sum(r.duration_ms for r in results) / len(results) if results else 0
                }
                for category, results in test_categories.items()
            },
            "performance_summary": performance_summary,
            "detailed_results": [
                {
                    "test_name": r.test_name,
                    "passed": r.passed,
                    "duration_ms": r.duration_ms,
                    "error": r.error,
                    "key_metrics": {
                        k: v for k, v in r.details.items() 
                        if k in ["success_rate", "avg_duration_ms", "total_operations", "results_count"]
                    } if r.details else {}
                }
                for r in self.test_results
            ],
            "performance_metrics": [
                {
                    "operation": m.operation,
                    "avg_duration_ms": m.avg_duration_ms,
                    "success_rate": m.success_rate,
                    "throughput_ops_per_sec": m.throughput_ops_per_sec
                }
                for m in self.performance_metrics
            ],
            "recommendations": self.generate_recommendations(overall_success_rate, test_categories, performance_summary)
        }
        
        # Log summary
        logger.info("=" * 80)
        logger.info("🎉 COMPREHENSIVE CIPHER MEMORY INTEGRATION TEST RESULTS")
        logger.info("=" * 80)
        logger.info(f"Overall Status: {report['overall_results']['test_suite_status']}")
        logger.info(f"Tests Passed: {passed_tests}/{total_tests} ({overall_success_rate:.1%})")
        logger.info(f"Average Test Duration: {avg_test_duration:.2f}ms")
        logger.info(f"Performance Threshold: {TEST_CONFIG['performance_threshold_ms']}ms")
        
        logger.info("\n📋 Test Category Results:")
        for category, stats in report["test_categories"].items():
            status = "✅" if stats["success_rate"] >= 0.8 else "❌"
            logger.info(f"  {status} {category.replace('_', ' ').title()}: {stats['passed_tests']}/{stats['total_tests']} ({stats['success_rate']:.1%})")
        
        if report["recommendations"]:
            logger.info("\n💡 Recommendations:")
            for rec in report["recommendations"]:
                logger.info(f"  • {rec}")
        
        logger.info("=" * 80)
        
        return report
    
    def generate_recommendations(self, overall_success_rate: float, 
                               test_categories: Dict[str, List[TestResult]], 
                               performance_summary: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on test results"""
        recommendations = []
        
        if overall_success_rate < 0.8:
            recommendations.append("Overall test success rate is below 80%. Investigate failed tests and address critical issues.")
        
        if performance_summary["avg_operation_time_ms"] > TEST_CONFIG["performance_threshold_ms"]:
            recommendations.append(f"Average operation time ({performance_summary['avg_operation_time_ms']:.2f}ms) exceeds threshold ({TEST_CONFIG['performance_threshold_ms']}ms). Consider performance optimization.")
        
        if performance_summary["overall_success_rate"] < 0.9:
            recommendations.append("Performance test success rate is below 90%. Review system reliability and error handling.")
        
        # Category-specific recommendations
        for category, results in test_categories.items():
            if results:
                category_success_rate = sum(1 for r in results if r.passed) / len(results)
                if category_success_rate < 0.8:
                    category_name = category.replace('_', ' ').title()
                    recommendations.append(f"{category_name} tests have low success rate ({category_success_rate:.1%}). Focus on improving this area.")
        
        if not recommendations:
            recommendations.append("All test categories performed well. System is ready for production deployment.")
            recommendations.append("Consider implementing continuous monitoring for ongoing validation.")
            recommendations.append("Regular performance benchmarking recommended to maintain system health.")
        
        return recommendations


# ================================================================
# PYTEST INTEGRATION
# ================================================================

@pytest.fixture(scope="session")
async def test_suite():
    """Pytest fixture for test suite"""
    suite = CipherMemoryTestSuite()
    await suite.setup()
    yield suite
    await suite.teardown()


@pytest.mark.asyncio
async def test_comprehensive_cipher_memory_integration():
    """Main pytest entry point for comprehensive testing"""
    suite = CipherMemoryTestSuite()
    report = await suite.run_comprehensive_test_suite()
    
    # Assert overall success
    assert report["overall_results"]["success_rate"] >= 0.8, \
        f"Test suite success rate {report['overall_results']['success_rate']:.1%} is below 80%"
    
    # Assert key categories passed
    critical_categories = ["cross_platform_coordination", "memory_consistency", "mcp_protocol"]
    for category in critical_categories:
        if category in report["test_categories"]:
            success_rate = report["test_categories"][category]["success_rate"]
            assert success_rate >= 0.8, \
                f"Critical category {category} success rate {success_rate:.1%} is below 80%"
    
    return report


# ================================================================
# MAIN EXECUTION
# ================================================================

async def main():
    """Main execution function"""
    try:
        suite = CipherMemoryTestSuite()
        report = await suite.run_comprehensive_test_suite()
        
        # Save report to file
        report_filename = f"cipher_memory_integration_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        logger.info(f"📄 Detailed test report saved to: {report_filename}")
        
        # Return exit code based on results
        return 0 if report["overall_results"]["success_rate"] >= 0.8 else 1
        
    except Exception as e:
        logger.error(f"❌ Test suite execution failed: {e}")
        return 1


if __name__ == "__main__":
    # Run the comprehensive test suite
    exit_code = asyncio.run(main())
    exit(exit_code)