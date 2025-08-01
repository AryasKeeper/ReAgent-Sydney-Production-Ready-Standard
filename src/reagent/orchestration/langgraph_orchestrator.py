"""
ReAgent Sydney - LangGraph Orchestrator

Pure LangGraph orchestration system replacing CrewAI for multi-agent coordination.
"""

import asyncio
import time
from typing import Any, Dict, List, Optional, Union, Callable
from datetime import datetime
from uuid import uuid4
import structlog
from enum import Enum

from langgraph import StateGraph, MessageGraph
try:
    from langgraph_checkpoint_postgres import PostgresCheckpointer
except ImportError:
    from langgraph.checkpoint.postgres import PostgresCheckpointer
from langgraph.pregel import Pregel
from langgraph.errors import GraphRecursionError

from reagent.orchestration.state import (
    ReAgentState, AgentStatus, AgentExecutionResult,
    create_initial_state, update_agent_status
)
from reagent.orchestration.base_node import BaseReAgentNode
from reagent.agents.base import BaseReAgentAgent
from reagent.core.database import get_database
from reagent.utils.logging import get_logger


logger = structlog.get_logger(__name__)


class WorkflowMode(str, Enum):
    """Workflow execution modes."""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"  
    CONDITIONAL = "conditional"
    HIERARCHICAL = "hierarchical"


