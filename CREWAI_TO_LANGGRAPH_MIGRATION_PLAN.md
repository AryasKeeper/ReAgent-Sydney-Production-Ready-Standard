# CrewAI → LangGraph Migration Architecture Plan

**Migration Date:** 2025-07-31  
**System:** ReAgent Sydney Multi-Agent Real Estate Intelligence Platform  
**Migration Scope:** Complete orchestration framework replacement

## Executive Summary

**Current State Analysis:**
- **35,323 lines** of agent code across 6 core agents
- **CrewAI v0.22.5** orchestration with hierarchical/sequential execution
- **Agent base class:** Abstract BaseReAgentAgent with standardized execution patterns
- **Tools integration:** LangChain Tool framework with Redis caching
- **Database:** PostgreSQL + TimescaleDB with complex agent state tracking
- **Vector DB:** Weaviate with property/buyer matching workflows

**Migration Objectives:**
1. Replace CrewAI orchestration with LangGraph state-based workflows
2. Preserve all existing agent functionality and tools exactly
3. Maintain 5-second query performance limit
4. Enable more sophisticated multi-agent coordination patterns
5. Improve debugging and workflow visualization capabilities

---

## Current CrewAI Architecture Analysis

### CrewAI Orchestration Patterns Identified

1. **Central Orchestrator Pattern** (`orchestrator.py`):
   ```python
   # Current CrewAI execution flow
   CrewOrchestrator → register_agent() → create_crew() → execute_crew()
   └── Sequential/Hierarchical Process modes
   └── Agent task delegation via CrewAI Task objects
   ```

2. **Agent Base Class Integration** (`base.py`):
   ```python
   BaseReAgentAgent._crew_agent: Optional[Agent]  # CrewAI agent instance
   └── create_crew_task() → Task(agent=self._crew_agent)
   └── _create_crew_agent() → Agent(role, goal, backstory, tools)
   ```

3. **Tool Integration Pattern**:
   ```python
   # Each agent maintains LangChain tools
   self._tools: List[Tool] = await self._initialize_tools()
   └── CrewAI Agent consumes tools directly
   ```

4. **Agent Coordination Modes**:
   - **Sequential:** Listing Watcher → Buyer Matchmaker → Agent Whisperer
   - **Hierarchical:** Off-Market Radar manages Seller Strategy decisions
   - **Consensus:** Multiple agents validate Suburb Signal analysis

### Current Agent Workflow Dependencies

```mermaid
graph TD
    A[Listing Watcher AU] --> B[Property Database]
    B --> C[Buyer Matchmaker AU]
    C --> D[Vector Search/Weaviate]
    D --> E[Agent Whisperer]
    
    F[Suburb Signal Agent] --> B
    F --> G[Market Analysis]
    G --> H[Seller Strategy Agent]
    
    I[Off-Market Radar AU] --> B
    I --> J[Council APIs]
    J --> H
    
    E --> K[User Reports]
    H --> K
```

---

## LangGraph Migration Architecture

### Phase 1: Framework Setup and Node Design

#### 1.1 LangGraph State Schema Design

```python
from typing import TypedDict, Annotated, List, Dict, Any, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

class ReAgentState(TypedDict):
    """Global state for ReAgent multi-agent workflows"""
    
    # Execution context
    workflow_id: str
    execution_mode: str  # "sequential", "parallel", "conditional"
    started_at: datetime
    
    # Agent communications
    messages: Annotated[List[BaseMessage], add_messages]
    agent_outputs: Dict[str, Any]  # Results from each agent
    agent_status: Dict[str, str]   # "pending", "running", "completed", "failed"
    
    # Data pipeline state
    property_data: Optional[Dict[str, Any]]
    buyer_profiles: Optional[List[Dict[str, Any]]]
    market_analysis: Optional[Dict[str, Any]]
    
    # Control flow
    next_agent: Optional[str]
    workflow_complete: bool
    error_context: Optional[Dict[str, Any]]
```

#### 1.2 Agent Node Architecture

Each ReAgent will become a LangGraph node with standardized interface:

```python
async def listing_watcher_node(state: ReAgentState) -> ReAgentState:
    """LangGraph node for Listing Watcher AU agent"""
    
    # Initialize agent if needed
    if not hasattr(listing_watcher_node, '_agent'):
        listing_watcher_node._agent = ListingWatcherAgent()
        await listing_watcher_node._agent.initialize()
    
    agent = listing_watcher_node._agent
    
    # Execute agent logic
    result = await agent.execute(state.get("input_data", {}))
    
    # Update state
    state["agent_outputs"]["listing_watcher"] = result
    state["agent_status"]["listing_watcher"] = "completed" if result["success"] else "failed"
    state["property_data"] = result.get("data", {})
    
    return state
```

