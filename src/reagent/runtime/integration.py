"""
ReAgent Sydney - Runtime Integration Patterns

Integration patterns for incorporating runtime policies into LangGraph workflows.
Provides examples and utilities for production-grade orchestration hardening.
"""

import asyncio
import functools
import time
from typing import Any, Callable, Dict, List, Optional, Union
from datetime import datetime
import structlog

try:
    from langgraph_checkpoint_postgres import PostgresCheckpointer
except ImportError:
    from langgraph.checkpoint.postgres import PostgresCheckpointer
from langgraph.pregel import Pregel
from langgraph import StateGraph

from reagent.orchestration.state import ReAgentState, AgentStatus, update_agent_status
from reagent.orchestration.base_node import BaseReAgentNode
from reagent.runtime.policies import (
    BudgetTracker,
    ExponentialBackoff,
    ErrorClassifier,
    ErrorType,
    HaltReason,
    RetryConfig,
    create_budget_enforced_node,
    with_timeout,
    with_idempotency
)

logger = structlog.get_logger(__name__)


# =============================================================================
# HARDENED ORCHESTRATOR MIXIN
# =============================================================================

class OrchestrationHardening:
    """
    Mixin class to add production-grade hardening to LangGraph orchestrators.
    
    Integrates budget tracking, retry logic, error classification, and
    timeout management into existing orchestration workflows.
    """
    
    def __init__(self, *args, **kwargs):
        """Initialize hardening components."""
        super().__init__(*args, **kwargs)
        
        # Budget tracking
        self.budget_tracker = BudgetTracker()
        
        # Retry configuration
        self.retry_config = RetryConfig(
            max_retries=3,
            base_delay=1.0,
            max_delay=60.0,
            jitter_factor=0.1
        )
        self.backoff_strategy = ExponentialBackoff(self.retry_config)
        
        # Error tracking
        self.error_stats: Dict[str, Dict[str, int]] = {}
        
        self.logger = logger.bind(component="orchestration_hardening")
    
    def create_hardened_workflow(
        self,
        workflow_name: str,
        agent_sequence: List[str],
        mode: str = "sequential",
        budget_limits: Optional[Dict[str, int]] = None,
        node_timeouts: Optional[Dict[str, float]] = None
    ) -> StateGraph:
        """
        Create a workflow with integrated hardening policies.
        
        Args:
            workflow_name: Unique workflow identifier
            agent_sequence: List of agent node names
            mode: Workflow execution mode
            budget_limits: Custom budget limits
            node_timeouts: Per-node timeout overrides
            
        Returns:
            Hardened StateGraph workflow
        """
        # Apply custom budget limits if provided
        if budget_limits:
            self.budget_tracker = BudgetTracker(
                max_steps=budget_limits.get("max_steps", self.budget_tracker.max_steps),
                max_tool_calls=budget_limits.get("max_tool_calls", self.budget_tracker.max_tool_calls),
                wall_clock_budget_s=budget_limits.get("wall_clock_budget_s", self.budget_tracker.wall_clock_budget_s),
                per_node_timeout_s=budget_limits.get("per_node_timeout_s", self.budget_tracker.per_node_timeout_s)
            )
        
        # Create base workflow
        workflow = StateGraph(ReAgentState)
        
        # Add hardened nodes
        for agent_name in agent_sequence:
            if agent_name in self.agent_nodes:
                original_node = self.agent_nodes[agent_name]
                
                # Apply custom timeout if specified
                node_timeout = node_timeouts.get(agent_name) if node_timeouts else None
                
                hardened_node = self._create_hardened_node(
                    original_node,
                    agent_name,
                    timeout_override=node_timeout
                )
                
                workflow.add_node(agent_name, hardened_node)
        
        # Configure workflow topology based on mode
        self._configure_workflow_topology(workflow, agent_sequence, mode)
        
        # Add budget enforcement node at the end
        workflow.add_node("budget_finalizer", self._create_budget_finalizer())
        
        # Set entry and finish points
        workflow.set_entry_point(agent_sequence[0])
        workflow.add_edge(agent_sequence[-1], "budget_finalizer")
        workflow.add_edge("budget_finalizer", "__end__")
        
        self.logger.info(
            "Hardened workflow created",
            workflow_name=workflow_name,
            agent_count=len(agent_sequence),
            budget_limits=budget_limits
        )
        
        return workflow
    
    def _create_hardened_node(
        self,
        original_node: BaseReAgentNode,
        node_name: str,
        timeout_override: Optional[float] = None
    ) -> Callable:
        """
        Create a hardened version of a node with all policies applied.
        
        Args:
            original_node: Original node instance
            node_name: Name of the node
            timeout_override: Override timeout for this specific node
            
        Returns:
            Hardened node function
        """
        @with_idempotency(lambda state: f"{node_name}:{state.get('workflow_id', 'unknown')}")
        async def hardened_node(state: ReAgentState) -> ReAgentState:
            """Hardened node with full policy integration."""
            
            # Pre-execution budget check
            halt_reason = self.budget_tracker.check_budget()
            if halt_reason:
                self.logger.error(
                    "Node execution blocked by budget constraints",
                    node_name=node_name,
                    halt_reason=halt_reason.value,
                    budget_state=self.budget_tracker.state.to_dict()
                )
                
                state["workflow_complete"] = True
                state["should_continue"] = False
                state["error_context"] = {
                    "halted": True,
                    "halt_reason": halt_reason.value,
                    "node_name": node_name,
                    "budget_state": self.budget_tracker.state.to_dict()
                }
                
                return update_agent_status(state, node_name, AgentStatus.FAILED)
            
            # Update agent status to running
            state = update_agent_status(state, node_name, AgentStatus.RUNNING)
            
            # Execute with retry logic
            execution_start = time.time()
            
            try:
                # Apply timeout (use override or default)
                timeout_seconds = timeout_override or self.budget_tracker.per_node_timeout_s
                
                result_state = await asyncio.wait_for(
                    self._execute_node_with_retry(original_node, state, node_name),
                    timeout=timeout_seconds
                )
                
                execution_time = time.time() - execution_start
                
                # Update budget tracking
                self.budget_tracker.increment_steps(1)
                
                # Track tool calls if available in state
                if "tool_calls_in_step" in result_state:
                    self.budget_tracker.increment_tool_calls(result_state["tool_calls_in_step"])
                
                # Update agent status to completed
                result_state = update_agent_status(result_state, node_name, AgentStatus.COMPLETED)
                
                self.logger.info(
                    "Node executed successfully",
                    node_name=node_name,
                    execution_time=execution_time,
                    remaining_budget=self.budget_tracker.get_remaining_budget()
                )
                
                return result_state
                
            except asyncio.TimeoutError:
                execution_time = time.time() - execution_start
                
                self.budget_tracker.record_node_timeout(node_name)
                self._track_error(node_name, "timeout")
                
                self.logger.error(
                    "Node execution timed out",
                    node_name=node_name,
                    timeout_seconds=timeout_seconds,
                    execution_time=execution_time
                )
                
                state["workflow_complete"] = True
                state["should_continue"] = False
                state["error_context"] = {
                    "timeout": True,
                    "node_name": node_name,
                    "timeout_seconds": timeout_seconds,
                    "execution_time": execution_time
                }
                
                return update_agent_status(state, node_name, AgentStatus.FAILED)
                
            except Exception as e:
                execution_time = time.time() - execution_start
                error_type = ErrorClassifier.classify_error(e)
                
                self._track_error(node_name, error_type.value)
                
                self.logger.error(
                    "Node execution failed",
                    node_name=node_name,
                    error=str(e),
                    error_type=error_type.value,
                    execution_time=execution_time
                )
                
                # Handle based on error type
                if error_type in [ErrorType.FATAL, ErrorType.VALIDATION, ErrorType.AUTHORIZATION]:
                    # Fatal error - halt workflow
                    state["workflow_complete"] = True
                    state["should_continue"] = False
                    state["error_context"] = {
                        "fatal_error": True,
                        "node_name": node_name,
                        "error": str(e),
                        "error_type": error_type.value,
                        "execution_time": execution_time
                    }
                    
                    return update_agent_status(state, node_name, AgentStatus.FAILED)
                else:
                    # This should not happen as retry logic should handle transient errors
                    # If we reach here, all retries were exhausted
                    state["error_context"] = {
                        "retries_exhausted": True,
                        "node_name": node_name,
                        "error": str(e),
                        "error_type": error_type.value,
                        "execution_time": execution_time
                    }
                    
                    return update_agent_status(state, node_name, AgentStatus.FAILED)
        
        return hardened_node
    
    async def _execute_node_with_retry(
        self,
        node: BaseReAgentNode,
        state: ReAgentState,
        node_name: str
    ) -> ReAgentState:
        """
        Execute a node with retry logic for transient failures.
        
        Args:
            node: Node to execute
            state: Current workflow state
            node_name: Name of the node for logging
            
        Returns:
            Updated state after node execution
        """
        last_exception = None
        
        for attempt in range(self.retry_config.max_retries + 1):
            try:
                self.logger.debug(
                    "Executing node",
                    node_name=node_name,
                    attempt=attempt,
                    max_retries=self.retry_config.max_retries
                )
                
                # Execute the original node
                result_state = await node.execute(state)
                
                if attempt > 0:
                    self.logger.info(
                        "Node succeeded after retries",
                        node_name=node_name,
                        attempt=attempt
                    )
                
                return result_state
                
            except Exception as e:
                last_exception = e
                error_type = ErrorClassifier.classify_error(e)
                
                # Check if error is retryable
                if not ErrorClassifier.is_retryable(e):
                    self.logger.warning(
                        "Non-retryable error encountered",
                        node_name=node_name,
                        error=str(e),
                        error_type=error_type.value
                    )
                    raise e
                
                # Check if we have retries left
                if attempt >= self.retry_config.max_retries:
                    self.logger.error(
                        "Node failed after all retries",
                        node_name=node_name,
                        attempts=attempt + 1,
                        last_error=str(e)
                    )
                    break
                
                # Calculate delay and wait
                delay = ErrorClassifier.get_retry_delay(e, attempt)
                
                self.logger.warning(
                    "Node failed, retrying after delay",
                    node_name=node_name,
                    attempt=attempt,
                    delay=delay,
                    error=str(e),
                    error_type=error_type.value
                )
                
                await asyncio.sleep(delay)
        
        # All retries exhausted
        raise last_exception
    
    def _create_budget_finalizer(self) -> Callable:
        """Create a final budget check node."""
        async def budget_finalizer(state: ReAgentState) -> ReAgentState:
            """Final budget check and cleanup."""
            
            # Final budget check
            halt_reason = self.budget_tracker.check_budget()
            
            # Update state with final budget information
            state["budget_final_state"] = self.budget_tracker.state.to_dict()
            state["budget_remaining"] = self.budget_tracker.get_remaining_budget()
            
            if halt_reason and not state.get("workflow_complete", False):
                # Workflow completed due to budget constraints
                state["workflow_complete"] = True
                state["should_continue"] = False
                state["error_context"] = state.get("error_context", {})
                state["error_context"]["budget_exceeded_at_end"] = halt_reason.value
            
            self.logger.info(
                "Workflow budget finalization",
                halt_reason=halt_reason.value if halt_reason else None,
                final_budget=self.budget_tracker.get_remaining_budget(),
                error_stats=self.error_stats
            )
            
            return state
        
        return budget_finalizer
    
    def _configure_workflow_topology(
        self,
        workflow: StateGraph,
        agent_sequence: List[str],
        mode: str
    ) -> None:
        """Configure workflow edges based on execution mode."""
        if mode == "sequential":
            for i, agent_name in enumerate(agent_sequence):
                if i < len(agent_sequence) - 1:
                    next_agent = agent_sequence[i + 1]
                    workflow.add_edge(agent_name, next_agent)
        
        elif mode == "parallel":
            # All agents execute in parallel, then converge
            start_node = agent_sequence[0]
            
            # Create convergence node
            workflow.add_node("converge", self._create_convergence_node(agent_sequence))
            
            # Connect all agents to convergence
            for agent_name in agent_sequence:
                workflow.add_edge(agent_name, "converge")
            
            # Convergence leads to budget finalizer
            workflow.add_edge("converge", "budget_finalizer")
            
        else:
            # Default to sequential
            self._configure_workflow_topology(workflow, agent_sequence, "sequential")
    
    def _create_convergence_node(self, agent_names: List[str]) -> Callable:
        """Create a convergence node for parallel workflows."""
        async def converge(state: ReAgentState) -> ReAgentState:
            """Wait for all parallel agents to complete."""
            completed_agents = [
                name for name, status in state["agent_status"].items()
                if status == AgentStatus.COMPLETED and name in agent_names
            ]
            
            failed_agents = [
                name for name, status in state["agent_status"].items()
                if status == AgentStatus.FAILED and name in agent_names
            ]
            
            self.logger.info(
                "Parallel execution convergence",
                completed_agents=completed_agents,
                failed_agents=failed_agents,
                total_agents=len(agent_names)
            )
            
            # Check if any critical agents failed
            if failed_agents:
                state["error_context"] = state.get("error_context", {})
                state["error_context"]["parallel_failures"] = failed_agents
            
            return state
        
        return converge
    
    def _track_error(self, node_name: str, error_type: str) -> None:
        """Track error statistics for monitoring."""
        if node_name not in self.error_stats:
            self.error_stats[node_name] = {}
        
        if error_type not in self.error_stats[node_name]:
            self.error_stats[node_name][error_type] = 0
        
        self.error_stats[node_name][error_type] += 1
    
    def get_hardening_metrics(self) -> Dict[str, Any]:
        """Get hardening and reliability metrics."""
        return {
            "budget_state": self.budget_tracker.state.to_dict(),
            "remaining_budget": self.budget_tracker.get_remaining_budget(),
            "error_statistics": self.error_stats,
            "retry_config": {
                "max_retries": self.retry_config.max_retries,
                "base_delay": self.retry_config.base_delay,
                "max_delay": self.retry_config.max_delay,
                "backoff_strategy": self.retry_config.backoff_strategy.value
            }
        }
    
    def reset_hardening_state(self) -> None:
        """Reset hardening state for new workflow execution."""
        self.budget_tracker.reset()
        self.error_stats.clear()
        
        self.logger.info("Hardening state reset for new workflow")


