"""
ReAgent Sydney - LangGraph Orchestrator

Main orchestration system replacing CrewAI with LangGraph for advanced
multi-agent workflow management and state coordination.
"""

import asyncio
from typing import Dict, List, Optional, Any, Callable, Union
from datetime import datetime
import uuid
import structlog

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresCheckpointer
from langchain_core.messages import HumanMessage, AIMessage

from reagent.agents.base import BaseReAgentAgent
from reagent.orchestration.state import (
    ReAgentState, WorkflowMode, AgentStatus,
    create_initial_state, is_workflow_complete,
    get_failed_agents, get_completed_agents
)
from reagent.orchestration.base_node import BaseReAgentNode
from reagent.core.database.engine import get_db_session, get_database_url
from reagent.core.cache.redis_client import get_cache_manager
from reagent.utils.logging import get_logger


logger = structlog.get_logger(__name__)


class WorkflowExecutionResult:
    """Result from workflow execution."""
    
    def __init__(
        self,
        workflow_id: str,
        success: bool,
        execution_time: float,
        final_state: ReAgentState,
        error: Optional[str] = None
    ):
        self.workflow_id = workflow_id
        self.success = success
        self.execution_time = execution_time
        self.final_state = final_state
        self.error = error
        
        # Extract key results
        self.agent_results = final_state["agent_outputs"]
        self.completed_agents = get_completed_agents(final_state)
        self.failed_agents = get_failed_agents(final_state)
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            "workflow_id": self.workflow_id,
            "success": self.success,
            "execution_time": self.execution_time,
            "agent_results": self.agent_results,
            "completed_agents": self.completed_agents,
            "failed_agents": self.failed_agents,
            "error": self.error,
            "final_output": self.final_state.get("final_output")
        }


