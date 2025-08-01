"""
ReAgent Sydney - LangGraph Workflow Patterns

Common workflow patterns for ReAgent multi-agent coordination,
replacing CrewAI execution modes with LangGraph state management.
"""

from typing import List, Dict, Any, Callable, Optional
from langgraph.graph import StateGraph, START, END

from reagent.orchestration.state import ReAgentState, WorkflowMode
from reagent.orchestration.orchestrator import LangGraphOrchestrator


def create_sequential_workflow(
    orchestrator: LangGraphOrchestrator,
    workflow_name: str,
    agent_sequence: List[str]
) -> StateGraph:
    """
    Create a sequential workflow where agents execute in order.
    
    This replaces CrewAI's Process.sequential mode.
    
    Args:
        orchestrator: LangGraph orchestrator instance
        workflow_name: Name for the workflow
        agent_sequence: List of agent node names in execution order
        
    Returns:
        StateGraph configured for sequential execution
    """
    workflow = orchestrator.create_workflow(workflow_name, WorkflowMode.SEQUENTIAL)
    
    # Add all agent nodes
    for agent_name in agent_sequence:
        if agent_name not in orchestrator.nodes:
            raise ValueError(f"Agent {agent_name} not registered in orchestrator")
        
        node_func = orchestrator.nodes[agent_name]
        workflow.add_node(agent_name, node_func)
    
    # Create sequential edges
    workflow.add_edge(START, agent_sequence[0])
    
    for i in range(len(agent_sequence) - 1):
        current_agent = agent_sequence[i]
        next_agent = agent_sequence[i + 1]
        workflow.add_edge(current_agent, next_agent)
    
    workflow.add_edge(agent_sequence[-1], END)
    
    return workflow


def create_parallel_workflow(
    orchestrator: LangGraphOrchestrator,
    workflow_name: str,
    parallel_agents: List[str],
    synthesis_agent: Optional[str] = None
) -> StateGraph:
    """
    Create a parallel workflow where agents execute concurrently.
    
    Args:
        orchestrator: LangGraph orchestrator instance
        workflow_name: Name for the workflow
        parallel_agents: List of agent node names to execute in parallel
        synthesis_agent: Optional agent to synthesize parallel results
        
    Returns:
        StateGraph configured for parallel execution
    """
    workflow = orchestrator.create_workflow(workflow_name, WorkflowMode.PARALLEL)
    
    # Add all parallel agent nodes
    for agent_name in parallel_agents:
        if agent_name not in orchestrator.nodes:
            raise ValueError(f"Agent {agent_name} not registered in orchestrator")
        
        node_func = orchestrator.nodes[agent_name]
        workflow.add_node(agent_name, node_func)
    
    # Add synthesis node if provided
    if synthesis_agent:
        if synthesis_agent not in orchestrator.nodes:
            raise ValueError(f"Synthesis agent {synthesis_agent} not registered")
        
        synthesis_func = orchestrator.nodes[synthesis_agent]
        workflow.add_node(synthesis_agent, synthesis_func)
    
    # Create parallel edges - all agents start simultaneously
    for agent_name in parallel_agents:
        workflow.add_edge(START, agent_name)
    
    # Connect to synthesis or end
    if synthesis_agent:
        # All parallel agents feed into synthesis
        for agent_name in parallel_agents:
            workflow.add_edge(agent_name, synthesis_agent)
        workflow.add_edge(synthesis_agent, END)
    else:
        # All parallel agents go directly to end
        for agent_name in parallel_agents:
            workflow.add_edge(agent_name, END)
    
    return workflow


