"""
ReAgent Sydney - Observability Module

Comprehensive observability infrastructure including:
- Prometheus metrics collection
- OpenTelemetry distributed tracing
- Production monitoring and correlation
"""

from .metrics import (
    # Metrics instances
    agent_runs_total,
    agent_steps,
    tool_calls_total,
    llm_tokens,
    vector_latency_ms,
    db_latency_ms,
    cache_hit_ratio,
    langgraph_workflow_executions_total,
    langgraph_node_executions_total,
    http_requests_total,
    
    # Decorators
    track_agent_execution,
    track_tool_call,
    track_langgraph_workflow,
    
    # Utility functions
    record_llm_usage,
    record_vector_operation,
    record_db_operation,
    update_cache_hit_ratio,
    update_system_metrics,
    get_metrics,
    set_request_context,
    get_context_labels,
)

from .tracing import (
    # Tracing setup
    initialize_tracing,
    get_tracer,
    ReAgentTracer,
    
    # Decorators
    trace_agent_execution,
    trace_langgraph_node,
    trace_external_api_call,
    trace_database_operation,
    trace_vector_operation,
    trace_llm_call,
    
    # Context managers
    TracedWorkflow,
    
    # Utility functions
    set_trace_context,
    add_span_event,
    add_span_attribute,
    get_trace_id,
    get_span_id,
)

__all__ = [
    # Metrics
    "agent_runs_total",
    "agent_steps", 
    "tool_calls_total",
    "llm_tokens",
    "vector_latency_ms",
    "db_latency_ms",
    "cache_hit_ratio",
    "langgraph_workflow_executions_total",
    "langgraph_node_executions_total",
    "http_requests_total",
    "track_agent_execution",
    "track_tool_call",
    "track_langgraph_workflow",
    "record_llm_usage",
    "record_vector_operation", 
    "record_db_operation",
    "update_cache_hit_ratio",
    "update_system_metrics",
    "get_metrics",
    "set_request_context",
    "get_context_labels",
    
    # Tracing
    "initialize_tracing",
    "get_tracer",
    "ReAgentTracer",
    "trace_agent_execution",
    "trace_langgraph_node",
    "trace_external_api_call",
    "trace_database_operation",
    "trace_vector_operation",
    "trace_llm_call",
    "TracedWorkflow",
    "set_trace_context",
    "add_span_event",
    "add_span_attribute",
    "get_trace_id",
    "get_span_id",
]