#### 1.3 Tool Preservation Strategy

**No Changes Required** - LangGraph nodes can use existing LangChain tools directly:

```python
# Current tool usage (preserved exactly)
from langchain.tools import Tool

class BuyerMatchmakerNode:
    def __init__(self):
        self.tools = [
            Tool(name="vector_search", func=self._vector_search),
            Tool(name="calculate_match_score", func=self._calculate_match_score),
            # ... existing tools unchanged
        ]
```

### Phase 2: Workflow Migration Patterns

#### 2.1 Sequential CrewAI → LangGraph DAG

**Current CrewAI Sequential Flow:**
```python
# CrewAI sequential execution
crew = Crew(agents=[listing_watcher, buyer_matchmaker], process=Process.sequential)
result = crew.kickoff(tasks=[task1, task2])
```

**New LangGraph DAG Flow:**
```python
# LangGraph state-based flow
workflow = StateGraph(ReAgentState)
workflow.add_node("listing_watcher", listing_watcher_node)
workflow.add_node("buyer_matchmaker", buyer_matchmaker_node)
workflow.add_edge(START, "listing_watcher")
workflow.add_edge("listing_watcher", "buyer_matchmaker")
workflow.add_edge("buyer_matchmaker", END)

app = workflow.compile()
result = await app.ainvoke({"workflow_id": uuid4(), "messages": []})
```

#### 2.2 Hierarchical CrewAI → LangGraph Conditional Routing

**Current CrewAI Hierarchical:**
```python
# CrewAI manager-agent pattern
crew = Crew(
    agents=[off_market_radar, seller_strategy],
    process=Process.hierarchical,
    manager_agent=off_market_radar_agent
)
```

**New LangGraph Conditional Flow:**
```python
def route_to_seller_strategy(state: ReAgentState) -> str:
    """Conditional routing based on off-market analysis"""
    off_market_result = state["agent_outputs"].get("off_market_radar", {})
    
    if off_market_result.get("opportunities_found", 0) > 0:
        return "seller_strategy"
    else:
        return "end_workflow"

workflow.add_conditional_edges(
    "off_market_radar",
    route_to_seller_strategy,
    {"seller_strategy": "seller_strategy", "end_workflow": END}
)
```

### Phase 3: Advanced Orchestration Patterns

#### 3.1 Multi-Agent Parallel Execution

```python
def create_parallel_analysis_workflow():
    """Parallel execution of multiple analysis agents"""
    
    workflow = StateGraph(ReAgentState)
    
    # Add all analysis nodes
    workflow.add_node("listing_watcher", listing_watcher_node)
    workflow.add_node("suburb_signal", suburb_signal_node)
    workflow.add_node("off_market_radar", off_market_radar_node)
    workflow.add_node("synthesis", synthesis_node)  # Combines results
    
    # Parallel execution pattern
    workflow.add_edge(START, "listing_watcher")
    workflow.add_edge(START, "suburb_signal")
    workflow.add_edge(START, "off_market_radar")
    
    # All feed into synthesis
    workflow.add_edge("listing_watcher", "synthesis")
    workflow.add_edge("suburb_signal", "synthesis")
    workflow.add_edge("off_market_radar", "synthesis")
    workflow.add_edge("synthesis", END)
    
    return workflow.compile()
```

#### 3.2 Feedback Loop Integration

```python
def create_learning_workflow():
    """Agent feedback and learning workflow"""
    
    workflow = StateGraph(ReAgentState)
    
    workflow.add_node("buyer_matchmaker", buyer_matchmaker_node)
    workflow.add_node("feedback_processor", feedback_processor_node)
    workflow.add_node("model_updater", model_updater_node)
    
    # Feedback loop
    workflow.add_edge("buyer_matchmaker", "feedback_processor")
    workflow.add_conditional_edges(
        "feedback_processor",
        lambda state: "model_updater" if state.get("has_feedback") else END
    )
    workflow.add_edge("model_updater", "buyer_matchmaker")  # Loop back
    
    return workflow.compile()
```

---

## Implementation Strategy

### Phase 1: Core Framework Migration (Week 1)

**Day 1-2: Environment Setup**
```bash
# Add LangGraph to requirements.txt
langgraph>=0.6.2
langgraph-checkpoint-postgres>=2.1.0  # For PostgreSQL persistence
```

**Day 3-5: Base Architecture**
1. Create `ReAgentState` schema
2. Implement `BaseReAgentNode` wrapper class
3. Create workflow factory patterns
4. Test basic node execution

