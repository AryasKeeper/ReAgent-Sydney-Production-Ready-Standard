"""
ReAgent Sydney - Base LangGraph Node

Base class for wrapping existing ReAgent agents as LangGraph nodes
while preserving all existing functionality.
"""

import asyncio
import time
from typing import Dict, Any, Optional, List
from datetime import datetime
import traceback
import structlog

from reagent.agents.base import BaseReAgentAgent
from reagent.orchestration.state import (
    ReAgentState, AgentStatus, AgentExecutionResult,
    update_agent_status
)


logger = structlog.get_logger(__name__)


class BaseReAgentNode:
    """
    Base wrapper class for converting ReAgent agents to LangGraph nodes.
    
    This class maintains complete compatibility with existing agent implementations
    while enabling them to work within LangGraph workflows.
    """
    
    def __init__(
        self, 
        agent: BaseReAgentAgent,
        node_name: Optional[str] = None,
        dependencies: Optional[List[str]] = None,
        timeout_seconds: int = 300
    ):
        """
        Initialize the LangGraph node wrapper.
        
        Args:
            agent: The ReAgent agent to wrap
            node_name: Optional override for node name (defaults to agent.config.name)
            dependencies: List of agent names this node depends on
            timeout_seconds: Maximum execution time for this node
        """
        self.agent = agent
        self.node_name = node_name or agent.config.name.lower().replace(" ", "_")
        self.dependencies = dependencies or []
        self.timeout_seconds = timeout_seconds
        self.logger = logger.bind(node=self.node_name)
        
        # Track initialization state
        self._initialized = False
        self._initialization_lock = asyncio.Lock()
    
    async def __call__(self, state: ReAgentState) -> ReAgentState:
        """
        Execute this node within a LangGraph workflow.
        
        Args:
            state: Current workflow state
            
        Returns:
            Updated workflow state with node execution results
        """
        start_time = time.time()
        
        try:
            self.logger.info(
                "Starting node execution",
                workflow_id=state["workflow_id"],
                node=self.node_name
            )
            
            # Ensure agent is initialized
            await self._ensure_initialized()
            
            # Check if node can execute (dependencies met, not already running, etc.)
            if not self._can_execute(state):
                self.logger.warning(
                    "Node execution skipped - conditions not met",
                    node=self.node_name,
                    status=state["agent_status"].get(self.node_name, "unknown")
                )
                return self._update_state_skipped(state, start_time)
            
            # Update status to running
            state = update_agent_status(state, self.node_name, AgentStatus.RUNNING)
            
            # Prepare input data from current state
            input_data = self._prepare_input_data(state)
            
            # Execute the agent with timeout
            result = await asyncio.wait_for(
                self.agent.execute(input_data),
                timeout=self.timeout_seconds
            )
            
            execution_time = time.time() - start_time
            
            # Process the agent result
            agent_result = AgentExecutionResult(
                agent_name=self.node_name,
                status=AgentStatus.COMPLETED if result["success"] else AgentStatus.FAILED,
                execution_time=execution_time,
                success=result["success"],
                data=result.get("data", {}),
                error=result.get("error"),
                metadata={
                    "execution_id": result.get("execution_id"),
                    "tasks_completed": result.get("tasks_completed", 0),
                    "agent_version": self.agent.config.version
                }
            )
            
            # Update state with results
            state = self._update_state_with_result(state, agent_result)
            
            self.logger.info(
                "Node execution completed",
                node=self.node_name,
                success=result["success"],
                execution_time=execution_time,
                workflow_id=state["workflow_id"]
            )
            
            return state
            
        except asyncio.TimeoutError:
            execution_time = time.time() - start_time
            error_msg = f"Node {self.node_name} timed out after {self.timeout_seconds} seconds"
            
            self.logger.error(
                "Node execution timeout",
                node=self.node_name,
                timeout_seconds=self.timeout_seconds,
                workflow_id=state["workflow_id"]
            )
            
            return self._update_state_with_error(state, error_msg, execution_time)
            
        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"Node {self.node_name} failed: {str(e)}"
            
            self.logger.error(
                "Node execution failed",
                node=self.node_name,
                error=str(e),
                traceback=traceback.format_exc(),
                workflow_id=state["workflow_id"]
            )
            
            return self._update_state_with_error(state, error_msg, execution_time)
    
    async def _ensure_initialized(self) -> None:
        """Ensure the agent is initialized (thread-safe)."""
        if self._initialized:
            return
            
        async with self._initialization_lock:
            if not self._initialized:
                await self.agent.initialize()
                self._initialized = True
                self.logger.info("Agent initialized", node=self.node_name)
    
    def _can_execute(self, state: ReAgentState) -> bool:
        """
        Check if this node can execute based on current state.
        
        Args:
            state: Current workflow state
            
        Returns:
            True if node can execute
        """
        # Check current status
        current_status = state["agent_status"].get(self.node_name, AgentStatus.PENDING)
        if current_status in [AgentStatus.RUNNING, AgentStatus.COMPLETED]:
            return False
        
        # Check dependencies
        if self.dependencies:
            completed_agents = [
                name for name, status in state["agent_status"].items()
                if status == AgentStatus.COMPLETED
            ]
            
            missing_deps = set(self.dependencies) - set(completed_agents)
            if missing_deps:
                self.logger.debug(
                    "Dependencies not met",
                    node=self.node_name,
                    missing_dependencies=list(missing_deps)
                )
                return False
        
        return True
    
    def _prepare_input_data(self, state: ReAgentState) -> Dict[str, Any]:
        """
        Prepare input data for agent execution based on current state.
        
        Args:
            state: Current workflow state
            
        Returns:
            Input data dictionary for agent execution
        """
        input_data = {
            # Include original workflow input
            **state["original_input"],
            
            # Add workflow context
            "workflow_id": state["workflow_id"],
            "workflow_name": state["workflow_name"],
            "session_id": state["session_id"],
            "user_id": state["user_id"],
            
            # Add results from dependency agents
            "dependency_results": {
                dep_name: state["agent_outputs"].get(dep_name, {})
                for dep_name in self.dependencies
            },
            
            # Add relevant data from state
            "property_data": state.get("property_data"),
            "buyer_profiles": state.get("buyer_profiles"),
            "market_analysis": state.get("market_analysis"),
            "seller_strategies": state.get("seller_strategies"),
            "off_market_opportunities": state.get("off_market_opportunities"),
            
            # Add vector search context
            "vector_search_results": state.get("vector_search_results"),
            "embeddings_cache": state.get("embeddings_cache", {}),
        }
        
        return input_data
    
    def _update_state_with_result(
        self, 
        state: ReAgentState, 
        result: AgentExecutionResult
    ) -> ReAgentState:
        """
        Update state with successful agent execution result.
        
        Args:
            state: Current workflow state
            result: Agent execution result
            
        Returns:
            Updated state
        """
        # Update agent status and results
        state = update_agent_status(state, self.node_name, result.status, result)
        
        # Update domain-specific data based on agent type
        self._update_domain_data(state, result)
        
        return state
    
    def _update_state_skipped(self, state: ReAgentState, start_time: float) -> ReAgentState:
        """Update state when node execution is skipped."""
        execution_time = time.time() - start_time
        
        result = AgentExecutionResult(
            agent_name=self.node_name,
            status=AgentStatus.SKIPPED,
            execution_time=execution_time,
            success=True,
            data={},
            metadata={"reason": "execution_conditions_not_met"}
        )
        
        return update_agent_status(state, self.node_name, AgentStatus.SKIPPED, result)
    
    def _update_state_with_error(
        self, 
        state: ReAgentState, 
        error_msg: str, 
        execution_time: float
    ) -> ReAgentState:
        """
        Update state with error information.
        
        Args:
            state: Current workflow state
            error_msg: Error message
            execution_time: Time spent on execution
            
        Returns:
            Updated state with error context
        """
        result = AgentExecutionResult(
            agent_name=self.node_name,
            status=AgentStatus.FAILED,
            execution_time=execution_time,
            success=False,
            error=error_msg,
            metadata={"failed_at": datetime.utcnow().isoformat()}
        )
        
        # Update state with failure
        state = update_agent_status(state, self.node_name, AgentStatus.FAILED, result)
        
        # Update error context
        if state["error_context"] is None:
            state["error_context"] = {}
        
        state["error_context"][self.node_name] = {
            "error": error_msg,
            "timestamp": datetime.utcnow().isoformat(),
            "execution_time": execution_time
        }
        
        return state
    
    def _update_domain_data(self, state: ReAgentState, result: AgentExecutionResult) -> None:
        """
        Update domain-specific data in state based on agent type.
        
        Args:
            state: Current workflow state (modified in place)
            result: Agent execution result
        """
        agent_data = result.data
        
        # Update state based on agent type/name
        if "listing_watcher" in self.node_name:
            state["property_data"] = agent_data.get("properties", agent_data)
            
        elif "buyer_matchmaker" in self.node_name:
            state["buyer_profiles"] = agent_data.get("buyers", agent_data.get("profiles", []))
            if "matches" in agent_data:
                # Store match results in vector search results
                state["vector_search_results"] = agent_data["matches"]
                
        elif "suburb_signal" in self.node_name:
            state["market_analysis"] = agent_data.get("analysis", agent_data)
            
        elif "seller_strategy" in self.node_name:
            state["seller_strategies"] = agent_data.get("strategies", agent_data)
            
        elif "off_market_radar" in self.node_name:
            state["off_market_opportunities"] = agent_data.get("opportunities", [])
            
        # All agents can contribute to embeddings cache
        if "embeddings" in agent_data:
            state["embeddings_cache"].update(agent_data["embeddings"])
    
    def __repr__(self) -> str:
        return f"<BaseReAgentNode(name='{self.node_name}', agent='{self.agent.config.name}')>"