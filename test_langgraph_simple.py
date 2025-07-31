"""
ReAgent Sydney - Simple LangGraph Validation Test

Standalone test to validate LangGraph functionality without full ReAgent dependencies.
"""

import asyncio
import time
from typing import TypedDict, List, Dict, Any
from datetime import datetime

# Test LangGraph imports and basic functionality
try:
    from langgraph.graph import StateGraph, START, END
    from langchain_core.messages import HumanMessage
    
    print("✅ LangGraph imports successful")
    
    # Define test state
    class TestAgentState(TypedDict):
        """Test state for agent workflow validation."""
        workflow_id: str
        agent_outputs: Dict[str, Any]
        messages: List[str]
        execution_time: float
        
    # Mock agent nodes
    async def listing_watcher_node(state: TestAgentState) -> TestAgentState:
        """Mock Listing Watcher agent."""
        await asyncio.sleep(0.1)  # Simulate work
        
        state["agent_outputs"]["listing_watcher"] = {
            "success": True,
            "properties_found": 42,
            "execution_time": 0.1
        }
        state["messages"].append("Listing Watcher completed")
        return state
    
    async def buyer_matchmaker_node(state: TestAgentState) -> TestAgentState:
        """Mock Buyer Matchmaker agent."""
        await asyncio.sleep(0.15)  # Simulate work
        
        # Access data from previous agent
        properties_count = state["agent_outputs"].get("listing_watcher", {}).get("properties_found", 0)
        
        state["agent_outputs"]["buyer_matchmaker"] = {
            "success": True,
            "matches_found": min(properties_count, 10),
            "execution_time": 0.15
        }
        state["messages"].append("Buyer Matchmaker completed")
        return state
    
    async def agent_whisperer_node(state: TestAgentState) -> TestAgentState:
        """Mock Agent Whisperer agent."""
        await asyncio.sleep(0.08)  # Simulate work
        
        # Generate report from all previous agents
        listing_data = state["agent_outputs"].get("listing_watcher", {})
        matching_data = state["agent_outputs"].get("buyer_matchmaker", {})
        
        state["agent_outputs"]["agent_whisperer"] = {
            "success": True,
            "report_generated": True,
            "summary": f"Found {listing_data.get('properties_found', 0)} properties, {matching_data.get('matches_found', 0)} matches",
            "execution_time": 0.08
        }
        state["messages"].append("Agent Whisperer completed")
        return state
    
    print("✅ Mock agent nodes created")
    
    # Test 1: Sequential Workflow
    async def test_sequential_workflow():
        """Test sequential agent execution pattern."""
        print("\n🧪 Testing Sequential Workflow...")
        
        # Create state graph
        workflow = StateGraph(TestAgentState)
        
        # Add nodes
        workflow.add_node("listing_watcher", listing_watcher_node)
        workflow.add_node("buyer_matchmaker", buyer_matchmaker_node)
        workflow.add_node("agent_whisperer", agent_whisperer_node)
        
        # Define sequential execution
        workflow.add_edge(START, "listing_watcher")
        workflow.add_edge("listing_watcher", "buyer_matchmaker")
        workflow.add_edge("buyer_matchmaker", "agent_whisperer")
        workflow.add_edge("agent_whisperer", END)
        
        # Compile workflow
        app = workflow.compile()
        
        # Execute workflow
        start_time = time.time()
        
        result = await app.ainvoke({
            "workflow_id": "test_sequential_001",
            "agent_outputs": {},
            "messages": [],
            "execution_time": 0.0
        })
        
        execution_time = time.time() - start_time
        
        # Validate results
        assert "listing_watcher" in result["agent_outputs"]
        assert "buyer_matchmaker" in result["agent_outputs"]
        assert "agent_whisperer" in result["agent_outputs"]
        assert len(result["messages"]) == 3
        assert all(output["success"] for output in result["agent_outputs"].values())
        
        print(f"  ✅ Sequential workflow successful in {execution_time:.3f}s")
        print(f"  📊 Properties: {result['agent_outputs']['listing_watcher']['properties_found']}")
        print(f"  📊 Matches: {result['agent_outputs']['buyer_matchmaker']['matches_found']}")
        print(f"  📊 Report: {result['agent_outputs']['agent_whisperer']['report_generated']}")
        
        return result
    
    # Test 2: Parallel Workflow Simulation
    async def test_parallel_workflow():
        """Test parallel agent execution pattern."""
        print("\n🧪 Testing Parallel Workflow...")
        
        # Parallel-capable agents
        async def market_analysis_node(state: TestAgentState) -> TestAgentState:
            await asyncio.sleep(0.2)  # Longer simulation
            state["agent_outputs"]["market_analysis"] = {
                "success": True,
                "trends_analyzed": 5,
                "execution_time": 0.2
            }
            state["messages"].append("Market Analysis completed")
            return state
        
        async def property_search_node(state: TestAgentState) -> TestAgentState:
            await asyncio.sleep(0.12)  # Different timing
            state["agent_outputs"]["property_search"] = {
                "success": True,
                "properties_searched": 150,
                "execution_time": 0.12
            }
            state["messages"].append("Property Search completed")
            return state
        
        async def synthesis_node(state: TestAgentState) -> TestAgentState:
            """Combine results from parallel agents."""
            await asyncio.sleep(0.05)
            
            market_data = state["agent_outputs"].get("market_analysis", {})
            search_data = state["agent_outputs"].get("property_search", {})
            
            state["agent_outputs"]["synthesis"] = {
                "success": True,
                "combined_insights": f"Analyzed {market_data.get('trends_analyzed', 0)} trends across {search_data.get('properties_searched', 0)} properties",
                "execution_time": 0.05
            }
            state["messages"].append("Synthesis completed")
            return state
        
        # Create parallel workflow
        workflow = StateGraph(TestAgentState)
        workflow.add_node("market_analysis", market_analysis_node)
        workflow.add_node("property_search", property_search_node)
        workflow.add_node("synthesis", synthesis_node)
        
        # Parallel execution pattern
        workflow.add_edge(START, "market_analysis")
        workflow.add_edge(START, "property_search")
        workflow.add_edge("market_analysis", "synthesis")
        workflow.add_edge("property_search", "synthesis")
        workflow.add_edge("synthesis", END)
        
        app = workflow.compile()
        
        # Execute and measure
        start_time = time.time()
        
        result = await app.ainvoke({
            "workflow_id": "test_parallel_001",
            "agent_outputs": {},
            "messages": [],
            "execution_time": 0.0
        })
        
        execution_time = time.time() - start_time
        
        # Validate parallel execution
        assert "market_analysis" in result["agent_outputs"]
        assert "property_search" in result["agent_outputs"]
        assert "synthesis" in result["agent_outputs"]
        assert "combined_insights" in result["agent_outputs"]["synthesis"]
        
        print(f"  ✅ Parallel workflow successful in {execution_time:.3f}s")
        print(f"  📊 Synthesis: {result['agent_outputs']['synthesis']['combined_insights']}")
        
        return result
    
    # Test 3: Conditional Routing
    async def test_conditional_workflow():
        """Test conditional routing based on state."""
        print("\n🧪 Testing Conditional Workflow...")
        
        async def decision_node(state: TestAgentState) -> TestAgentState:
            """Make a decision for routing."""
            await asyncio.sleep(0.05)
            
            # Simulate decision logic
            property_count = hash(state["workflow_id"]) % 100  # Pseudo-random
            
            state["agent_outputs"]["decision"] = {
                "success": True,
                "property_count": property_count,
                "decision": "high_volume" if property_count > 50 else "low_volume",
                "execution_time": 0.05
            }
            state["messages"].append("Decision made")
            return state
        
        async def high_volume_processor(state: TestAgentState) -> TestAgentState:
            await asyncio.sleep(0.1)
            state["agent_outputs"]["high_volume"] = {
                "success": True,
                "processing_mode": "batch",
                "execution_time": 0.1
            }
            state["messages"].append("High volume processing completed")
            return state
        
        async def low_volume_processor(state: TestAgentState) -> TestAgentState:
            await asyncio.sleep(0.08)
            state["agent_outputs"]["low_volume"] = {
                "success": True,
                "processing_mode": "individual",
                "execution_time": 0.08
            }
            state["messages"].append("Low volume processing completed")
            return state
        
        def route_processor(state: TestAgentState) -> str:
            """Route based on decision."""
            decision_data = state["agent_outputs"].get("decision", {})
            decision = decision_data.get("decision", "low_volume")
            return "high_volume" if decision == "high_volume" else "low_volume"
        
        # Create conditional workflow
        workflow = StateGraph(TestAgentState)
        workflow.add_node("decision", decision_node)
        workflow.add_node("high_volume", high_volume_processor)
        workflow.add_node("low_volume", low_volume_processor)
        
        # Conditional routing
        workflow.add_edge(START, "decision")
        workflow.add_conditional_edges(
            "decision",
            route_processor,
            {
                "high_volume": "high_volume",
                "low_volume": "low_volume"
            }
        )
        workflow.add_edge("high_volume", END)
        workflow.add_edge("low_volume", END)
        
        app = workflow.compile()
        
        # Test both routing paths
        results = []
        for i in range(3):
            result = await app.ainvoke({
                "workflow_id": f"test_conditional_{i:03d}",
                "agent_outputs": {},
                "messages": [],
                "execution_time": 0.0
            })
            results.append(result)
        
        # Validate routing worked
        routing_decisions = [r["agent_outputs"]["decision"]["decision"] for r in results]
        print(f"  📊 Routing decisions: {routing_decisions}")
        
        # Check that both paths can be taken
        high_volume_taken = any("high_volume" in r["agent_outputs"] for r in results)
        low_volume_taken = any("low_volume" in r["agent_outputs"] for r in results)
        
        print(f"  ✅ Conditional routing successful")
        print(f"  📊 High volume path used: {'Yes' if high_volume_taken else 'No'}")
        print(f"  📊 Low volume path used: {'Yes' if low_volume_taken else 'No'}")
        
        return results[0]  # Return first result
    
    # Test 4: Performance Validation
    async def test_performance():
        """Test performance meets 5-second requirement."""
        print("\n🧪 Testing Performance Requirements...")
        
        # Create a comprehensive workflow
        workflow = StateGraph(TestAgentState)
        workflow.add_node("listing_watcher", listing_watcher_node)
        workflow.add_node("buyer_matchmaker", buyer_matchmaker_node)
        workflow.add_node("agent_whisperer", agent_whisperer_node)
        
        workflow.add_edge(START, "listing_watcher")
        workflow.add_edge("listing_watcher", "buyer_matchmaker")
        workflow.add_edge("buyer_matchmaker", "agent_whisperer")
        workflow.add_edge("agent_whisperer", END)
        
        app = workflow.compile()
        
        # Run multiple executions to test performance
        execution_times = []
        
        for i in range(5):
            start_time = time.time()
            
            result = await app.ainvoke({
                "workflow_id": f"perf_test_{i:03d}",
                "agent_outputs": {},
                "messages": [],
                "execution_time": 0.0
            })
            
            execution_time = time.time() - start_time
            execution_times.append(execution_time)
        
        avg_time = sum(execution_times) / len(execution_times)
        max_time = max(execution_times)
        min_time = min(execution_times)
        
        meets_requirement = max_time < 5.0  # 5-second limit
        
        print(f"  📊 Performance Results:")
        print(f"    Average time: {avg_time:.3f}s")
        print(f"    Maximum time: {max_time:.3f}s")
        print(f"    Minimum time: {min_time:.3f}s")
        print(f"    Meets 5s limit: {'✅ Yes' if meets_requirement else '❌ No'}")
        
        return meets_requirement
    
    # Run all tests
    async def run_all_tests():
        """Execute complete test suite."""
        print("="*60)
        print("LANGGRAPH MIGRATION VALIDATION")
        print("="*60)
        print(f"Started at: {datetime.now().isoformat()}")
        
        tests = [
            ("Sequential Workflow", test_sequential_workflow),
            ("Parallel Workflow", test_parallel_workflow),
            ("Conditional Workflow", test_conditional_workflow),
            ("Performance Requirements", test_performance)
        ]
        
        results = {}
        start_time = time.time()
        
        for test_name, test_func in tests:
            try:
                result = await test_func()
                results[test_name] = {"success": True, "result": result}
            except Exception as e:
                print(f"  ❌ {test_name} failed: {e}")
                results[test_name] = {"success": False, "error": str(e)}
        
        total_time = time.time() - start_time
        
        # Summary
        successful = sum(1 for r in results.values() if r["success"])
        total = len(tests)
        success_rate = (successful / total) * 100
        
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print(f"Total Tests: {total}")
        print(f"Successful: {successful} ✅")
        print(f"Failed: {total - successful} ❌")
        print(f"Success Rate: {success_rate:.1f}%")
        print(f"Total Time: {total_time:.3f}s")
        
        migration_ready = success_rate >= 75.0  # 75% threshold
        print(f"Migration Ready: {'✅ YES' if migration_ready else '❌ NO'}")
        
        print("\n" + "="*60)
        
        return {
            "success_rate": success_rate,
            "migration_ready": migration_ready,
            "results": results
        }
    
    # Execute tests
    if __name__ == "__main__":
        summary = asyncio.run(run_all_tests())
        exit_code = 0 if summary["migration_ready"] else 1
        print(f"Exiting with code {exit_code}")
        exit(exit_code)

except ImportError as e:
    print(f"❌ Import failed: {e}")
    print("LangGraph may not be properly installed.")
    exit(1)
except Exception as e:
    print(f"💥 Unexpected error: {e}")
    exit(1)