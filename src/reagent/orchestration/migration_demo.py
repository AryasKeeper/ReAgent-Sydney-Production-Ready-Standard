"""
ReAgent Sydney - CrewAI to LangGraph Migration Demo

Demonstrates the migration from CrewAI orchestration to LangGraph
while preserving all existing agent functionality.
"""

import asyncio
import time
from typing import Dict, Any
from datetime import datetime

from reagent.orchestration import (
    LangGraphOrchestrator, 
    create_sequential_workflow,
    create_parallel_workflow,
    create_property_analysis_workflow,
    create_market_intelligence_workflow
)
from reagent.orchestration.state import WorkflowMode

# Import existing agents (these remain unchanged)
from reagent.agents.listing_watcher.agent import ListingWatcherAgent
from reagent.agents.buyer_matchmaker.agent import BuyerMatchmakerAgent
from reagent.agents.suburb_signal.agent import SuburbSignalAgent
from reagent.agents.seller_strategy.agent import SellerStrategyAgent
from reagent.agents.off_market_radar.agent import OffMarketRadarAgent
from reagent.agents.agent_whisperer.agent import AgentWhispererAgent

import structlog


logger = structlog.get_logger(__name__)


class MigrationDemo:
    """
    Demonstration of CrewAI to LangGraph migration.
    
    Shows side-by-side comparison of old CrewAI patterns
    with new LangGraph implementations.
    """
    
    def __init__(self):
        self.orchestrator = None
        
    async def initialize(self):
        """Initialize the LangGraph orchestrator with all agents."""
        
        logger.info("Initializing LangGraph orchestrator...")
        
        # Create orchestrator
        self.orchestrator = LangGraphOrchestrator(
            enable_persistence=True,
            max_concurrent_workflows=5
        )
        
        # Initialize all agents (exactly as they were with CrewAI)
        agents = {
            "listing_watcher": ListingWatcherAgent(),
            "buyer_matchmaker": BuyerMatchmakerAgent(),
            "suburb_signal": SuburbSignalAgent(),
            "seller_strategy": SellerStrategyAgent(),
            "off_market_radar": OffMarketRadarAgent(),
            "agent_whisperer": AgentWhispererAgent()
        }
        
        # Register all agents with orchestrator
        for agent_name, agent in agents.items():
            # Define dependencies based on ReAgent workflow patterns
            dependencies = self._get_agent_dependencies(agent_name)
            
            self.orchestrator.register_agent(
                agent=agent,
                node_name=agent_name,
                dependencies=dependencies,
                timeout_seconds=300
            )
        
        # Initialize orchestrator
        await self.orchestrator.initialize()
        
        logger.info("All agents registered and ready for LangGraph execution")
        
    def _get_agent_dependencies(self, agent_name: str) -> list:
        """Define agent dependencies for workflow coordination."""
        dependencies = {
            "listing_watcher": [],  # No dependencies
            "suburb_signal": [],    # Can run independently
            "off_market_radar": [], # Can run independently
            "buyer_matchmaker": ["listing_watcher"],  # Needs property data
            "seller_strategy": ["suburb_signal"],     # Needs market analysis
            "agent_whisperer": ["buyer_matchmaker"]   # Needs matching results
        }
        
        return dependencies.get(agent_name, [])
    
    async def demo_sequential_workflow(self):
        """
        Demo: Sequential workflow (replaces CrewAI Process.sequential)
        
        Old CrewAI way:
        crew = Crew(agents=[...], process=Process.sequential)
        
        New LangGraph way:
        Explicit sequential workflow with state management
        """
        
        logger.info("=== DEMO: Sequential Workflow ===")
        
        # Create sequential workflow
        workflow = create_sequential_workflow(
            self.orchestrator,
            "demo_sequential",
            ["listing_watcher", "suburb_signal", "buyer_matchmaker", "agent_whisperer"]
        )
        
        # Compile workflow
        app = self.orchestrator.compile_workflow("demo_sequential")
        
        # Execute workflow
        start_time = time.time()
        
        result = await self.orchestrator.execute_workflow(
            "demo_sequential",
            input_data={
                "suburbs": ["Surry Hills", "Paddington"],
                "property_types": ["apartment", "house"],
                "max_price": 2000000
            },
            user_id="demo_user",
            execution_mode=WorkflowMode.SEQUENTIAL
        )
        
        execution_time = time.time() - start_time
        
        logger.info(
            "Sequential workflow completed",
            success=result.success,
            execution_time=execution_time,
            completed_agents=result.completed_agents,
            failed_agents=result.failed_agents
        )
        
        return result
    
    async def demo_parallel_workflow(self):
        """
        Demo: Parallel workflow for concurrent agent execution
        
        Advantage: Multiple agents can run simultaneously,
        reducing total execution time
        """
        
        logger.info("=== DEMO: Parallel Workflow ===")
        
        # Create parallel workflow
        workflow = create_parallel_workflow(
            self.orchestrator,
            "demo_parallel",
            ["listing_watcher", "suburb_signal", "off_market_radar"],
            "agent_whisperer"  # Synthesis agent
        )
        
        # Compile and execute
        app = self.orchestrator.compile_workflow("demo_parallel")
        
        start_time = time.time()
        
        result = await self.orchestrator.execute_workflow(
            "demo_parallel",
            input_data={
                "suburbs": ["Bondi", "Coogee", "Randwick"],
                "analysis_depth": "comprehensive"
            },
            execution_mode=WorkflowMode.PARALLEL
        )
        
        execution_time = time.time() - start_time
        
        logger.info(
            "Parallel workflow completed",
            success=result.success,
            execution_time=execution_time,
            completed_agents=result.completed_agents
        )
        
        return result
    
    async def demo_conditional_workflow(self):
        """
        Demo: Conditional workflow (replaces CrewAI hierarchical mode)
        
        Old CrewAI way:
        crew = Crew(process=Process.hierarchical, manager_agent=manager)
        
        New LangGraph way:
        Explicit conditional routing based on state
        """
        
        logger.info("=== DEMO: Conditional Workflow ===")
        
        # Define routing logic
        def route_based_on_market_conditions(state):
            """Route based on market analysis results."""
            market_data = state.get("market_analysis", {})
            property_count = len(state.get("property_data", {}).get("properties", []))
            
            if property_count > 5:
                return "buyer_matchmaker"
            elif market_data.get("trend") == "bullish":
                return "seller_strategy"
            else:
                return "END"
        
        # Create conditional workflow
        workflow = self.orchestrator.create_workflow("demo_conditional", WorkflowMode.CONDITIONAL)
        
        # Add nodes
        for agent_name in ["suburb_signal", "buyer_matchmaker", "seller_strategy"]:
            workflow.add_node(agent_name, self.orchestrator.nodes[agent_name])
        
        # Set up conditional routing
        workflow.add_edge("START", "suburb_signal")
        workflow.add_conditional_edges(
            "suburb_signal",
            route_based_on_market_conditions,
            {
                "buyer_matchmaker": "buyer_matchmaker",
                "seller_strategy": "seller_strategy",
                "END": "END"
            }
        )
        workflow.add_edge("buyer_matchmaker", "END")
        workflow.add_edge("seller_strategy", "END")
        
        # Compile and execute
        app = self.orchestrator.compile_workflow("demo_conditional")
        
        result = await self.orchestrator.execute_workflow(
            "demo_conditional",
            input_data={
                "suburbs": ["Mosman", "Neutral Bay"],
                "market_focus": "luxury"
            },
            execution_mode=WorkflowMode.CONDITIONAL
        )
        
        logger.info(
            "Conditional workflow completed",
            success=result.success,
            routing_decisions=result.final_state.get("conditional_routing", {})
        )
        
        return result
    
    async def demo_stateful_workflow(self):
        """
        Demo: Stateful workflow with session persistence
        
        New capability: Workflows can maintain state across
        multiple API calls using PostgreSQL checkpoints
        """
        
        logger.info("=== DEMO: Stateful Workflow ===")
        
        session_id = f"demo_session_{int(time.time())}"
        
        # Create workflow for property analysis
        workflow = create_property_analysis_workflow(self.orchestrator)
        app = self.orchestrator.compile_workflow("property_analysis")
        
        # First execution - start the workflow
        logger.info("Starting stateful workflow (step 1)")
        
        result1 = await self.orchestrator.execute_workflow(
            "property_analysis",
            input_data={
                "suburbs": ["Newtown", "Enmore"],
                "step": 1
            },
            session_id=session_id,
            execution_mode=WorkflowMode.SEQUENTIAL
        )
        
        # Get current state
        current_state = await self.orchestrator.get_workflow_state(
            "property_analysis", 
            session_id
        )
        
        logger.info(
            "Stateful workflow step 1 completed",
            session_id=session_id,
            agents_completed=len(result1.completed_agents) if current_state else 0
        )
        
        # Second execution - continue from where we left off
        logger.info("Continuing stateful workflow (step 2)")
        
        result2 = await self.orchestrator.execute_workflow(
            "property_analysis",
            input_data={
                "additional_filters": {"min_bedrooms": 2},
                "step": 2
            },
            session_id=session_id  # Same session ID
        )
        
        logger.info(
            "Stateful workflow completed",
            total_success=result2.success,
            session_id=session_id
        )
        
        return result2
    
    async def performance_comparison(self):
        """
        Compare performance between sequential and parallel execution
        """
        
        logger.info("=== PERFORMANCE COMPARISON ===")
        
        # Test data
        test_input = {
            "suburbs": ["Sydney", "Melbourne", "Brisbane"],
            "property_types": ["house", "apartment"],
            "max_price": 1500000
        }
        
        # Sequential execution
        logger.info("Testing sequential execution...")
        start_time = time.time()
        
        sequential_result = await self.orchestrator.execute_workflow(
            "demo_sequential",
            input_data=test_input
        )
        
        sequential_time = time.time() - start_time
        
        # Parallel execution
        logger.info("Testing parallel execution...")
        start_time = time.time()
        
        parallel_result = await self.orchestrator.execute_workflow(
            "demo_parallel",
            input_data=test_input
        )
        
        parallel_time = time.time() - start_time
        
        # Results
        speedup = sequential_time / parallel_time if parallel_time > 0 else 0
        
        logger.info(
            "Performance comparison results",
            sequential_time=sequential_time,
            parallel_time=parallel_time,
            speedup_factor=speedup,
            both_successful=sequential_result.success and parallel_result.success
        )
        
        return {
            "sequential_time": sequential_time,
            "parallel_time": parallel_time,
            "speedup_factor": speedup
        }
    
    async def demo_error_handling(self):
        """
        Demo: Enhanced error handling and recovery in LangGraph
        """
        
        logger.info("=== DEMO: Error Handling ===")
        
        # Create workflow that might fail
        workflow = create_sequential_workflow(
            self.orchestrator,
            "demo_error_handling",
            ["listing_watcher", "suburb_signal", "buyer_matchmaker"]
        )
        
        app = self.orchestrator.compile_workflow("demo_error_handling")
        
        # Execute with invalid input to trigger errors
        result = await self.orchestrator.execute_workflow(
            "demo_error_handling",
            input_data={
                "suburbs": [],  # Empty suburbs should cause issues
                "invalid_param": "test"
            }
        )
        
        logger.info(
            "Error handling demo completed",
            success=result.success,
            error=result.error,
            failed_agents=result.failed_agents,
            completed_agents=result.completed_agents
        )
        
        return result
    
    async def run_all_demos(self):
        """Run all migration demos."""
        
        logger.info("Starting CrewAI → LangGraph migration demos...")
        
        try:
            await self.initialize()
            
            # Run all demos
            demos = [
                ("Sequential Workflow", self.demo_sequential_workflow),
                ("Parallel Workflow", self.demo_parallel_workflow),
                ("Conditional Workflow", self.demo_conditional_workflow),
                ("Stateful Workflow", self.demo_stateful_workflow),
                ("Performance Comparison", self.performance_comparison),
                ("Error Handling", self.demo_error_handling)
            ]
            
            results = {}
            
            for demo_name, demo_func in demos:
                try:
                    logger.info(f"Running {demo_name}...")
                    result = await demo_func()
                    results[demo_name] = {"success": True, "result": result}
                    logger.info(f"{demo_name} completed successfully")
                    
                except Exception as e:
                    logger.error(f"{demo_name} failed: {e}")
                    results[demo_name] = {"success": False, "error": str(e)}
            
            # Summary
            successful_demos = sum(1 for r in results.values() if r["success"])
            total_demos = len(demos)
            
            logger.info(
                "Migration demos completed",
                successful=successful_demos,
                total=total_demos,
                success_rate=f"{(successful_demos/total_demos)*100:.1f}%"
            )
            
            return results
            
        finally:
            if self.orchestrator:
                await self.orchestrator.shutdown()


async def main():
    """Main demo function."""
    
    # Configure logging
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="ISO"),
            structlog.dev.ConsoleRenderer()
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    demo = MigrationDemo()
    results = await demo.run_all_demos()
    
    return results


if __name__ == "__main__":
    # Run the demo
    results = asyncio.run(main())
    
    print("\n" + "="*50)
    print("MIGRATION DEMO RESULTS")
    print("="*50)
    
    for demo_name, result in results.items():
        status = "✅ SUCCESS" if result["success"] else "❌ FAILED"
        print(f"{demo_name}: {status}")
        
        if not result["success"]:
            print(f"  Error: {result['error']}")
    
    print("\nMigration demo complete!")