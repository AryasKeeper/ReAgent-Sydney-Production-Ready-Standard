#!/usr/bin/env python3
"""
Role-Based Memory Access Control Testing
========================================

Comprehensive testing for role-based memory access control and collection
filtering across different agent roles in the ReAgent system.

Focus Areas:
- Agent role-specific memory access patterns
- Collection-based filtering and permissions
- Cross-role memory visibility rules
- Memory isolation between agent contexts
- Focus area enforcement and validation
- Role hierarchy and escalation patterns
"""

import asyncio
import pytest
from datetime import datetime, timedelta
from typing import Dict, List, Any, Set

from src.reagent.core.memory import (
    AgentMemoryCoordinator,
    AgentRole,
    MemoryCollection,
    MemoryEntry,
    AgentContext
)

class TestRoleBasedMemoryAccess:
    """Test suite for role-based memory access control"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        """Setup role-based access testing environment"""
        self.coordinator = AgentMemoryCoordinator(
            workspace_key="pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
            byterover_url="https://mcp.byterover.dev"
        )
        await self.coordinator.__aenter__()
        
        # Create sessions for all agent roles
        self.sessions = {}
        for role in AgentRole:
            session_id = await self.coordinator.start_agent_session(
                role, f"Role-based access testing for {role.value}"
            )
            self.sessions[role] = session_id
        
        # Populate test memories for each role
        await self._populate_role_specific_memories()
        
        yield
        
        # Cleanup
        for session_id in self.sessions.values():
            await self.coordinator.end_agent_session(session_id)
        await self.coordinator.__aexit__(None, None, None)
    
    async def _populate_role_specific_memories(self):
        """Populate memory system with role-specific test data"""
        
        # Claude-focused memories (hands-on development)
        claude_memories = [
            {
                "collection": MemoryCollection.DEVELOPMENT_PROGRESS,
                "title": "Feature Implementation Sprint Complete",
                "content": "Completed user authentication feature implementation with JWT tokens, OAuth2 integration, and session management. All unit tests passing, ready for integration testing.",
                "tags": ["development", "authentication", "jwt", "oauth2", "testing", "claude-primary"]
            },
            {
                "collection": MemoryCollection.API_INTEGRATION,
                "title": "OpenAI Embeddings API Integration Deployed",
                "content": "Successfully deployed OpenAI embeddings API integration to production. Implemented rate limiting, error handling, and monitoring. Processing 1000+ requests per minute reliably.",
                "tags": ["api", "openai", "embeddings", "production", "deployment", "claude-primary"]
            },
            {
                "collection": MemoryCollection.BUGS_AND_FIXES,
                "title": "Session Timeout Bug Fix Implementation",
                "content": "Fixed critical session timeout bug in authentication system. Root cause was improper JWT token refresh logic. Implemented proper refresh with exponential backoff.",
                "tags": ["bug-fix", "session", "jwt", "authentication", "timeout", "claude-primary"]
            },
            {
                "collection": MemoryCollection.AGENT_COORDINATION,
                "title": "Development Handoff to Gemini Protocol",
                "content": "Established handoff protocol for completed development work. Includes context preservation, test results, and optimization recommendations for Gemini review.",
                "tags": ["handoff", "development", "gemini", "protocol", "optimization", "claude-primary"]
            }
        ]
        
        # Gemini-focused memories (architectural analysis and optimization)
        gemini_memories = [
            {
                "collection": MemoryCollection.ARCHITECTURE,
                "title": "Database Schema Optimization Analysis",
                "content": "Comprehensive analysis of PostgreSQL schema performance. Identified N+1 query issues in property search. Recommended btree indexes and query optimization strategies.",
                "tags": ["architecture", "database", "postgresql", "optimization", "performance", "gemini-primary"]
            },
            {
                "collection": MemoryCollection.ARCHITECTURE,
                "title": "Microservices Architecture Design Review",
                "content": "Reviewed proposed microservices architecture for ReAgent system. Analyzed service boundaries, communication patterns, and data consistency requirements. Recommended event-driven architecture.",
                "tags": ["architecture", "microservices", "design", "review", "event-driven", "gemini-primary"]  
            },
            {
                "collection": MemoryCollection.BUGS_AND_FIXES,
                "title": "Complex Memory Leak Analysis and Resolution",
                "content": "Deep analysis of memory leak in LangGraph agent orchestration. Identified unclosed async generators and connection pooling issues. Implemented comprehensive fix with monitoring.",
                "tags": ["bug-fix", "memory-leak", "langgraph", "analysis", "monitoring", "gemini-primary"]
            },
            {
                "collection": MemoryCollection.DEVELOPMENT_PROGRESS,
                "title": "Performance Optimization Implementation",
                "content": "Implemented comprehensive performance optimizations based on architectural analysis. Reduced query times by 65%, improved memory usage by 40%, enhanced throughput by 80%.",
                "tags": ["performance", "optimization", "implementation", "metrics", "improvement", "gemini-primary"]
            }
        ]
        
        # Cascade-focused memories (strategic oversight and coordination)
        cascade_memories = [
            {
                "collection": MemoryCollection.ARCHITECTURE,
                "title": "Strategic Technology Architecture Decision",
                "content": "Made strategic decision to adopt hybrid microservices architecture with selective service extraction. Balances development velocity with system scalability and maintainability.",
                "tags": ["strategy", "architecture", "decision", "microservices", "scalability", "cascade-primary"]
            },
            {
                "collection": MemoryCollection.AGENT_COORDINATION,
                "title": "Multi-Agent Development Workflow Optimization",
                "content": "Optimized development workflow between Claude, Gemini, and Cascade agents. Established clear handoff protocols, escalation procedures, and quality gates for efficient collaboration.",
                "tags": ["coordination", "workflow", "optimization", "handoff", "quality", "cascade-primary"]
            },
            {
                "collection": MemoryCollection.DEVELOPMENT_PROGRESS,
                "title": "Project Milestone Achievement and Planning",
                "content": "Achieved major milestone with 85% completion of ReAgent core features. Reviewed progress across all agents, identified critical path items, and planned next phase development strategy.",
                "tags": ["milestone", "planning", "strategy", "progress", "coordination", "cascade-primary"]
            },
            {
                "collection": MemoryCollection.AGENT_COORDINATION,
                "title": "Cross-Platform Memory Integration Strategy",
                "content": "Developed strategy for unified memory integration across Claude CLI, Gemini CLI, and Windsurf using Cipher protocol. Ensures consistent context and seamless agent transitions.",
                "tags": ["strategy", "memory", "integration", "cipher", "cross-platform", "cascade-primary"]
            }
        ]
        
        # Store memories with appropriate agent roles
        memory_sets = [
            (claude_memories, AgentRole.CLAUDE),
            (gemini_memories, AgentRole.GEMINI), 
            (cascade_memories, AgentRole.CASCADE)
        ]
        
        for memories, agent_role in memory_sets:
            for memory_data in memories:
                memory = MemoryEntry(
                    collection=memory_data["collection"],
                    agent_role=agent_role,
                    title=memory_data["title"],
                    content=memory_data["content"],
                    tags=memory_data["tags"],
                    context={
                        "role_access_test": True,
                        "primary_agent": agent_role.value,
                        "test_category": self._categorize_memory_by_role(agent_role, memory_data["collection"])
                    }
                )
                
                await self.coordinator.memory_client.store_memory(memory)
    
    def _categorize_memory_by_role(self, agent_role: AgentRole, collection: MemoryCollection) -> str:
        """Categorize memory by role and collection"""
        role_categories = {
            AgentRole.CLAUDE: {
                MemoryCollection.DEVELOPMENT_PROGRESS: "hands_on_development",
                MemoryCollection.API_INTEGRATION: "integration_work", 
                MemoryCollection.BUGS_AND_FIXES: "rapid_fixes",
                MemoryCollection.AGENT_COORDINATION: "development_handoffs"
            },
            AgentRole.GEMINI: {
                MemoryCollection.ARCHITECTURE: "architectural_analysis",
                MemoryCollection.BUGS_AND_FIXES: "deep_debugging",
                MemoryCollection.DEVELOPMENT_PROGRESS: "optimization_work"
            },
            AgentRole.CASCADE: {
                MemoryCollection.ARCHITECTURE: "strategic_decisions",
                MemoryCollection.AGENT_COORDINATION: "workflow_management",
                MemoryCollection.DEVELOPMENT_PROGRESS: "milestone_oversight"
            }
        }
        
        return role_categories.get(agent_role, {}).get(collection, "general")
    
    @pytest.mark.asyncio
    async def test_agent_context_focus_areas(self):
        """Test that agent contexts have appropriate focus areas"""
        
        # Test Claude context
        claude_context = await self.coordinator.get_session_context(self.sessions[AgentRole.CLAUDE])
        assert claude_context is not None, "Claude context should exist"
        
        claude_focus = set(claude_context.focus_areas)
        expected_claude_focus = {
            MemoryCollection.DEVELOPMENT_PROGRESS,
            MemoryCollection.BUGS_AND_FIXES,
            MemoryCollection.API_INTEGRATION,
            MemoryCollection.AGENT_COORDINATION
        }
        
        assert claude_focus == expected_claude_focus, \
            f"Claude focus areas should be {expected_claude_focus}, got {claude_focus}"
        
        # Test Gemini context
        gemini_context = await self.coordinator.get_session_context(self.sessions[AgentRole.GEMINI])
        assert gemini_context is not None, "Gemini context should exist"
        
        gemini_focus = set(gemini_context.focus_areas)
        expected_gemini_focus = {
            MemoryCollection.ARCHITECTURE,
            MemoryCollection.BUGS_AND_FIXES,
            MemoryCollection.DEVELOPMENT_PROGRESS
        }
        
        assert gemini_focus == expected_gemini_focus, \
            f"Gemini focus areas should be {expected_gemini_focus}, got {gemini_focus}"
        
        # Test Cascade context
        cascade_context = await self.coordinator.get_session_context(self.sessions[AgentRole.CASCADE])
        assert cascade_context is not None, "Cascade context should exist"
        
        cascade_focus = set(cascade_context.focus_areas)
        expected_cascade_focus = {
            MemoryCollection.ARCHITECTURE,
            MemoryCollection.AGENT_COORDINATION,
            MemoryCollection.DEVELOPMENT_PROGRESS
        }
        
        assert cascade_focus == expected_cascade_focus, \
            f"Cascade focus areas should be {expected_cascade_focus}, got {cascade_focus}"
    
    @pytest.mark.asyncio
    async def test_role_specific_memory_filtering(self):
        """Test that each role sees appropriate memories based on their focus"""
        
        # Test Claude-specific memory access
        claude_memories = await self.coordinator.search_memories(
            query="role access test",
            agent_roles=[AgentRole.CLAUDE],
            limit=10
        )
        
        claude_primary_memories = [
            m for m in claude_memories 
            if "claude-primary" in m.tags and m.context.get("role_access_test")
        ]
        
        assert len(claude_primary_memories) > 0, "Should find Claude-primary memories"
        
        # Verify Claude memories are in appropriate collections
        claude_collections = {m.collection for m in claude_primary_memories}
        claude_context = await self.coordinator.get_session_context(self.sessions[AgentRole.CLAUDE])
        
        for collection in claude_collections:
            assert collection in claude_context.focus_areas, \
                f"Claude memory collection {collection} should be in focus areas"
        
        # Test Gemini-specific memory access
        gemini_memories = await self.coordinator.search_memories(
            query="role access test",
            agent_roles=[AgentRole.GEMINI],
            limit=10
        )
        
        gemini_primary_memories = [
            m for m in gemini_memories
            if "gemini-primary" in m.tags and m.context.get("role_access_test")
        ]
        
        assert len(gemini_primary_memories) > 0, "Should find Gemini-primary memories"
        
        # Test Cascade-specific memory access
        cascade_memories = await self.coordinator.search_memories(
            query="role access test",
            agent_roles=[AgentRole.CASCADE],
            limit=10
        )
        
        cascade_primary_memories = [
            m for m in cascade_memories
            if "cascade-primary" in m.tags and m.context.get("role_access_test")
        ]
        
        assert len(cascade_primary_memories) > 0, "Should find Cascade-primary memories"
    
    @pytest.mark.asyncio
    async def test_collection_based_access_control(self):
        """Test access control based on memory collections"""
        
        # Test each agent's access to different collections
        test_collections = [
            MemoryCollection.ARCHITECTURE,
            MemoryCollection.DEVELOPMENT_PROGRESS,
            MemoryCollection.API_INTEGRATION,
            MemoryCollection.BUGS_AND_FIXES,
            MemoryCollection.AGENT_COORDINATION
        ]
        
        access_matrix = {}
        
        for agent_role in AgentRole:
            agent_context = await self.coordinator.get_session_context(self.sessions[agent_role])
            access_matrix[agent_role] = {}
            
            for collection in test_collections:
                # Search for memories in specific collection
                memories = await self.coordinator.search_memories(
                    query="role access test",
                    collections=[collection],
                    limit=5
                )
                
                # Check if agent should have access to this collection
                has_access = collection in agent_context.focus_areas
                found_memories = len(memories) > 0
                
                access_matrix[agent_role][collection] = {
                    "should_have_access": has_access,
                    "found_memories": found_memories,
                    "memory_count": len(memories)
                }
        
        # Validate access patterns
        
        # Claude should have access to development, API, bugs, coordination
        claude_access = access_matrix[AgentRole.CLAUDE]
        assert claude_access[MemoryCollection.DEVELOPMENT_PROGRESS]["should_have_access"], \
            "Claude should have access to development progress"
        assert claude_access[MemoryCollection.API_INTEGRATION]["should_have_access"], \
            "Claude should have access to API integration"
        assert claude_access[MemoryCollection.BUGS_AND_FIXES]["should_have_access"], \
            "Claude should have access to bugs and fixes"
        
        # Gemini should have access to architecture, bugs, development
        gemini_access = access_matrix[AgentRole.GEMINI]
        assert gemini_access[MemoryCollection.ARCHITECTURE]["should_have_access"], \
            "Gemini should have access to architecture"
        assert gemini_access[MemoryCollection.BUGS_AND_FIXES]["should_have_access"], \
            "Gemini should have access to bugs and fixes"
        assert gemini_access[MemoryCollection.DEVELOPMENT_PROGRESS]["should_have_access"], \
            "Gemini should have access to development progress"
        
        # Cascade should have access to architecture, coordination, development
        cascade_access = access_matrix[AgentRole.CASCADE]
        assert cascade_access[MemoryCollection.ARCHITECTURE]["should_have_access"], \
            "Cascade should have access to architecture"
        assert cascade_access[MemoryCollection.AGENT_COORDINATION]["should_have_access"], \
            "Cascade should have access to agent coordination"
        assert cascade_access[MemoryCollection.DEVELOPMENT_PROGRESS]["should_have_access"], \
            "Cascade should have access to development progress"
    
    @pytest.mark.asyncio
    async def test_cross_role_memory_visibility(self):
        """Test visibility of memories across different agent roles"""
        
        # Test cross-role visibility in shared collections
        shared_collections = [
            MemoryCollection.DEVELOPMENT_PROGRESS,  # Shared by all
            MemoryCollection.BUGS_AND_FIXES,       # Shared by Claude and Gemini
            MemoryCollection.ARCHITECTURE           # Shared by Gemini and Cascade
        ]
        
        for collection in shared_collections:
            # Get memories from this collection
            collection_memories = await self.coordinator.search_memories(
                query="role access test",
                collections=[collection],
                limit=20
            )
            
            # Check which agents created memories in this collection
            agents_with_memories = {m.agent_role for m in collection_memories}
            
            if collection == MemoryCollection.DEVELOPMENT_PROGRESS:
                # All agents should have memories here
                assert len(agents_with_memories) == 3, \
                    f"All agents should have development progress memories, found: {agents_with_memories}"
                
            elif collection == MemoryCollection.BUGS_AND_FIXES:
                # Claude and Gemini should have memories here
                expected_agents = {AgentRole.CLAUDE, AgentRole.GEMINI}
                assert agents_with_memories.intersection(expected_agents), \
                    f"Claude and Gemini should have bug fix memories, found: {agents_with_memories}"
                
            elif collection == MemoryCollection.ARCHITECTURE:
                # Gemini and Cascade should have memories here
                expected_agents = {AgentRole.GEMINI, AgentRole.CASCADE}
                assert agents_with_memories.intersection(expected_agents), \
                    f"Gemini and Cascade should have architecture memories, found: {agents_with_memories}"
    
    @pytest.mark.asyncio
    async def test_role_hierarchy_and_escalation(self):
        """Test role hierarchy and escalation patterns"""
        
        # Test escalation from Claude to Gemini
        claude_escalation_memories = await self.coordinator.search_memories(
            query="handoff gemini optimization", 
            collections=[MemoryCollection.AGENT_COORDINATION],
            limit=5
        )
        
        claude_escalation = [
            m for m in claude_escalation_memories
            if m.agent_role == AgentRole.CLAUDE and "gemini" in m.content.lower()
        ]
        
        assert len(claude_escalation) > 0, "Should find Claude-to-Gemini escalation memories"
        
        # Test strategic oversight from Cascade
        cascade_oversight_memories = await self.coordinator.search_memories(
            query="strategic decision architecture",
            collections=[MemoryCollection.ARCHITECTURE],
            limit=5
        )
        
        cascade_oversight = [
            m for m in cascade_oversight_memories
            if m.agent_role == AgentRole.CASCADE and "strategic" in m.content.lower()
        ]
        
        assert len(cascade_oversight) > 0, "Should find Cascade strategic oversight memories"
        
        # Test workflow coordination
        workflow_memories = await self.coordinator.search_memories(
            query="workflow coordination optimization",
            collections=[MemoryCollection.AGENT_COORDINATION],
            limit=5
        )
        
        cascade_workflow = [
            m for m in workflow_memories
            if m.agent_role == AgentRole.CASCADE and "workflow" in m.content.lower()
        ]
        
        assert len(cascade_workflow) > 0, "Should find Cascade workflow coordination memories"
    
    @pytest.mark.asyncio
    async def test_memory_isolation_between_contexts(self):
        """Test memory isolation between different agent contexts"""
        
        # Create agent-specific memories with isolation markers
        isolation_test_memories = [
            {
                "agent": AgentRole.CLAUDE,
                "memory": MemoryEntry(
                    collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                    agent_role=AgentRole.CLAUDE,
                    title="Claude-Only Development Task",
                    content="This is a Claude-specific development task that should not be directly visible to other agents in their focused searches.",
                    tags=["claude-only", "isolation-test", "development"],
                    context={"isolation_test": True, "visibility": "claude-only"}
                )
            },
            {
                "agent": AgentRole.GEMINI,
                "memory": MemoryEntry(
                    collection=MemoryCollection.ARCHITECTURE,
                    agent_role=AgentRole.GEMINI,
                    title="Gemini-Only Architecture Analysis",
                    content="This is a Gemini-specific architectural analysis that should not be directly visible to other agents in their focused searches.",
                    tags=["gemini-only", "isolation-test", "architecture"],
                    context={"isolation_test": True, "visibility": "gemini-only"}
                )
            },
            {
                "agent": AgentRole.CASCADE,
                "memory": MemoryEntry(
                    collection=MemoryCollection.AGENT_COORDINATION,
                    agent_role=AgentRole.CASCADE,
                    title="Cascade-Only Strategic Planning",
                    content="This is a Cascade-specific strategic planning session that should not be directly visible to other agents in their focused searches.",
                    tags=["cascade-only", "isolation-test", "strategy"],
                    context={"isolation_test": True, "visibility": "cascade-only"}
                )
            }
        ]
        
        # Store isolation test memories
        for memory_info in isolation_test_memories:
            await self.coordinator.memory_client.store_memory(memory_info["memory"])
        
        # Test isolation by searching from each agent's perspective
        for agent_role in AgentRole:
            # Search for isolation test memories
            agent_memories = await self.coordinator.search_memories(
                query="isolation test",
                agent_roles=[agent_role],
                limit=10
            )
            
            isolation_memories = [
                m for m in agent_memories 
                if m.context.get("isolation_test") and m.agent_role == agent_role
            ]
            
            # Agent should primarily see their own isolation memories
            assert len(isolation_memories) > 0, \
                f"{agent_role.value} should see their own isolation test memories"
            
            # Verify memory belongs to correct agent
            for memory in isolation_memories:
                assert memory.agent_role == agent_role, \
                    f"Isolation memory should belong to {agent_role.value}"
                
                expected_visibility = f"{agent_role.value}-only"
                assert memory.context.get("visibility") == expected_visibility, \
                    f"Memory should have {expected_visibility} visibility"
    
    @pytest.mark.asyncio
    async def test_focus_area_enforcement(self):
        """Test enforcement of focus areas in memory operations"""
        
        # Test focused searches for each agent
        for agent_role in AgentRole:
            agent_context = await self.coordinator.get_session_context(self.sessions[agent_role])
            
            # Search within focus areas
            focused_memories = await self.coordinator.search_memories(
                query="role access test",
                collections=agent_context.focus_areas,
                limit=20
            )
            
            # All returned memories should be in agent's focus areas
            for memory in focused_memories:
                if memory.context.get("role_access_test"):
                    assert memory.collection in agent_context.focus_areas, \
                        f"{agent_role.value} search returned memory from non-focus collection {memory.collection}"
            
            # Test out-of-focus collection access
            all_collections = set(MemoryCollection)
            out_of_focus_collections = all_collections - set(agent_context.focus_areas)
            
            if out_of_focus_collections:
                # Searching in out-of-focus collections should return fewer or no results
                out_of_focus_memories = await self.coordinator.search_memories(
                    query="role access test",
                    collections=list(out_of_focus_collections),
                    limit=20
                )
                
                # Verify that agent-specific memories are not in out-of-focus results
                agent_specific_out_of_focus = [
                    m for m in out_of_focus_memories
                    if m.agent_role == agent_role and m.context.get("role_access_test")
                ]
                
                # Agent shouldn't have many memories in out-of-focus collections
                assert len(agent_specific_out_of_focus) == 0, \
                    f"{agent_role.value} should not have memories in out-of-focus collections"
    
    @pytest.mark.asyncio
    async def test_recent_context_role_filtering(self):
        """Test role-based filtering in recent context retrieval"""
        
        # Get recent context for each agent
        for agent_role in AgentRole:
            recent_memories = await self.coordinator.get_recent_context(
                agent_role=agent_role,
                hours_back=24,
                limit=10
            )
            
            # Verify recent memories are relevant to agent role
            agent_context = await self.coordinator.get_session_context(self.sessions[agent_role])
            
            for memory in recent_memories:
                # Memory should be in agent's focus areas or created by the agent
                is_in_focus = memory.collection in agent_context.focus_areas
                is_agent_created = memory.agent_role == agent_role
                
                assert is_in_focus or is_agent_created, \
                    f"Recent memory for {agent_role.value} should be in focus areas or agent-created"
    
    @pytest.mark.asyncio 
    async def test_role_based_memory_statistics(self):
        """Test role-based memory statistics and distribution"""
        
        # Gather statistics for each agent role
        role_statistics = {}
        
        for agent_role in AgentRole:
            # Get all memories for this agent
            agent_memories = await self.coordinator.search_memories(
                query="role access test",
                agent_roles=[agent_role],
                limit=50
            )
            
            test_memories = [m for m in agent_memories if m.context.get("role_access_test")]
            
            # Calculate statistics
            collections_used = {}
            for memory in test_memories:
                collection = memory.collection
                if collection in collections_used:
                    collections_used[collection] += 1
                else:
                    collections_used[collection] = 1
            
            agent_context = await self.coordinator.get_session_context(self.sessions[agent_role])
            
            role_statistics[agent_role] = {
                "total_memories": len(test_memories),
                "collections_used": collections_used,
                "focus_areas": agent_context.focus_areas,
                "collection_coverage": len(collections_used) / len(agent_context.focus_areas) if agent_context.focus_areas else 0
            }
        
        # Validate statistics
        for agent_role, stats in role_statistics.items():
            # Each agent should have created some test memories
            assert stats["total_memories"] > 0, \
                f"{agent_role.value} should have created test memories"
            
            # Most memories should be in focus areas
            focus_area_memories = sum(
                count for collection, count in stats["collections_used"].items()
                if collection in stats["focus_areas"]
            )
            
            focus_coverage = focus_area_memories / stats["total_memories"] if stats["total_memories"] > 0 else 0
            assert focus_coverage > 0.5, \
                f"{agent_role.value} should have >50% of memories in focus areas, got {focus_coverage:.2f}"
        
        # Validate role-specific patterns
        
        # Claude should have significant API integration and development progress memories
        claude_stats = role_statistics[AgentRole.CLAUDE]
        assert MemoryCollection.API_INTEGRATION in claude_stats["collections_used"], \
            "Claude should have API integration memories"
        assert MemoryCollection.DEVELOPMENT_PROGRESS in claude_stats["collections_used"], \
            "Claude should have development progress memories"
        
        # Gemini should have significant architecture memories
        gemini_stats = role_statistics[AgentRole.GEMINI]
        assert MemoryCollection.ARCHITECTURE in gemini_stats["collections_used"], \
            "Gemini should have architecture memories"
        
        # Cascade should have significant coordination memories
        cascade_stats = role_statistics[AgentRole.CASCADE]
        assert MemoryCollection.AGENT_COORDINATION in cascade_stats["collections_used"], \
            "Cascade should have agent coordination memories"