def create_conditional_workflow(
    orchestrator: LangGraphOrchestrator,
    workflow_name: str,
    decision_agent: str,
    routing_logic: Callable[[ReAgentState], str],
    conditional_agents: Dict[str, str]
) -> StateGraph:
    """
    Create a conditional workflow with decision-based routing.
    
    This replaces CrewAI's hierarchical mode with explicit routing logic.
    
    Args:
        orchestrator: LangGraph orchestrator instance
        workflow_name: Name for the workflow
        decision_agent: Agent that makes routing decisions
        routing_logic: Function that determines next agent based on state
        conditional_agents: Mapping of route names to agent names
        
    Returns:
        StateGraph configured for conditional execution
    """
    workflow = orchestrator.create_workflow(workflow_name, WorkflowMode.CONDITIONAL)
    
    # Add decision agent
    if decision_agent not in orchestrator.nodes:
        raise ValueError(f"Decision agent {decision_agent} not registered")
    
    decision_func = orchestrator.nodes[decision_agent]
    workflow.add_node(decision_agent, decision_func)
    
    # Add conditional agents
    for route_name, agent_name in conditional_agents.items():
        if agent_name not in orchestrator.nodes:
            raise ValueError(f"Conditional agent {agent_name} not registered")
        
        agent_func = orchestrator.nodes[agent_name]
        workflow.add_node(agent_name, agent_func)
    
    # Start with decision agent
    workflow.add_edge(START, decision_agent)
    
    # Add conditional routing
    workflow.add_conditional_edges(
        decision_agent,
        routing_logic,
        {**conditional_agents, "END": END}
    )
    
    # All conditional agents go to end
    for agent_name in conditional_agents.values():
        workflow.add_edge(agent_name, END)
    
    return workflow


def create_feedback_loop_workflow(
    orchestrator: LangGraphOrchestrator,
    workflow_name: str,
    main_agent: str,
    feedback_agent: str,
    max_iterations: int = 3,
    continue_condition: Optional[Callable[[ReAgentState], bool]] = None
) -> StateGraph:
    """
    Create a feedback loop workflow for iterative improvement.
    
    Args:
        orchestrator: LangGraph orchestrator instance
        workflow_name: Name for the workflow
        main_agent: Primary agent in the loop
        feedback_agent: Agent providing feedback/improvement
        max_iterations: Maximum number of loop iterations
        continue_condition: Optional condition to continue looping
        
    Returns:
        StateGraph configured for feedback loop execution
    """
    workflow = orchestrator.create_workflow(workflow_name, WorkflowMode.FEEDBACK_LOOP)
    
    # Add agents
    for agent_name in [main_agent, feedback_agent]:
        if agent_name not in orchestrator.nodes:
            raise ValueError(f"Agent {agent_name} not registered")
        
        agent_func = orchestrator.nodes[agent_name]
        workflow.add_node(agent_name, agent_func)
    
    # Add iteration counter node
    def increment_iteration(state: ReAgentState) -> ReAgentState:
        """Increment iteration counter."""
        current_iteration = state.get("iteration_count", 0)
        state["iteration_count"] = current_iteration + 1
        return state
    
    workflow.add_node("increment_iteration", increment_iteration)
    
    # Define continue logic
    def should_continue_loop(state: ReAgentState) -> str:
        """Determine if loop should continue."""
        iteration_count = state.get("iteration_count", 0)
        
        # Check max iterations
        if iteration_count >= max_iterations:
            return "END"
        
        # Check custom condition if provided
        if continue_condition and not continue_condition(state):
            return "END"
        
        # Check if feedback indicates improvement needed
        feedback_result = state["agent_outputs"].get(feedback_agent, {})
        if feedback_result.get("data", {}).get("needs_improvement", False):
            return main_agent
        
        return "END"
    
    # Create loop structure
    workflow.add_edge(START, main_agent)
    workflow.add_edge(main_agent, feedback_agent)
    workflow.add_edge(feedback_agent, "increment_iteration")
    
    workflow.add_conditional_edges(
        "increment_iteration",
        should_continue_loop,
        {main_agent: main_agent, "END": END}
    )
    
    return workflow


# Pre-built ReAgent workflow patterns

def create_property_analysis_workflow(orchestrator: LangGraphOrchestrator) -> StateGraph:
    """
    Create the standard property analysis workflow:
    Listing Watcher → Suburb Signal → Buyer Matchmaker → Agent Whisperer
    """
    return create_sequential_workflow(
        orchestrator,
        "property_analysis",
        ["listing_watcher", "suburb_signal", "buyer_matchmaker", "agent_whisperer"]
    )


def create_market_intelligence_workflow(orchestrator: LangGraphOrchestrator) -> StateGraph:
    """
    Create parallel market intelligence gathering workflow.
    """
    return create_parallel_workflow(
        orchestrator,
        "market_intelligence",
        ["listing_watcher", "suburb_signal", "off_market_radar"],
        "agent_whisperer"  # Synthesis agent
    )