class LangGraphOrchestrator:
    """
    Pure LangGraph orchestrator for ReAgent Sydney.
    
    Replaces CrewAI with native LangGraph workflows for improved performance,
    better state management, and modern Python stack compatibility.
    """
    
    def __init__(
        self,
        checkpointer_config: Optional[Dict[str, Any]] = None,
        max_iterations: int = 100,
        debug: bool = False
    ):
        """
        Initialize LangGraph orchestrator.
        
        Args:
            checkpointer_config: PostgreSQL checkpointer configuration
            max_iterations: Maximum workflow iterations
            debug: Enable debug logging
        """
        self.logger = logger.bind(component="langgraph_orchestrator")
        self.max_iterations = max_iterations
        self.debug = debug
        
        # Initialize PostgreSQL checkpointer
        self.checkpointer = self._setup_checkpointer(checkpointer_config)
        
        # Workflow registry
        self.workflows: Dict[str, StateGraph] = {}
        self.compiled_workflows: Dict[str, Pregel] = {}
        
        # Agent node registry
        self.agent_nodes: Dict[str, BaseReAgentNode] = {}
        
        # Active workflow tracking
        self.active_threads: Dict[str, Dict[str, Any]] = {}
        
        self.logger.info("LangGraph orchestrator initialized")
    
    def _setup_checkpointer(self, config: Optional[Dict[str, Any]]) -> PostgresCheckpointer:
        """Setup PostgreSQL checkpointer for state persistence."""
        if config is None:
            config = {
                "connection_string": "postgresql://reagent:reagent@localhost:5432/reagent",
                "schema": "public"
            }
        
        return PostgresCheckpointer(**config)
    
    def register_agent(
        self, 
        agent: BaseReAgentAgent,
        node_name: Optional[str] = None,
        dependencies: Optional[List[str]] = None,
        timeout_seconds: int = 300
    ) -> str:
        """
        Register an agent as a LangGraph node.
        
        Args:
            agent: ReAgent agent to register
            node_name: Optional override for node name
            dependencies: List of agent dependencies
            timeout_seconds: Node execution timeout
            
        Returns:
            Node name for workflow construction
        """
        node = BaseReAgentNode(
            agent=agent,
            node_name=node_name,
            dependencies=dependencies,
            timeout_seconds=timeout_seconds
        )
        
        self.agent_nodes[node.node_name] = node
        
        self.logger.info(
            "Agent registered as LangGraph node",
            agent_name=agent.config.name,
            node_name=node.node_name,
            dependencies=dependencies
        )
        
        return node.node_name
    
    def create_workflow(
        self,
        workflow_name: str,
        agent_sequence: List[str],
        mode: WorkflowMode = WorkflowMode.SEQUENTIAL,
        conditional_logic: Optional[Dict[str, Callable]] = None
    ) -> StateGraph:
        """
        Create a LangGraph workflow from registered agents.
        
        Args:
            workflow_name: Unique workflow identifier
            agent_sequence: List of agent node names
            mode: Workflow execution mode
            conditional_logic: Optional conditional routing logic
            
        Returns:
            Configured StateGraph workflow
        """
        if workflow_name in self.workflows:
            raise ValueError(f"Workflow '{workflow_name}' already exists")
        
        # Validate all agents are registered
        missing_agents = [name for name in agent_sequence if name not in self.agent_nodes]
        if missing_agents:
            raise ValueError(f"Unregistered agents: {missing_agents}")
        
        # Create workflow graph
        workflow = StateGraph(ReAgentState)
        
        # Add agent nodes
        for agent_name in agent_sequence:
            workflow.add_node(agent_name, self.agent_nodes[agent_name])
        
        # Configure workflow edges based on mode
        if mode == WorkflowMode.SEQUENTIAL:
            self._configure_sequential_workflow(workflow, agent_sequence)
            
        elif mode == WorkflowMode.PARALLEL:
            self._configure_parallel_workflow(workflow, agent_sequence)
            
        elif mode == WorkflowMode.CONDITIONAL:
            if not conditional_logic:
                raise ValueError("Conditional workflow requires conditional_logic")
            self._configure_conditional_workflow(workflow, agent_sequence, conditional_logic)
            
        elif mode == WorkflowMode.HIERARCHICAL:
            self._configure_hierarchical_workflow(workflow, agent_sequence)
        
        # Set entry and finish points
        workflow.set_entry_point(agent_sequence[0])
        workflow.set_finish_point("__end__")
        
        # Store workflow
        self.workflows[workflow_name] = workflow
        
        self.logger.info(
            "Workflow created",
            workflow_name=workflow_name,
            mode=mode.value,
            agents=agent_sequence
        )
        
        return workflow
    
    def _configure_sequential_workflow(
        self, 
        workflow: StateGraph, 
        agent_sequence: List[str]
    ) -> None:
        """Configure sequential agent execution."""
        for i, agent_name in enumerate(agent_sequence):
            if i < len(agent_sequence) - 1:
                next_agent = agent_sequence[i + 1]
                workflow.add_edge(agent_name, next_agent)
            else:
                workflow.add_edge(agent_name, "__end__")
    
    def _configure_parallel_workflow(
        self, 
        workflow: StateGraph, 
        agent_sequence: List[str]
    ) -> None:
        """Configure parallel agent execution."""
        # All agents execute in parallel from start
        start_node = agent_sequence[0]
        
        # Create convergence node
        workflow.add_node("converge", self._create_convergence_node(agent_sequence))
        
        # Connect all agents to convergence
        for agent_name in agent_sequence:
            workflow.add_edge(agent_name, "converge")
        
        workflow.add_edge("converge", "__end__")
    
    def _configure_conditional_workflow(
        self,
        workflow: StateGraph,
        agent_sequence: List[str],
        conditional_logic: Dict[str, Callable]
    ) -> None:
        """Configure conditional agent execution."""
        # Add conditional edges based on logic
        for agent_name in agent_sequence:
            if agent_name in conditional_logic:
                workflow.add_conditional_edges(
                    agent_name,
                    conditional_logic[agent_name]
                )
            else:
                # Default to next agent or end
                next_idx = agent_sequence.index(agent_name) + 1
                if next_idx < len(agent_sequence):
                    workflow.add_edge(agent_name, agent_sequence[next_idx])
                else:
                    workflow.add_edge(agent_name, "__end__")
    
    def _configure_hierarchical_workflow(
        self,
        workflow: StateGraph,
        agent_sequence: List[str]
    ) -> None:
        """Configure hierarchical agent execution based on dependencies."""
        # Sort agents by dependency hierarchy
        sorted_agents = self._topological_sort(agent_sequence)
        
        # Connect agents based on dependencies
        for agent_name in sorted_agents:
            node = self.agent_nodes[agent_name]
            
            if not node.dependencies:
                # No dependencies, can start immediately
                if agent_name != sorted_agents[0]:
                    workflow.add_edge("__start__", agent_name)
            else:
                # Add edges from dependencies
                for dep in node.dependencies:
                    if dep in agent_sequence:
                        workflow.add_edge(dep, agent_name)
        
        # Connect leaf nodes to end
        leaf_nodes = [
            name for name in sorted_agents 
            if not any(
                name in self.agent_nodes[other].dependencies 
                for other in sorted_agents if other != name
            )
        ]
        
        for leaf in leaf_nodes:
            workflow.add_edge(leaf, "__end__")
    
    def _topological_sort(self, agent_names: List[str]) -> List[str]:
        """Sort agents by dependency hierarchy."""
        # Simple topological sort based on dependencies
        sorted_agents = []
        remaining = set(agent_names)
        
        while remaining:
            # Find agents with no unresolved dependencies
            ready = [
                name for name in remaining 
                if not any(
                    dep in remaining 
                    for dep in self.agent_nodes[name].dependencies
                )
            ]
            
            if not ready:
                # Circular dependency - break with arbitrary choice
                ready = [next(iter(remaining))]
            
            sorted_agents.extend(ready)
            remaining -= set(ready)
        
        return sorted_agents
    
    def _create_convergence_node(self, agent_names: List[str]) -> Callable:
        """Create a convergence node for parallel workflows."""
        async def converge(state: ReAgentState) -> ReAgentState:
            """Wait for all parallel agents to complete."""
            completed_agents = [
                name for name, status in state["agent_status"].items()
                if status == AgentStatus.COMPLETED and name in agent_names
            ]
            
            if len(completed_agents) == len(agent_names):
                self.logger.info(
                    "All parallel agents completed",
                    completed_agents=completed_agents
                )
            
            return state
        
        return converge
    
    def compile_workflow(self, workflow_name: str) -> Pregel:
        """
        Compile a workflow for execution.
        
        Args:
            workflow_name: Name of workflow to compile
            
        Returns:
            Compiled Pregel workflow
        """
        if workflow_name not in self.workflows:
            raise ValueError(f"Unknown workflow: {workflow_name}")
        
        workflow = self.workflows[workflow_name]
        
        compiled = workflow.compile(
            checkpointer=self.checkpointer,
            debug=self.debug
        )
        
        self.compiled_workflows[workflow_name] = compiled
        
        self.logger.info("Workflow compiled", workflow_name=workflow_name)
        
        return compiled
    
    async def execute_workflow(
        self,
        workflow_name: str,
        input_data: Dict[str, Any],
        thread_id: Optional[str] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        interrupt_before: Optional[List[str]] = None,
        interrupt_after: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Execute a compiled workflow.
        
        Args:
            workflow_name: Name of workflow to execute
            input_data: Input data for workflow
            thread_id: Optional thread ID for checkpointing
            session_id: Optional session ID
            user_id: Optional user ID
            interrupt_before: Nodes to interrupt before
            interrupt_after: Nodes to interrupt after
            
        Returns:
            Workflow execution results
        """
        if workflow_name not in self.compiled_workflows:
            # Auto-compile if not compiled
            self.compile_workflow(workflow_name)
        
        compiled_workflow = self.compiled_workflows[workflow_name]
        
        # Generate thread ID if not provided
        if not thread_id:
            thread_id = f"thread_{uuid4()}"
        
        # Create initial state
        initial_state = create_initial_state(
            workflow_id=thread_id,
            workflow_name=workflow_name,
            session_id=session_id or f"session_{uuid4()}",
            user_id=user_id or "system",
            original_input=input_data
        )
        
        # Track active workflow
        self.active_threads[thread_id] = {
            "workflow_name": workflow_name,
            "started_at": datetime.utcnow(),
            "status": "running"
        }
        
        try:
            self.logger.info(
                "Starting workflow execution",
                workflow_name=workflow_name,
                thread_id=thread_id
            )
            
            start_time = time.time()
            
            # Execute workflow
            config = {
                "configurable": {"thread_id": thread_id},
                "recursion_limit": self.max_iterations
            }
            
            if interrupt_before:
                config["interrupt_before"] = interrupt_before
            if interrupt_after:
                config["interrupt_after"] = interrupt_after
            
            final_state = None
            async for state in compiled_workflow.astream(initial_state, config):
                final_state = state
                
                # Log progress
                self.logger.debug(
                    "Workflow step completed",
                    thread_id=thread_id,
                    current_agents=list(state.get("agent_status", {}).keys())
                )
            
            execution_time = time.time() - start_time
            
            # Update tracking
            self.active_threads[thread_id].update({
                "status": "completed",
                "completed_at": datetime.utcnow(),
                "execution_time": execution_time
            })
            
            self.logger.info(
                "Workflow execution completed",
                workflow_name=workflow_name,
                thread_id=thread_id,
                execution_time=execution_time
            )
            
            return {
                "success": True,
                "thread_id": thread_id,
                "execution_time": execution_time,
                "final_state": final_state,
                "agent_results": final_state.get("agent_outputs", {}) if final_state else {}
            }
            
        except GraphRecursionError as e:
            self.logger.error(
                "Workflow recursion limit exceeded",
                workflow_name=workflow_name,
                thread_id=thread_id,
                limit=self.max_iterations,
                error=str(e)
            )
            
            self.active_threads[thread_id]["status"] = "failed"
            
            return {
                "success": False,
                "thread_id": thread_id,
                "error": f"Recursion limit exceeded: {str(e)}",
                "error_type": "recursion_limit"
            }
            
        except Exception as e:
            execution_time = time.time() - start_time
            
            self.logger.error(
                "Workflow execution failed",
                workflow_name=workflow_name,
                thread_id=thread_id,
                error=str(e),
                execution_time=execution_time
            )
            
            self.active_threads[thread_id].update({
                "status": "failed",
                "error": str(e),
                "execution_time": execution_time
            })
            
            return {
                "success": False,
                "thread_id": thread_id,
                "execution_time": execution_time,
                "error": str(e),
                "error_type": "execution_error"
            }
        
        finally:
            # Clean up completed threads after some time
            if thread_id in self.active_threads:
                # Mark for cleanup (in production, use a background task)
                pass
    
    async def get_workflow_state(self, thread_id: str) -> Optional[ReAgentState]:
        """Get current state of a workflow thread."""
        for workflow_name, compiled_workflow in self.compiled_workflows.items():
            try:
                config = {"configurable": {"thread_id": thread_id}}
                state = await compiled_workflow.aget_state(config)
                return state.values if state else None
            except Exception:
                continue
        
        return None
    
    def list_active_workflows(self) -> Dict[str, Dict[str, Any]]:
        """List all active workflow threads."""
        return {
            thread_id: info 
            for thread_id, info in self.active_threads.items()
            if info["status"] == "running"
        }
    
    def get_workflow_metrics(self) -> Dict[str, Any]:
        """Get orchestrator metrics."""
        total_threads = len(self.active_threads)
        running_threads = len([
            t for t in self.active_threads.values() 
            if t["status"] == "running"
        ])
        completed_threads = len([
            t for t in self.active_threads.values() 
            if t["status"] == "completed"
        ])
        failed_threads = len([
            t for t in self.active_threads.values() 
            if t["status"] == "failed"
        ])
        
        return {
            "total_workflows": len(self.workflows),
            "compiled_workflows": len(self.compiled_workflows),
            "registered_agents": len(self.agent_nodes),
            "total_threads": total_threads,
            "running_threads": running_threads,
            "completed_threads": completed_threads,
            "failed_threads": failed_threads,
            "success_rate": completed_threads / max(total_threads, 1) * 100
        }


# Global orchestrator instance
_orchestrator: Optional[LangGraphOrchestrator] = None


def get_orchestrator() -> LangGraphOrchestrator:
    """Get global LangGraph orchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = LangGraphOrchestrator()
    return _orchestrator


async def execute_standard_workflow(
    input_data: Dict[str, Any],
    workflow_type: str = "property_intelligence",
    agents: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Execute a standard ReAgent workflow.
    
    Args:
        input_data: Input data for the workflow
        workflow_type: Type of workflow to execute
        agents: Optional list of specific agents to use
        
    Returns:
        Workflow execution results
    """
    orchestrator = get_orchestrator()
    
    # Define standard workflows
    standard_workflows = {
        "property_intelligence": [
            "listing_watcher", "suburb_signal", "buyer_matchmaker"
        ],
        "seller_optimization": [
            "listing_watcher", "suburb_signal", "seller_strategy"
        ],
        "off_market_discovery": [
            "off_market_radar", "suburb_signal", "buyer_matchmaker"
        ],
        "full_analysis": [
            "listing_watcher", "suburb_signal", "buyer_matchmaker",
            "seller_strategy", "off_market_radar", "agent_whisperer"
        ]
    }
    
    agent_sequence = agents or standard_workflows.get(workflow_type, ["listing_watcher"])
    
    # Create workflow if it doesn't exist
    if workflow_type not in orchestrator.workflows:
        orchestrator.create_workflow(
            workflow_name=workflow_type,
            agent_sequence=agent_sequence,
            mode=WorkflowMode.SEQUENTIAL
        )
    
    # Execute workflow
    return await orchestrator.execute_workflow(
        workflow_name=workflow_type,
        input_data=input_data
    )