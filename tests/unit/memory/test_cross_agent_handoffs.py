#!/usr/bin/env python3
"""
Cross-Agent Handoff Protocol Testing
===================================

Specialized tests for validating cross-agent handoff protocols and coordination
mechanisms between Claude CLI, Gemini CLI, and Windsurf integration.

Focus Areas:
- Handoff initiation and acknowledgment
- Context preservation across agents
- Priority handling and escalation
- Handoff queue management
- State transition validation
"""

import asyncio
import pytest
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Any

from src.reagent.core.memory import (
    AgentMemoryCoordinator,
    AgentRole,
    MemoryCollection,
    CrossAgentHandoff
)

class TestCrossAgentHandoffs:
    """Test suite for cross-agent handoff protocols"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        """Setup test environment"""
        self.coordinator = AgentMemoryCoordinator(
            workspace_key="pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
            byterover_url="https://mcp.byterover.dev"
        )
        await self.coordinator.__aenter__()
        
        # Create test sessions
        self.claude_session = await self.coordinator.start_agent_session(
            AgentRole.CLAUDE, "Cross-agent handoff testing"
        )
        self.gemini_session = await self.coordinator.start_agent_session(
            AgentRole.GEMINI, "Cross-agent handoff testing"  
        )
        self.cascade_session = await self.coordinator.start_agent_session(
            AgentRole.CASCADE, "Cross-agent handoff testing"
        )
        
        yield
        
        # Cleanup
        await self.coordinator.end_agent_session(self.claude_session)
        await self.coordinator.end_agent_session(self.gemini_session)
        await self.coordinator.end_agent_session(self.cascade_session)
        await self.coordinator.__aexit__(None, None, None)
    
    @pytest.mark.asyncio
    async def test_basic_handoff_creation(self):
        """Test basic handoff creation between agents"""
        
        # Claude initiates handoff to Gemini
        handoff_id = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="completion",
            context_description="Feature development completed, ready for optimization review",
            current_state={"development_complete": True, "tests_passing": True},
            next_steps=["Review performance", "Optimize code", "Update documentation"],
            priority="high"
        )
        
        assert handoff_id is not None
        assert handoff_id.startswith("handoff_")
        
        # Check handoff appears in Gemini's queue
        pending_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        assert len(pending_handoffs) > 0
        
        # Verify handoff details
        handoff = pending_handoffs[0]
        assert handoff.from_agent == AgentRole.CLAUDE
        assert handoff.to_agent == AgentRole.GEMINI
        assert handoff.handoff_type == "completion"
        assert handoff.priority == "high"
        assert "Feature development completed" in handoff.context
    
    @pytest.mark.asyncio
    async def test_handoff_priority_handling(self):
        """Test handoff priority handling and queue ordering"""
        
        # Create handoffs with different priorities
        low_handoff = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="coordination",
            context_description="Low priority coordination task",
            current_state={"status": "ongoing"},
            next_steps=["Review when time permits"],
            priority="low"
        )
        
        high_handoff = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="escalation",
            context_description="Critical issue requiring immediate attention",
            current_state={"critical_error": True},
            next_steps=["Immediate investigation required"],
            priority="high"
        )
        
        medium_handoff = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="completion",
            context_description="Medium priority completion task",
            current_state={"partially_complete": True},
            next_steps=["Complete remaining work"],
            priority="medium"
        )
        
        # Get pending handoffs
        pending_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        
        # Verify multiple handoffs exist
        assert len(pending_handoffs) >= 3
        
        # Check that priorities are preserved
        priorities = [h.priority for h in pending_handoffs]
        assert "high" in priorities
        assert "medium" in priorities
        assert "low" in priorities
    
    @pytest.mark.asyncio
    async def test_handoff_context_preservation(self):
        """Test that context is preserved across handoffs"""
        
        # Store initial context
        await self.coordinator.store_development_progress(
            milestone="Initial Development Phase",
            progress_description="Completed user authentication system",
            completion_percentage=75,
            context={
                "phase": "development",
                "features_complete": ["auth", "user_management"],
                "next_phase": "optimization"
            }
        )
        
        # Create handoff with rich context
        handoff_context = {
            "completed_features": ["authentication", "user_management", "session_handling"],
            "performance_metrics": {"response_time": "200ms", "throughput": "1000 req/s"},
            "known_issues": ["memory_leak_investigation", "slow_queries"],
            "dependencies": ["database_optimization", "cache_implementation"],
            "technical_debt": ["refactor_auth_module", "update_dependencies"]
        }
        
        handoff_id = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="completion",
            context_description="Development phase complete, optimization needed",
            current_state=handoff_context,
            next_steps=[
                "Analyze performance bottlenecks",
                "Implement caching strategy",
                "Resolve memory leak",
                "Optimize database queries"
            ],
            priority="high"
        )
        
        # Retrieve handoff and verify context preservation
        pending_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        target_handoff = next((h for h in pending_handoffs if "optimization needed" in h.context), None)
        
        assert target_handoff is not None
        assert target_handoff.current_state["completed_features"] == handoff_context["completed_features"]
        assert target_handoff.current_state["performance_metrics"]["response_time"] == "200ms"
        assert "memory_leak_investigation" in target_handoff.current_state["known_issues"]
        assert len(target_handoff.next_steps) == 4
    
    @pytest.mark.asyncio
    async def test_handoff_acknowledgment_workflow(self):
        """Test complete handoff acknowledgment workflow"""
        
        # Create handoff
        handoff_id = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="completion",
            context_description="Ready for architectural review",
            current_state={"implementation_complete": True},
            next_steps=["Architectural review", "Code optimization"],
            priority="medium"
        )
        
        # Verify handoff exists in queue
        pending_before = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        assert len(pending_before) > 0
        
        # Acknowledge handoff
        await self.coordinator.acknowledge_handoff(handoff_id, self.gemini_session)
        
        # Store acknowledgment activity
        await self.coordinator.store_development_progress(
            milestone="Handoff Acknowledged",
            progress_description="Received handoff from Claude, beginning architectural review",
            completion_percentage=10,
            context={
                "handoff_acknowledged": True,
                "handoff_id": handoff_id,
                "previous_agent": "claude",
                "current_agent": "gemini"
            }
        )
        
        # Verify acknowledgment was recorded
        recent_memories = await self.coordinator.get_recent_context(
            AgentRole.GEMINI, hours_back=1, limit=5
        )
        
        acknowledgment_memory = next(
            (m for m in recent_memories if "Handoff Acknowledged" in m.title), None
        )
        assert acknowledgment_memory is not None
        assert acknowledgment_memory.context.get("handoff_acknowledged") is True
    
    @pytest.mark.asyncio
    async def test_escalation_handoff_chain(self):
        """Test escalation through handoff chain: Claude -> Gemini -> Cascade"""
        
        # Step 1: Claude encounters complex issue
        issue_context = {
            "issue_type": "complex_architectural_decision",
            "attempts_made": ["approach_a", "approach_b"],
            "blockers": ["performance_constraints", "scalability_concerns"],
            "time_spent_hours": 8,
            "requires_senior_review": True
        }
        
        # Claude escalates to Gemini
        claude_to_gemini = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="escalation",
            context_description="Complex architectural decision requires senior analysis",
            current_state=issue_context,
            next_steps=["Analyze architectural options", "Evaluate trade-offs", "Make recommendation"],
            priority="high"
        )
        
        # Step 2: Gemini analyzes and escalates to Cascade if needed
        gemini_analysis = {
            "analysis_complete": True,
            "options_evaluated": ["microservices", "modular_monolith", "hybrid_approach"],
            "trade_offs_identified": True,
            "recommendation": "hybrid_approach",
            "requires_executive_decision": True,
            "impact_assessment": "high"
        }
        
        # Gemini escalates to Cascade
        gemini_to_cascade = await self.coordinator.initiate_handoff(
            from_session=self.gemini_session,
            to_agent=AgentRole.CASCADE,
            handoff_type="escalation",
            context_description="Architectural decision analysis complete, executive decision needed",
            current_state={**issue_context, **gemini_analysis},
            next_steps=["Review analysis", "Make architectural decision", "Communicate decision"],
            priority="high"
        )
        
        # Verify escalation chain
        gemini_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        cascade_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.CASCADE)
        
        assert len(gemini_handoffs) > 0
        assert len(cascade_handoffs) > 0
        
        # Verify context enrichment through chain
        cascade_handoff = next(
            (h for h in cascade_handoffs if "executive decision needed" in h.context), None
        )
        assert cascade_handoff is not None
        assert cascade_handoff.current_state["attempts_made"] == ["approach_a", "approach_b"]
        assert cascade_handoff.current_state["analysis_complete"] is True
        assert cascade_handoff.current_state["recommendation"] == "hybrid_approach"
    
    @pytest.mark.asyncio
    async def test_handoff_type_validation(self):
        """Test different handoff types and their behaviors"""
        
        handoff_types = ["completion", "escalation", "coordination"]
        
        for handoff_type in handoff_types:
            handoff_id = await self.coordinator.initiate_handoff(
                from_session=self.claude_session,
                to_agent=AgentRole.GEMINI,
                handoff_type=handoff_type,
                context_description=f"Testing {handoff_type} handoff type",
                current_state={"handoff_type_test": True, "type": handoff_type},
                next_steps=[f"Process {handoff_type} handoff"],
                priority="medium"
            )
            
            assert handoff_id is not None
        
        # Verify all handoff types were created
        pending_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        handoff_types_found = {h.handoff_type for h in pending_handoffs 
                              if h.current_state.get("handoff_type_test")}
        
        assert len(handoff_types_found) == 3
        assert "completion" in handoff_types_found
        assert "escalation" in handoff_types_found
        assert "coordination" in handoff_types_found
    
    @pytest.mark.asyncio
    async def test_concurrent_handoffs(self):
        """Test handling of concurrent handoffs from multiple agents"""
        
        # Create concurrent handoffs from multiple agents
        async def create_handoff(from_session, agent_name, index):
            return await self.coordinator.initiate_handoff(
                from_session=from_session,
                to_agent=AgentRole.CASCADE,
                handoff_type="coordination",
                context_description=f"Concurrent handoff {index} from {agent_name}",
                current_state={"concurrent_test": True, "agent": agent_name, "index": index},
                next_steps=[f"Process concurrent handoff {index}"],
                priority="medium"
            )
        
        # Create concurrent handoffs
        tasks = [
            create_handoff(self.claude_session, "claude", 1),
            create_handoff(self.claude_session, "claude", 2),
            create_handoff(self.gemini_session, "gemini", 3),
            create_handoff(self.gemini_session, "gemini", 4)
        ]
        
        handoff_ids = await asyncio.gather(*tasks)
        
        # Verify all handoffs were created
        assert all(hid is not None for hid in handoff_ids)
        assert len(set(handoff_ids)) == 4  # All unique
        
        # Verify all handoffs appear in Cascade's queue
        cascade_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.CASCADE)
        concurrent_handoffs = [h for h in cascade_handoffs 
                             if h.current_state.get("concurrent_test")]
        
        assert len(concurrent_handoffs) >= 4
        
        # Verify different agents are represented
        agents_represented = {h.current_state["agent"] for h in concurrent_handoffs}
        assert "claude" in agents_represented
        assert "gemini" in agents_represented
    
    @pytest.mark.asyncio 
    async def test_handoff_memory_storage(self):
        """Test that handoffs are properly stored in memory system"""
        
        # Create handoff
        handoff_id = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="completion",
            context_description="Testing handoff memory storage",
            current_state={"memory_test": True},
            next_steps=["Verify memory storage"],
            priority="low"
        )
        
        # Search for handoff in memory system
        handoff_memories = await self.coordinator.search_memories(
            query="handoff memory storage",
            collections=[MemoryCollection.AGENT_COORDINATION],
            limit=5
        )
        
        # Verify handoff was stored as memory
        assert len(handoff_memories) > 0
        
        handoff_memory = next(
            (m for m in handoff_memories if "Testing handoff memory storage" in m.content), None
        )
        assert handoff_memory is not None
        assert handoff_memory.collection == MemoryCollection.AGENT_COORDINATION
        assert "handoff" in handoff_memory.tags
    
    @pytest.mark.asyncio
    async def test_handoff_failure_handling(self):
        """Test handling of handoff failures and edge cases"""
        
        # Test handoff to non-existent session
        with pytest.raises(ValueError):
            await self.coordinator.initiate_handoff(
                from_session="non_existent_session",
                to_agent=AgentRole.GEMINI,
                handoff_type="completion",
                context_description="This should fail",
                current_state={},
                next_steps=[],
                priority="medium"
            )
        
        # Test handoff with invalid priority
        handoff_id = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="completion", 
            context_description="Testing invalid priority handling",
            current_state={},
            next_steps=[],
            priority="invalid_priority"  # Should be handled gracefully
        )
        
        # Should still create handoff but with normalized priority
        assert handoff_id is not None
        
        # Test empty context handling
        empty_handoff_id = await self.coordinator.initiate_handoff(
            from_session=self.claude_session,
            to_agent=AgentRole.GEMINI,
            handoff_type="coordination",
            context_description="",  # Empty description
            current_state={},        # Empty state
            next_steps=[],          # Empty steps
            priority="low"
        )
        
        assert empty_handoff_id is not None
        
        # Verify empty handoff is handled gracefully
        pending_handoffs = await self.coordinator.get_pending_handoffs(AgentRole.GEMINI)
        empty_handoff = next(
            (h for h in pending_handoffs if not h.context or h.context == ""), None
        )
        assert empty_handoff is not None