def create_seller_strategy_workflow(orchestrator: LangGraphOrchestrator) -> StateGraph:
    """
    Create conditional seller strategy workflow based on market conditions.
    """
    def route_seller_strategy(state: ReAgentState) -> str:
        """Route based on market analysis."""
        market_data = state.get("market_analysis", {})
        
        # Check market conditions
        market_trend = market_data.get("trend", "neutral")
        property_count = len(state.get("property_data", {}).get("properties", []))
        
        if market_trend == "hot" and property_count > 10:
            return "seller_strategy"
        elif property_count > 0:
            return "off_market_radar"
        else:
            return "END"
    
    return create_conditional_workflow(
        orchestrator,
        "seller_strategy",
        "suburb_signal",  # Decision agent
        route_seller_strategy,
        {
            "seller_strategy": "seller_strategy",
            "off_market_radar": "off_market_radar"
        }
    )


def create_buyer_matching_with_feedback_workflow(orchestrator: LangGraphOrchestrator) -> StateGraph:
    """
    Create buyer matching workflow with feedback loop for improvement.
    """
    def needs_matching_improvement(state: ReAgentState) -> bool:
        """Check if matching results need improvement."""
        matching_result = state["agent_outputs"].get("buyer_matchmaker", {})
        match_confidence = matching_result.get("data", {}).get("avg_confidence", 0)
        return match_confidence < 0.8  # Improve if confidence < 80%
    
    return create_feedback_loop_workflow(
        orchestrator,
        "buyer_matching_feedback",
        "buyer_matchmaker",
        "agent_whisperer",  # Provides feedback on matches
        max_iterations=3,
        continue_condition=needs_matching_improvement
    )


def create_comprehensive_realestate_workflow(orchestrator: LangGraphOrchestrator) -> StateGraph:
    """
    Create a comprehensive workflow combining multiple patterns.
    
    Flow:
    1. Parallel data gathering (Listing Watcher + Off-Market Radar)
    2. Sequential analysis (Suburb Signal → Seller Strategy)
    3. Conditional buyer matching (if buyers available)
    4. Final report generation (Agent Whisperer)
    """
    workflow = orchestrator.create_workflow("comprehensive_realestate", WorkflowMode.SEQUENTIAL)
    
    # Add all nodes
    required_agents = [
        "listing_watcher", "off_market_radar", "suburb_signal", 
        "seller_strategy", "buyer_matchmaker", "agent_whisperer"
    ]
    
    for agent_name in required_agents:
        if agent_name not in orchestrator.nodes:
            raise ValueError(f"Agent {agent_name} not registered")
        workflow.add_node(agent_name, orchestrator.nodes[agent_name])
    
    # Add synthesis node for parallel results
    def synthesize_data_gathering(state: ReAgentState) -> ReAgentState:
        """Combine results from parallel data gathering."""
        listing_data = state["agent_outputs"].get("listing_watcher", {}).get("data", {})
        off_market_data = state["agent_outputs"].get("off_market_radar", {}).get("data", {})
        
        # Combine property data
        all_properties = []
        all_properties.extend(listing_data.get("properties", []))
        all_properties.extend(off_market_data.get("opportunities", []))
        
        state["property_data"] = {"properties": all_properties}
        return state
    
    workflow.add_node("synthesize_data", synthesize_data_gathering)
    
    # Conditional routing for buyer matching
    def should_run_buyer_matching(state: ReAgentState) -> str:
        """Decide if buyer matching should run."""
        property_count = len(state.get("property_data", {}).get("properties", []))
        has_buyers = len(state.get("buyer_profiles", [])) > 0
        
        if property_count > 0 and has_buyers:
            return "buyer_matchmaker"
        else:
            return "agent_whisperer"
    
    # Build workflow structure
    # Phase 1: Parallel data gathering
    workflow.add_edge(START, "listing_watcher")
    workflow.add_edge(START, "off_market_radar")
    
    # Phase 2: Synthesize parallel results
    workflow.add_edge("listing_watcher", "synthesize_data")
    workflow.add_edge("off_market_radar", "synthesize_data")
    
    # Phase 3: Sequential analysis
    workflow.add_edge("synthesize_data", "suburb_signal")
    workflow.add_edge("suburb_signal", "seller_strategy")
    
    # Phase 4: Conditional buyer matching
    workflow.add_conditional_edges(
        "seller_strategy",
        should_run_buyer_matching,
        {
            "buyer_matchmaker": "buyer_matchmaker",
            "agent_whisperer": "agent_whisperer"
        }
    )
    
    # Phase 5: Final report
    workflow.add_edge("buyer_matchmaker", "agent_whisperer")
    workflow.add_edge("agent_whisperer", END)
    
    return workflow