# =============================================================================
# USAGE EXAMPLES AND INTEGRATION HELPERS
# =============================================================================

def create_production_orchestrator(
    checkpointer_config: Optional[Dict[str, Any]] = None,
    budget_limits: Optional[Dict[str, int]] = None,
    retry_config: Optional[RetryConfig] = None
):
    """
    Create a production-ready orchestrator with hardening.
    
    Args:
        checkpointer_config: PostgreSQL checkpointer configuration
        budget_limits: Custom budget limits
        retry_config: Custom retry configuration
        
    Returns:
        Hardened orchestrator instance
    """
    from reagent.orchestration.langgraph_orchestrator import LangGraphOrchestrator
    
    # Create a hardened orchestrator class
    class HardenedLangGraphOrchestrator(OrchestrationHardening, LangGraphOrchestrator):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            
            # Apply custom configurations
            if budget_limits:
                self.budget_tracker = BudgetTracker(**budget_limits)
            
            if retry_config:
                self.retry_config = retry_config
                self.backoff_strategy = ExponentialBackoff(retry_config)
    
    return HardenedLangGraphOrchestrator(
        checkpointer_config=checkpointer_config,
        debug=False  # Disable debug in production
    )


async def execute_hardened_workflow(
    orchestrator: "HardenedLangGraphOrchestrator",
    workflow_name: str,
    input_data: Dict[str, Any],
    budget_limits: Optional[Dict[str, int]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Execute a workflow with full hardening and monitoring.
    
    Args:
        orchestrator: Hardened orchestrator instance
        workflow_name: Name of workflow to execute
        input_data: Input data for workflow
        budget_limits: Custom budget limits for this execution
        **kwargs: Additional execution parameters
        
    Returns:
        Enhanced execution results with hardening metrics
    """
    # Reset hardening state for new execution
    orchestrator.reset_hardening_state()
    
    # Apply custom budget limits if provided
    if budget_limits:
        orchestrator.budget_tracker = BudgetTracker(**budget_limits)
    
    try:
        # Execute workflow
        result = await orchestrator.execute_workflow(
            workflow_name=workflow_name,
            input_data=input_data,
            **kwargs
        )
        
        # Enhance result with hardening metrics
        result["hardening_metrics"] = orchestrator.get_hardening_metrics()
        
        return result
        
    except Exception as e:
        # Ensure we capture hardening metrics even on failure
        return {
            "success": False,
            "error": str(e),
            "hardening_metrics": orchestrator.get_hardening_metrics()
        }


# =============================================================================
# MONITORING INTEGRATION
# =============================================================================

def create_monitoring_callback(
    metrics_client: Optional[Any] = None
) -> Callable:
    """
    Create a callback for monitoring hardening metrics.
    
    Args:
        metrics_client: Optional metrics client (Prometheus, etc.)
        
    Returns:
        Monitoring callback function
    """
    async def monitoring_callback(
        event_type: str,
        node_name: str,
        metrics: Dict[str, Any]
    ) -> None:
        """Log and emit hardening metrics."""
        
        logger.info(
            "Hardening monitoring event",
            event_type=event_type,
            node_name=node_name,
            metrics=metrics
        )
        
        # Emit to external metrics system if available
        if metrics_client:
            try:
                # Example Prometheus metrics emission
                if event_type == "node_completed":
                    metrics_client.inc("reagent_node_completions_total", {
                        "node_name": node_name
                    })
                    
                    if "execution_time" in metrics:
                        metrics_client.observe("reagent_node_duration_seconds", 
                                             metrics["execution_time"], {
                            "node_name": node_name
                        })
                
                elif event_type == "node_failed":
                    metrics_client.inc("reagent_node_failures_total", {
                        "node_name": node_name,
                        "error_type": metrics.get("error_type", "unknown")
                    })
                
                elif event_type == "budget_exceeded":
                    metrics_client.inc("reagent_budget_exceeded_total", {
                        "halt_reason": metrics.get("halt_reason", "unknown")
                    })
                    
            except Exception as e:
                logger.warning(
                    "Failed to emit metrics",
                    error=str(e),
                    event_type=event_type
                )
    
    return monitoring_callback