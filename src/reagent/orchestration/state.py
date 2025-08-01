"""
ReAgent Sydney - LangGraph State Management

Defines the state schema and management for multi-agent workflows.
"""

from typing import TypedDict, Annotated, List, Dict, Any, Optional
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, field
import uuid

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentStatus(str, Enum):
    """Agent execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class WorkflowMode(str, Enum):
    """Workflow execution mode."""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    FEEDBACK_LOOP = "feedback_loop"


@dataclass
class AgentExecutionResult:
    """Result from individual agent execution."""
    
    agent_name: str
    status: AgentStatus
    execution_time: float
    success: bool
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for state storage."""
        return {
            "agent_name": self.agent_name,
            "status": self.status.value,
            "execution_time": self.execution_time,
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "metadata": self.metadata
        }


class ReAgentState(TypedDict):
    """
    Global state for ReAgent multi-agent workflows.
    
    This state is passed between all nodes in the LangGraph workflow
    and maintains all context needed for agent coordination.
    """
    
    # Workflow Identification
    workflow_id: str
    workflow_name: str
    execution_mode: WorkflowMode
    started_at: datetime
    
    # Agent Communication
    messages: Annotated[List[BaseMessage], add_messages]
    agent_outputs: Dict[str, Dict[str, Any]]  # Results from each agent
    agent_status: Dict[str, AgentStatus]       # Current status of each agent
    agent_execution_order: List[str]           # Order of agent execution
    
    # Real Estate Data Pipeline State
    property_data: Optional[Dict[str, Any]]         # From Listing Watcher
    buyer_profiles: Optional[List[Dict[str, Any]]]  # From Buyer Matchmaker
    market_analysis: Optional[Dict[str, Any]]       # From Suburb Signal
    seller_strategies: Optional[Dict[str, Any]]     # From Seller Strategy
    off_market_opportunities: Optional[List[Dict[str, Any]]]  # From Off-Market Radar
    
    # Vector Database State
    vector_search_results: Optional[Dict[str, Any]]
    embeddings_cache: Dict[str, Any]
    
    # Control Flow State
    next_agent: Optional[str]
    workflow_complete: bool
    should_continue: bool
    conditional_routing: Dict[str, Any]
    
    # Error Handling and Recovery
    error_context: Optional[Dict[str, Any]]
    retry_count: int
    max_retries: int
    
    # Performance Tracking
    total_execution_time: float
    agent_performance: Dict[str, float]
    cache_hit_rate: float
    
    # Input/Output
    original_input: Dict[str, Any]
    final_output: Optional[Dict[str, Any]]
    
    # Metadata
    user_id: Optional[str]
    session_id: Optional[str]
    request_context: Dict[str, Any]


def create_initial_state(
    workflow_name: str,
    execution_mode: WorkflowMode = WorkflowMode.SEQUENTIAL,
    input_data: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None
) -> ReAgentState:
    """
    Create initial state for a new workflow execution.
    
    Args:
        workflow_name: Name of the workflow to execute
        execution_mode: How the workflow should execute agents
        input_data: Initial input data for the workflow
        user_id: User identifier for tracking
        session_id: Session identifier for multi-request workflows
        
    Returns:
        Initial ReAgentState ready for workflow execution
    """
    
    workflow_id = str(uuid.uuid4())
    
    return ReAgentState(
        # Workflow Identification
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        execution_mode=execution_mode,
        started_at=datetime.utcnow(),
        
        # Agent Communication
        messages=[],
        agent_outputs={},
        agent_status={},
        agent_execution_order=[],
        
        # Real Estate Data Pipeline State
        property_data=None,
        buyer_profiles=None,
        market_analysis=None,
        seller_strategies=None,
        off_market_opportunities=None,
        
        # Vector Database State
        vector_search_results=None,
        embeddings_cache={},
        
        # Control Flow State
        next_agent=None,
        workflow_complete=False,
        should_continue=True,
        conditional_routing={},
        
        # Error Handling and Recovery
        error_context=None,
        retry_count=0,
        max_retries=3,
        
        # Performance Tracking
        total_execution_time=0.0,
        agent_performance={},
        cache_hit_rate=0.0,
        
        # Input/Output
        original_input=input_data or {},
        final_output=None,
        
        # Metadata
        user_id=user_id,
        session_id=session_id or str(uuid.uuid4()),
        request_context={}
    )


def update_agent_status(
    state: ReAgentState, 
    agent_name: str, 
    status: AgentStatus,
    result: Optional[AgentExecutionResult] = None
) -> ReAgentState:
    """
    Update agent status and execution results in state.
    
    Args:
        state: Current state
        agent_name: Name of agent to update
        status: New status for the agent
        result: Optional execution result
        
    Returns:
        Updated state
    """
    # Update status
    state["agent_status"][agent_name] = status
    
    # Add to execution order if not already present
    if agent_name not in state["agent_execution_order"]:
        state["agent_execution_order"].append(agent_name)
    
    # Store execution result if provided
    if result:
        state["agent_outputs"][agent_name] = result.to_dict()
        
        # Update performance tracking
        state["agent_performance"][agent_name] = result.execution_time
        
        # Update total execution time
        state["total_execution_time"] += result.execution_time
    
    return state


def is_workflow_complete(state: ReAgentState) -> bool:
    """
    Check if workflow execution is complete.
    
    Args:
        state: Current state
        
    Returns:
        True if workflow is complete
    """
    return (
        state["workflow_complete"] or 
        not state["should_continue"] or
        state["error_context"] is not None
    )


def get_failed_agents(state: ReAgentState) -> List[str]:
    """
    Get list of agents that failed execution.
    
    Args:
        state: Current state
        
    Returns:
        List of agent names that failed
    """
    return [
        agent_name for agent_name, status in state["agent_status"].items()
        if status == AgentStatus.FAILED
    ]


def get_completed_agents(state: ReAgentState) -> List[str]:
    """
    Get list of agents that completed successfully.
    
    Args:
        state: Current state
        
    Returns:
        List of agent names that completed
    """
    return [
        agent_name for agent_name, status in state["agent_status"].items()
        if status == AgentStatus.COMPLETED
    ]


def can_agent_execute(state: ReAgentState, agent_name: str, dependencies: List[str] = None) -> bool:
    """
    Check if an agent can execute based on dependencies and current state.
    
    Args:
        state: Current state
        agent_name: Name of agent to check
        dependencies: List of agent names this agent depends on
        
    Returns:
        True if agent can execute
    """
    # Check if agent is already running or completed
    current_status = state["agent_status"].get(agent_name, AgentStatus.PENDING)
    if current_status in [AgentStatus.RUNNING, AgentStatus.COMPLETED, AgentStatus.FAILED]:
        return False
    
    # Check dependencies if provided
    if dependencies:
        completed_agents = get_completed_agents(state)
        for dep in dependencies:
            if dep not in completed_agents:
                return False
    
    return True