**Day 6-7: Agent Node Conversion**
1. Convert `ListingWatcherAgent` to LangGraph node
2. Validate tool integration works unchanged
3. Test against existing unit tests

### Phase 2: Workflow Pattern Migration (Week 2)

**Sequential Workflows:**
- Listing Watcher → Buyer Matchmaker → Agent Whisperer
- Property Analysis → Market Validation → Report Generation

**Parallel Workflows:**
- Multi-suburb analysis across Suburb Signal agents
- Concurrent API polling (Domain + RealEstate + Council APIs)

**Conditional Workflows:**
- Off-Market Radar → Seller Strategy (if opportunities found)
- Buyer Matching → Inspection Scheduling (if high-confidence matches)

### Phase 3: Advanced Features (Week 3)

**State Persistence:**
```python
from langgraph.checkpoint.postgres import PostgresCheckpointer

# Integrate with existing PostgreSQL
checkpointer = PostgresCheckpointer(connection_string=DATABASE_URL)
app = workflow.compile(checkpointer=checkpointer)
```

**Human-in-the-Loop:**
```python
from langgraph.prebuilt import interrupt

def agent_approval_node(state: ReAgentState) -> ReAgentState:
    """Require human approval for high-value decisions"""
    if state["estimated_property_value"] > 2_000_000:  # $2M+ properties
        interrupt("Requires agent approval for high-value property")
    return state
```

### Phase 4: Testing and Validation (Week 4)

**Performance Validation:**
- [ ] All workflows complete within 5-second limit
- [ ] No regression in agent accuracy metrics
- [ ] Database query performance maintained
- [ ] Weaviate vector search performance maintained

**Functionality Validation:**
- [ ] All 35,323 lines of agent code work unchanged
- [ ] Redis caching patterns preserved
- [ ] Error handling and retry mechanisms work
- [ ] Monitoring and metrics collection unchanged

---

## Migration Checklist

### Pre-Migration Requirements
- [ ] LangGraph 0.6.2+ installed and tested
- [ ] PostgreSQL checkpoint storage configured
- [ ] All existing tests passing with CrewAI
- [ ] Performance baseline measurements captured

### Agent Migration Checklist (Per Agent)
- [ ] Agent converted to LangGraph node wrapper
- [ ] All tools work unchanged in new node
- [ ] State management integrated
- [ ] Error handling preserved
- [ ] Metrics collection maintained
- [ ] Performance validated (5s limit)

### Workflow Migration Checklist
- [ ] Sequential workflows migrated
- [ ] Parallel workflows implemented
- [ ] Conditional routing logic migrated
- [ ] Inter-agent communication patterns work
- [ ] State persistence operational
- [ ] Debugging and logging maintained

### Production Deployment Checklist
- [ ] All integration tests passing
- [ ] Performance tests validate 5s limit
- [ ] Error rates within acceptable thresholds
- [ ] Monitoring dashboards updated
- [ ] Rollback plan tested and ready
- [ ] Documentation updated

---

## Risk Mitigation

### High-Risk Areas
1. **Vector Search Integration** - Weaviate client patterns may need adjustment
2. **Database Transaction Management** - PostgreSQL session handling in stateful workflows
3. **Redis Caching** - Cache key patterns may change with new state management
4. **Performance** - State serialization overhead could impact 5s limit

### Mitigation Strategies
1. **Gradual Migration** - Migrate one agent at a time with thorough testing
2. **Parallel Running** - Run CrewAI and LangGraph side-by-side during transition
3. **Performance Monitoring** - Continuous monitoring during migration
4. **Quick Rollback** - Feature flags to instantly revert to CrewAI if needed

### Success Metrics
- **Zero Downtime** during migration
- **No Performance Degradation** - maintain 5s query limit
- **100% Feature Parity** - all existing functionality preserved
- **Improved Debuggability** - better workflow visualization and state inspection

---

## Expected Benefits Post-Migration

### Technical Benefits
1. **Better State Management** - Explicit state transitions vs implicit CrewAI coordination
2. **Enhanced Debugging** - Visual workflow graphs and state inspection
3. **More Flexible Routing** - Conditional logic based on agent outputs
4. **Improved Error Handling** - State-based error recovery and retry mechanisms
5. **Better Testing** - Individual node testing and workflow simulation

### Business Benefits
1. **Faster Development** - More intuitive workflow patterns for complex multi-agent scenarios
2. **Better Monitoring** - Enhanced visibility into agent coordination and bottlenecks
3. **Improved Reliability** - More predictable execution patterns and error recovery
4. **Enhanced User Experience** - More responsive multi-agent workflows

**Migration Status:** Ready to begin Phase 1 implementation