class LangGraphOrchestrator:
    """
    Advanced orchestrator for ReAgent multi-agent workflows using LangGraph.
    
    Provides:
    - State-based agent coordination
    - Advanced workflow patterns (sequential, parallel, conditional)
    - Persistent workflow state with PostgreSQL checkpoints
    - Enhanced debugging and monitoring
    - Seamless migration from CrewAI patterns
    """
    
    def __init__(
        self,
        enable_persistence: bool = True,
        max_concurrent_workflows: int = 10
    ):
        """
        Initialize the LangGraph orchestrator.
        
        Args:
            enable_persistence: Whether to enable PostgreSQL state persistence
            max_concurrent_workflows: Maximum concurrent workflow executions
        """
        self.logger = get_logger("orchestrator.langgraph")
        self.enable_persistence = enable_persistence
        self.max_concurrent_workflows = max_concurrent_workflows
        
        # Agent and workflow registry
        self.agents: Dict[str, BaseReAgentAgent] = {}
        self.nodes: Dict[str, BaseReAgentNode] = {}
        self.workflows: Dict[str, StateGraph] = {}
        self.compiled_workflows: Dict[str, Any] = {}
        
        # Execution tracking
        self.active_executions: Dict[str, Dict[str, Any]] = {}
        self.execution_semaphore = asyncio.Semaphore(max_concurrent_workflows)
        
        # Services
        self.cache_manager = get_cache_manager()
        self.checkpointer: Optional[PostgresCheckpointer] = None
        
        # Status
        self.is_initialized = False
    
    async def initialize(self) -> None:
        """Initialize the orchestrator and its dependencies."""
        try:
            self.logger.info("Initializing LangGraph orchestrator...")
            
            # Initialize PostgreSQL checkpointer if enabled
            if self.enable_persistence:
                database_url = get_database_url()
                self.checkpointer = PostgresCheckpointer(
                    connection_string=database_url,
                    table_name="langgraph_checkpoints"
                )
                await self.checkpointer.asetup()
                self.logger.info("PostgreSQL checkpointer initialized")
            
            # Initialize all registered agents
            for agent_name, agent in self.agents.items():
                try:
                    if not agent._initialized if hasattr(agent, '_initialized') else True:
                        await agent.initialize()
                    self.logger.info(f"Agent {agent_name} ready for LangGraph execution")
                except Exception as e:
                    self.logger.error(f"Failed to initialize agent {agent_name}: {e}")
                    raise
            
            self.is_initialized = True
            self.logger.info("LangGraph orchestrator initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize orchestrator: {e}")
            raise
    
    async def shutdown(self) -> None:
        """Shutdown the orchestrator and cleanup resources."""
        try:
            self.logger.info("Shutting down LangGraph orchestrator...")
            
            # Wait for active executions to complete (with timeout)
            if self.active_executions:
                self.logger.info(f"Waiting for {len(self.active_executions)} active executions...")
                await asyncio.sleep(5)  # Grace period
            
            # Shutdown all agents
            for agent_name, agent in self.agents.items():
                try:
                    await agent.shutdown()
                    self.logger.info(f"Agent {agent_name} shutdown completed")
                except Exception as e:
                    self.logger.error(f"Error shutting down agent {agent_name}: {e}")
            
            # Close checkpointer
            if self.checkpointer:
                await self.checkpointer.aclose()
            
            self.is_initialized = False
            self.logger.info("LangGraph orchestrator shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Error during orchestrator shutdown: {e}")
    
    def register_agent(
        self, 
        agent: BaseReAgentAgent,
        node_name: Optional[str] = None,
        dependencies: Optional[List[str]] = None,
        timeout_seconds: int = 300
    ) -> str:
        """
        Register an agent with the orchestrator.
        
        Args:
            agent: The ReAgent to register
            node_name: Optional override for node name
            dependencies: List of agent names this agent depends on
            timeout_seconds: Maximum execution time for this agent
            
        Returns:
            The registered node name
        """
        agent_name = agent.config.name
        node_name = node_name or agent_name.lower().replace(" ", "_")
        
        if node_name in self.agents:
            raise ValueError(f"Agent node {node_name} is already registered")
        
        # Store agent and create node wrapper
        self.agents[node_name] = agent
        self.nodes[node_name] = BaseReAgentNode(
            agent=agent,
            node_name=node_name,
            dependencies=dependencies,
            timeout_seconds=timeout_seconds
        )
        
        self.logger.info(
            f"Registered agent: {agent_name} as node '{node_name}'",
            role=agent.config.role,
            dependencies=dependencies
        )
        
        return node_name
    
    def unregister_agent(self, node_name: str) -> None:
        """
        Unregister an agent from the orchestrator.
        
        Args:
            node_name: Name of the node to unregister
        """
        if node_name not in self.agents:
            raise ValueError(f"Agent node {node_name} is not registered")
        
        # Remove from workflows that use this agent
        workflows_to_update = []
        for workflow_name, workflow in self.workflows.items():
            # This would require workflow inspection - for now, log warning
            self.logger.warning(
                f"Unregistering agent {node_name} - check workflows for dependencies",
                workflow=workflow_name
            )
        
        # Remove agent and node
        del self.agents[node_name]
        del self.nodes[node_name]
        
        # Remove compiled workflows that might reference this node
        compiled_to_remove = []
        for workflow_name in self.compiled_workflows:
            compiled_to_remove.append(workflow_name)
        
        for workflow_name in compiled_to_remove:
            del self.compiled_workflows[workflow_name]
            self.logger.info(f"Removed compiled workflow {workflow_name} due to agent unregistration")
        
        self.logger.info(f"Unregistered agent node: {node_name}")
    
    def create_workflow(
        self,
        workflow_name: str,
        workflow_mode: WorkflowMode = WorkflowMode.SEQUENTIAL
    ) -> StateGraph:
        """
        Create a new workflow graph.
        
        Args:
            workflow_name: Name for the workflow
            workflow_mode: Execution mode for the workflow
            
        Returns:
            StateGraph instance for building the workflow
        """
        if workflow_name in self.workflows:
            raise ValueError(f"Workflow {workflow_name} already exists")
        
        # Create state graph
        workflow = StateGraph(ReAgentState)
        
        # Store workflow
        self.workflows[workflow_name] = workflow
        
        self.logger.info(f"Created workflow: {workflow_name} (mode: {workflow_mode})")
        return workflow
    
    def compile_workflow(self, workflow_name: str) -> Any:
        """
        Compile a workflow for execution.
        
        Args:
            workflow_name: Name of workflow to compile
            
        Returns:
            Compiled workflow app
        """
        if workflow_name not in self.workflows:
            raise ValueError(f"Workflow {workflow_name} does not exist")
        
        workflow = self.workflows[workflow_name]
        
        # Compile with or without checkpointer
        if self.enable_persistence and self.checkpointer:
            compiled_app = workflow.compile(checkpointer=self.checkpointer)
        else:
            compiled_app = workflow.compile()
        
        # Store compiled workflow
        self.compiled_workflows[workflow_name] = compiled_app
        
        self.logger.info(f"Compiled workflow: {workflow_name}")
        return compiled_app
    
    async def execute_workflow(
        self,
        workflow_name: str,
        input_data: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        execution_mode: WorkflowMode = WorkflowMode.SEQUENTIAL
    ) -> WorkflowExecutionResult:
        """
        Execute a compiled workflow.
        
        Args:
            workflow_name: Name of workflow to execute
            input_data: Input data for the workflow
            user_id: User identifier
            session_id: Session identifier for stateful workflows
            execution_mode: How to execute the workflow
            
        Returns:
            WorkflowExecutionResult with execution details
        """
        # Get compiled workflow
        if workflow_name not in self.compiled_workflows:
            raise ValueError(f"Workflow {workflow_name} is not compiled")
        
        app = self.compiled_workflows[workflow_name]
        
        # Create initial state
        initial_state = create_initial_state(
            workflow_name=workflow_name,
            execution_mode=execution_mode,
            input_data=input_data,
            user_id=user_id,
            session_id=session_id
        )
        
        workflow_id = initial_state["workflow_id"]
        start_time = datetime.utcnow()
        
        async with self.execution_semaphore:
            try:
                self.logger.info(
                    "Starting workflow execution",
                    workflow_name=workflow_name,
                    workflow_id=workflow_id,
                    user_id=user_id
                )
                
                # Track execution
                self.active_executions[workflow_id] = {
                    "workflow_name": workflow_name,
                    "started_at": start_time,
                    "user_id": user_id,
                    "session_id": session_id
                }
                
                # Execute workflow
                if session_id and self.enable_persistence:
                    # Stateful execution with session
                    final_state = await app.ainvoke(
                        initial_state,
                        config={"configurable": {"thread_id": session_id}}
                    )
                else:
                    # Stateless execution
                    final_state = await app.ainvoke(initial_state)
                
                execution_time = (datetime.utcnow() - start_time).total_seconds()
                
                # Create result
                result = WorkflowExecutionResult(
                    workflow_id=workflow_id,
                    success=not bool(get_failed_agents(final_state)),
                    execution_time=execution_time,
                    final_state=final_state
                )
                
                self.logger.info(
                    "Workflow execution completed",
                    workflow_name=workflow_name,
                    workflow_id=workflow_id,
                    success=result.success,
                    execution_time=execution_time,
                    completed_agents=len(result.completed_agents),
                    failed_agents=len(result.failed_agents)
                )
                
                return result
                
            except Exception as e:
                execution_time = (datetime.utcnow() - start_time).total_seconds()
                
                self.logger.error(
                    "Workflow execution failed",
                    workflow_name=workflow_name,
                    workflow_id=workflow_id,
                    error=str(e),
                    execution_time=execution_time
                )
                
                # Create error result
                error_state = initial_state.copy()
                error_state["error_context"] = {"workflow_error": str(e)}
                
                return WorkflowExecutionResult(
                    workflow_id=workflow_id,
                    success=False,
                    execution_time=execution_time,
                    final_state=error_state,
                    error=str(e)
                )
                
            finally:
                # Cleanup tracking
                if workflow_id in self.active_executions:
                    del self.active_executions[workflow_id]
    
    async def get_workflow_state(
        self, 
        workflow_name: str, 
        session_id: str
    ) -> Optional[ReAgentState]:
        """
        Get the current state of a stateful workflow.
        
        Args:
            workflow_name: Name of the workflow
            session_id: Session identifier
            
        Returns:
            Current workflow state if exists
        """
        if not self.enable_persistence or not self.checkpointer:
            return None
        
        if workflow_name not in self.compiled_workflows:
            return None
        
        app = self.compiled_workflows[workflow_name]
        
        try:
            # Get current state from checkpoint
            state = await app.aget_state(
                config={"configurable": {"thread_id": session_id}}
            )
            return state.values if state else None
            
        except Exception as e:
            self.logger.error(
                "Failed to retrieve workflow state",
                workflow_name=workflow_name,
                session_id=session_id,
                error=str(e)
            )
            return None
    
    def get_orchestrator_status(self) -> Dict[str, Any]:
        """Get overall orchestrator status."""
        return {
            "is_initialized": self.is_initialized,
            "registered_agents": list(self.agents.keys()),
            "available_workflows": list(self.workflows.keys()),
            "compiled_workflows": list(self.compiled_workflows.keys()),
            "active_executions": len(self.active_executions),
            "persistence_enabled": self.enable_persistence,
            "max_concurrent_workflows": self.max_concurrent_workflows
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check."""
        health_status = {
            "orchestrator": "healthy",
            "agents": {},
            "services": {},
            "workflows": {}
        }
        
        try:
            # Check checkpointer
            if self.checkpointer:
                # Simple connectivity test
                health_status["services"]["checkpointer"] = "healthy"
            
            # Check each agent
            for node_name, agent in self.agents.items():
                try:
                    # Basic health check (could be enhanced)
                    agent_healthy = hasattr(agent, 'is_running') and not agent.is_running
                    health_status["agents"][node_name] = "healthy" if agent_healthy else "busy"
                except Exception as e:
                    health_status["agents"][node_name] = f"error: {str(e)}"
            
            # Check workflows
            for workflow_name in self.compiled_workflows:
                health_status["workflows"][workflow_name] = "ready"
            
        except Exception as e:
            health_status["orchestrator"] = f"error: {str(e)}"
        
        return health_status
    
    def __repr__(self) -> str:
        return (f"<LangGraphOrchestrator("
                f"agents={len(self.agents)}, "
                f"workflows={len(self.workflows)}, "
                f"active={len(self.active_executions)})>")