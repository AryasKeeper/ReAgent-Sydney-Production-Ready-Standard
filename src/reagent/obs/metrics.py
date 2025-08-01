"""
ReAgent Sydney - Enhanced Observability Metrics

Comprehensive Prometheus metrics collection for production monitoring,
including agent workflows, LangGraph execution, and system performance.
"""

import time
import functools
import psutil
import asyncio
from typing import Dict, Any, Optional, Callable, List
from uuid import uuid4
from contextvars import ContextVar
from prometheus_client import (
    Counter, Histogram, Gauge, Info, Summary, Enum,
    CollectorRegistry, REGISTRY, generate_latest
)
from reagent.utils.logging import get_logger

logger = get_logger(__name__)

# Context variables for request correlation
request_id_context: ContextVar[str] = ContextVar('request_id', default='')
agent_run_id_context: ContextVar[str] = ContextVar('agent_run_id', default='')
tenant_id_context: ContextVar[str] = ContextVar('tenant_id', default='default')

# =================================================================
# AGENT EXECUTION METRICS (Enhanced)
# =================================================================

agent_runs_total = Counter(
    'reagent_agent_runs_total',
    'Total agent runs with enhanced labeling',
    ['agent', 'status', 'tenant_id', 'workflow_type']
)

agent_steps = Histogram(
    'reagent_agent_steps_duration_seconds',
    'Duration of individual agent steps',
    ['agent', 'step_type', 'tenant_id'],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 25.0, 60.0, float('inf')]
)

agent_execution_duration_seconds = Histogram(
    'reagent_agent_execution_duration_seconds',
    'Total agent execution duration',
    ['agent', 'execution_type', 'tenant_id'],
    buckets=[0.5, 1.0, 5.0, 10.0, 30.0, 60.0, 300.0, 600.0, 1200.0, float('inf')]
)

agent_memory_usage_bytes = Gauge(
    'reagent_agent_memory_usage_bytes',
    'Current memory usage by agent',
    ['agent', 'tenant_id']
)

agent_active_tasks = Gauge(
    'reagent_agent_active_tasks',
    'Number of currently active agent tasks',
    ['agent', 'tenant_id']
)

# =================================================================
# TOOL USAGE METRICS
# =================================================================

tool_calls_total = Counter(
    'reagent_tool_calls_total',
    'Total tool invocations with outcome tracking',
    ['tool', 'outcome', 'agent', 'tenant_id']
)

tool_execution_duration_seconds = Histogram(
    'reagent_tool_execution_duration_seconds',
    'Tool execution duration',
    ['tool', 'agent'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, float('inf')]
)

tool_errors_total = Counter(
    'reagent_tool_errors_total',
    'Tool execution errors',
    ['tool', 'error_type', 'agent']
)

# =================================================================
# LLM METRICS
# =================================================================

llm_tokens = Counter(
    'reagent_llm_tokens_total',
    'LLM token consumption tracking',
    ['agent', 'phase', 'token_type', 'model']
)

llm_requests_total = Counter(
    'reagent_llm_requests_total',
    'Total LLM API requests',
    ['model', 'status', 'agent']
)

llm_response_time_seconds = Histogram(
    'reagent_llm_response_time_seconds',
    'LLM API response time',
    ['model', 'agent'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, float('inf')]
)

llm_rate_limit_hits_total = Counter(
    'reagent_llm_rate_limit_hits_total',
    'LLM rate limit encounters',
    ['model', 'provider']
)

# =================================================================
# VECTOR DATABASE METRICS
# =================================================================

vector_latency_ms = Histogram(
    'reagent_vector_latency_milliseconds',
    'Vector database operation latency',
    ['operation', 'collection', 'status'],
    buckets=[1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, float('inf')]
)

vector_operations_total = Counter(
    'reagent_vector_operations_total',
    'Total vector database operations',
    ['operation', 'collection', 'status']
)

vector_embeddings_created_total = Counter(
    'reagent_vector_embeddings_created_total',
    'Vector embeddings created',
    ['content_type', 'model']
)

vector_search_results_count = Histogram(
    'reagent_vector_search_results_count',
    'Number of results returned by vector searches',
    ['collection', 'search_type'],
    buckets=[1, 5, 10, 25, 50, 100, 250, 500, float('inf')]
)

# =================================================================
# DATABASE METRICS
# =================================================================

db_latency_ms = Histogram(
    'reagent_db_latency_milliseconds',
    'Database operation latency',
    ['operation', 'table', 'status'],
    buckets=[1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, float('inf')]
)

db_connections_active = Gauge(
    'reagent_db_connections_active',
    'Active database connections',
    ['pool_name']
)

db_connections_total = Counter(
    'reagent_db_connections_total',
    'Total database connections created',
    ['pool_name', 'status']
)

db_query_errors_total = Counter(
    'reagent_db_query_errors_total',
    'Database query errors',
    ['error_type', 'table', 'operation']
)

# =================================================================
# CACHE METRICS
# =================================================================

cache_hit_ratio = Gauge(
    'reagent_cache_hit_ratio',
    'Cache hit ratio (0-1)',
    ['cache_type', 'tenant_id']
)

cache_operations_total = Counter(
    'reagent_cache_operations_total',
    'Cache operations',
    ['operation', 'cache_type', 'status', 'tenant_id']
)

cache_memory_usage_bytes = Gauge(
    'reagent_cache_memory_usage_bytes',
    'Cache memory usage',
    ['cache_type']
)

cache_evictions_total = Counter(
    'reagent_cache_evictions_total',
    'Cache evictions',
    ['cache_type', 'reason']
)

# =================================================================
# LANGGRAPH WORKFLOW METRICS
# =================================================================

langgraph_workflow_executions_total = Counter(
    'reagent_langgraph_workflow_executions_total',
    'LangGraph workflow executions',
    ['workflow_name', 'status', 'tenant_id']
)

langgraph_workflow_duration_seconds = Histogram(
    'reagent_langgraph_workflow_duration_seconds',
    'LangGraph workflow execution time',
    ['workflow_name', 'tenant_id'],
    buckets=[1, 5, 10, 30, 60, 300, 600, 1200, 2400, float('inf')]
)

langgraph_node_executions_total = Counter(
    'reagent_langgraph_node_executions_total',
    'LangGraph node executions',
    ['node_name', 'workflow_name', 'status']
)

langgraph_node_duration_seconds = Histogram(
    'reagent_langgraph_node_duration_seconds',
    'LangGraph node execution time',
    ['node_name', 'workflow_name'],
    buckets=[0.1, 0.5, 1.0, 5.0, 10.0, 30.0, 60.0, float('inf')]
)

langgraph_state_checkpoints_total = Counter(
    'reagent_langgraph_state_checkpoints_total',
    'LangGraph state checkpoints created',
    ['workflow_name', 'status']
)

# =================================================================
# BUSINESS METRICS
# =================================================================

properties_processed_total = Counter(
    'reagent_properties_processed_total',
    'Properties processed by the system',
    ['source', 'status', 'property_type', 'suburb']
)

buyer_matches_created_total = Counter(
    'reagent_buyer_matches_created_total',
    'Buyer matches created',
    ['match_quality', 'property_type', 'tenant_id']
)

notifications_sent_total = Counter(
    'reagent_notifications_sent_total',
    'Notifications sent to users',
    ['channel', 'type', 'status', 'tenant_id']
)

market_analysis_requests_total = Counter(
    'reagent_market_analysis_requests_total',
    'Market analysis requests',
    ['analysis_type', 'suburb', 'status']
)

# =================================================================
# EXTERNAL API METRICS
# =================================================================

external_api_requests_total = Counter(
    'reagent_external_api_requests_total',
    'External API requests',
    ['api_name', 'endpoint', 'status', 'tenant_id']
)

external_api_response_time_seconds = Histogram(
    'reagent_external_api_response_time_seconds',
    'External API response time',
    ['api_name', 'endpoint'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, float('inf')]
)

external_api_rate_limit_hits_total = Counter(
    'reagent_external_api_rate_limit_hits_total',
    'External API rate limit hits',
    ['api_name']
)

external_api_errors_total = Counter(
    'reagent_external_api_errors_total',
    'External API errors',
    ['api_name', 'error_type', 'status_code']
)

# =================================================================
# SYSTEM PERFORMANCE METRICS
# =================================================================

system_cpu_usage_percent = Gauge(
    'reagent_system_cpu_usage_percent',
    'System CPU usage percentage'
)

system_memory_usage_percent = Gauge(
    'reagent_system_memory_usage_percent',
    'System memory usage percentage'
)

system_disk_usage_percent = Gauge(
    'reagent_system_disk_usage_percent',
    'System disk usage percentage',
    ['mount_point']
)

component_health_status = Gauge(
    'reagent_component_health_status',
    'Component health status (1=healthy, 0.5=degraded, 0=unhealthy)',
    ['component']
)

# =================================================================
# REQUEST METRICS
# =================================================================

http_requests_total = Counter(
    'reagent_http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code']
)

http_request_duration_seconds = Histogram(
    'reagent_http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 25.0, float('inf')]
)

concurrent_requests = Gauge(
    'reagent_concurrent_requests',
    'Number of concurrent requests'
)

# =================================================================
# DECORATORS AND UTILITIES
# =================================================================

def set_request_context(request_id: str = None, agent_run_id: str = None, tenant_id: str = None):
    """Set request context for correlation."""
    if request_id:
        request_id_context.set(request_id)
    if agent_run_id:
        agent_run_id_context.set(agent_run_id)
    if tenant_id:
        tenant_id_context.set(tenant_id)

def get_context_labels() -> Dict[str, str]:
    """Get current context labels for metrics."""
    return {
        'tenant_id': tenant_id_context.get('default'),
        'request_id': request_id_context.get(''),
        'agent_run_id': agent_run_id_context.get('')
    }

def track_agent_execution(agent_name: str, workflow_type: str = "default"):
    """Enhanced decorator to track agent execution with full context."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Set up context
            run_id = str(uuid4())
            agent_run_id_context.set(run_id)
            tenant_id = tenant_id_context.get('default')
            
            start_time = time.time()
            agent_active_tasks.labels(agent=agent_name, tenant_id=tenant_id).inc()
            
            try:
                result = await func(*args, **kwargs)
                
                # Record success metrics
                duration = time.time() - start_time
                agent_runs_total.labels(
                    agent=agent_name,
                    status="success",
                    tenant_id=tenant_id,
                    workflow_type=workflow_type
                ).inc()
                
                agent_execution_duration_seconds.labels(
                    agent=agent_name,
                    execution_type=workflow_type,
                    tenant_id=tenant_id
                ).observe(duration)
                
                logger.info(
                    "Agent execution completed",
                    agent_name=agent_name,
                    workflow_type=workflow_type,
                    duration_seconds=duration,
                    run_id=run_id
                )
                
                return result
                
            except Exception as e:
                # Record failure metrics
                duration = time.time() - start_time
                error_type = type(e).__name__
                
                agent_runs_total.labels(
                    agent=agent_name,
                    status="failed",
                    tenant_id=tenant_id,
                    workflow_type=workflow_type
                ).inc()
                
                agent_execution_duration_seconds.labels(
                    agent=agent_name,
                    execution_type=workflow_type,
                    tenant_id=tenant_id
                ).observe(duration)
                
                logger.error(
                    "Agent execution failed",
                    agent_name=agent_name,
                    workflow_type=workflow_type,
                    error=str(e),
                    error_type=error_type,
                    duration_seconds=duration,
                    run_id=run_id,
                    exc_info=True
                )
                
                raise
                
            finally:
                agent_active_tasks.labels(agent=agent_name, tenant_id=tenant_id).dec()
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # Similar implementation for sync functions
            run_id = str(uuid4())
            agent_run_id_context.set(run_id)
            tenant_id = tenant_id_context.get('default')
            
            start_time = time.time()
            agent_active_tasks.labels(agent=agent_name, tenant_id=tenant_id).inc()
            
            try:
                result = func(*args, **kwargs)
                
                duration = time.time() - start_time
                agent_runs_total.labels(
                    agent=agent_name,
                    status="success",
                    tenant_id=tenant_id,
                    workflow_type=workflow_type
                ).inc()
                
                agent_execution_duration_seconds.labels(
                    agent=agent_name,
                    execution_type=workflow_type,
                    tenant_id=tenant_id
                ).observe(duration)
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                error_type = type(e).__name__
                
                agent_runs_total.labels(
                    agent=agent_name,
                    status="failed",
                    tenant_id=tenant_id,
                    workflow_type=workflow_type
                ).inc()
                
                raise
                
            finally:
                agent_active_tasks.labels(agent=agent_name, tenant_id=tenant_id).dec()
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
            
    return decorator

def track_tool_call(tool_name: str, agent_name: str = "unknown"):
    """Track tool invocations with outcome and performance."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tenant_id = tenant_id_context.get('default')
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                
                duration = time.time() - start_time
                tool_calls_total.labels(
                    tool=tool_name,
                    outcome="success",
                    agent=agent_name,
                    tenant_id=tenant_id
                ).inc()
                
                tool_execution_duration_seconds.labels(
                    tool=tool_name,
                    agent=agent_name
                ).observe(duration)
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                error_type = type(e).__name__
                
                tool_calls_total.labels(
                    tool=tool_name,
                    outcome="failed",
                    agent=agent_name,
                    tenant_id=tenant_id
                ).inc()
                
                tool_errors_total.labels(
                    tool=tool_name,
                    error_type=error_type,
                    agent=agent_name
                ).inc()
                
                tool_execution_duration_seconds.labels(
                    tool=tool_name,
                    agent=agent_name
                ).observe(duration)
                
                raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            tenant_id = tenant_id_context.get('default')
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                
                duration = time.time() - start_time
                tool_calls_total.labels(
                    tool=tool_name,
                    outcome="success",
                    agent=agent_name,
                    tenant_id=tenant_id
                ).inc()
                
                tool_execution_duration_seconds.labels(
                    tool=tool_name,
                    agent=agent_name
                ).observe(duration)
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                error_type = type(e).__name__
                
                tool_calls_total.labels(
                    tool=tool_name,
                    outcome="failed",
                    agent=agent_name,
                    tenant_id=tenant_id
                ).inc()
                
                tool_errors_total.labels(
                    tool=tool_name,
                    error_type=error_type,
                    agent=agent_name
                ).inc()
                
                raise
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
            
    return decorator

def track_langgraph_workflow(workflow_name: str):
    """Track LangGraph workflow execution."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tenant_id = tenant_id_context.get('default')
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                
                duration = time.time() - start_time
                langgraph_workflow_executions_total.labels(
                    workflow_name=workflow_name,
                    status="success",
                    tenant_id=tenant_id
                ).inc()
                
                langgraph_workflow_duration_seconds.labels(
                    workflow_name=workflow_name,
                    tenant_id=tenant_id
                ).observe(duration)
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                langgraph_workflow_executions_total.labels(
                    workflow_name=workflow_name,
                    status="failed",
                    tenant_id=tenant_id
                ).inc()
                
                langgraph_workflow_duration_seconds.labels(
                    workflow_name=workflow_name,
                    tenant_id=tenant_id
                ).observe(duration)
                
                raise
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return func
            
    return decorator

# =================================================================
# UTILITY FUNCTIONS
# =================================================================

def record_llm_usage(
    agent: str,
    phase: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    response_time: float
):
    """Record LLM token usage and performance."""
    llm_tokens.labels(
        agent=agent,
        phase=phase,
        token_type="prompt",
        model=model
    ).inc(prompt_tokens)
    
    llm_tokens.labels(
        agent=agent,
        phase=phase,
        token_type="completion",
        model=model
    ).inc(completion_tokens)
    
    llm_response_time_seconds.labels(
        model=model,
        agent=agent
    ).observe(response_time)

def record_vector_operation(
    operation: str,
    collection: str,
    duration_ms: float,
    status: str = "success",
    result_count: int = 0
):
    """Record vector database operation metrics."""
    vector_latency_ms.labels(
        operation=operation,
        collection=collection,
        status=status
    ).observe(duration_ms)
    
    vector_operations_total.labels(
        operation=operation,
        collection=collection,
        status=status
    ).inc()
    
    if operation == "search" and result_count > 0:
        vector_search_results_count.labels(
            collection=collection,
            search_type="similarity"
        ).observe(result_count)

def record_db_operation(
    operation: str,
    table: str,
    duration_ms: float,
    status: str = "success"
):
    """Record database operation metrics."""
    db_latency_ms.labels(
        operation=operation,
        table=table,
        status=status
    ).observe(duration_ms)

def update_cache_hit_ratio(cache_type: str, hit_rate: float, tenant_id: str = "default"):
    """Update cache hit ratio metric."""
    cache_hit_ratio.labels(
        cache_type=cache_type,
        tenant_id=tenant_id
    ).set(hit_rate)

def update_system_metrics():
    """Update system performance metrics."""
    try:
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        system_cpu_usage_percent.set(cpu_percent)
        
        # Memory usage
        memory = psutil.virtual_memory()
        system_memory_usage_percent.set(memory.percent)
        
        # Disk usage
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                system_disk_usage_percent.labels(
                    mount_point=partition.mountpoint
                ).set(usage.percent)
            except (PermissionError, FileNotFoundError):
                continue
                
    except Exception as e:
        logger.error("Failed to update system metrics", error=str(e))

# =================================================================
# ADVANCED AGENT PERFORMANCE METRICS
# =================================================================

# Agent coordination metrics
agent_coordination_duration_seconds = Histogram(
    'reagent_agent_coordination_duration_seconds',
    'Time spent coordinating between agents',
    ['workflow_type', 'coordination_type', 'tenant_id'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, float('inf')]
)

agent_state_transitions_total = Counter(
    'reagent_agent_state_transitions_total',
    'Total agent state transitions in workflows',
    ['workflow_name', 'from_state', 'to_state', 'agent']
)

agent_decision_accuracy = Gauge(
    'reagent_agent_decision_accuracy',
    'Agent decision accuracy score (0-1)',
    ['agent', 'decision_type', 'tenant_id']
)

agent_resource_utilization = Gauge(
    'reagent_agent_resource_utilization',
    'Agent resource utilization percentage',
    ['agent', 'resource_type', 'tenant_id']
)

# Property intelligence metrics
property_valuation_accuracy = Gauge(
    'reagent_property_valuation_accuracy',
    'Property valuation accuracy compared to actual sales',
    ['suburb', 'property_type', 'valuation_model']
)

market_prediction_accuracy = Gauge(
    'reagent_market_prediction_accuracy',
    'Market trend prediction accuracy over time',
    ['suburb', 'prediction_type', 'time_horizon']
)

buyer_preference_match_score = Histogram(
    'reagent_buyer_preference_match_score',
    'Distribution of buyer preference match scores',
    ['agent', 'property_type', 'tenant_id'],
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
)

property_intelligence_latency_ms = Histogram(
    'reagent_property_intelligence_latency_milliseconds',
    'Property intelligence analysis latency',
    ['analysis_type', 'complexity', 'agent'],
    buckets=[10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, float('inf')]
)

# Sydney market specific metrics
sydney_suburb_activity_score = Gauge(
    'reagent_sydney_suburb_activity_score',
    'Real-time suburb market activity score (0-10)',
    ['suburb', 'property_type']
)

sydney_price_movement_velocity = Gauge(
    'reagent_sydney_price_movement_velocity',
    'Rate of price changes in Sydney suburbs ($/day)',
    ['suburb', 'property_type', 'movement_direction']
)

sydney_inventory_levels = Gauge(
    'reagent_sydney_inventory_levels',
    'Current property inventory levels by suburb',
    ['suburb', 'property_type', 'price_range']
)

# Agent workflow metrics
workflow_complexity_score = Histogram(
    'reagent_workflow_complexity_score',
    'Workflow complexity measurement',
    ['workflow_name', 'agent_count'],
    buckets=[1, 2, 3, 5, 8, 10, 15, 20, float('inf')]
)

workflow_success_rate = Gauge(
    'reagent_workflow_success_rate',
    'Workflow success rate over time window',
    ['workflow_name', 'time_window']
)

workflow_bottleneck_duration_seconds = Histogram(
    'reagent_workflow_bottleneck_duration_seconds',
    'Time spent waiting for bottleneck agents',
    ['workflow_name', 'bottleneck_agent'],
    buckets=[1, 5, 10, 30, 60, 300, 600, float('inf')]
)

# Business intelligence metrics
conversion_funnel_metrics = Counter(
    'reagent_conversion_funnel_total',
    'Conversion funnel tracking for real estate workflows',
    ['funnel_stage', 'property_type', 'suburb', 'outcome']
)

customer_satisfaction_score = Gauge(
    'reagent_customer_satisfaction_score',
    'Customer satisfaction with recommendations (1-10)',
    ['interaction_type', 'agent', 'tenant_id']
)

revenue_impact_tracking = Counter(
    'reagent_revenue_impact_aud_total',
    'Revenue impact tracking in AUD',
    ['impact_type', 'property_type', 'suburb']
)

# =================================================================
# OPERATIONAL EXCELLENCE METRICS
# =================================================================

sla_compliance_score = Gauge(
    'reagent_sla_compliance_score',
    'SLA compliance score (0-1)',
    ['sla_type', 'service', 'tenant_id']
)

data_quality_score = Gauge(
    'reagent_data_quality_score',
    'Data quality score for various sources (0-1)',
    ['data_source', 'quality_dimension', 'tenant_id']
)

process_automation_efficiency = Gauge(
    'reagent_process_automation_efficiency',
    'Process automation efficiency score (0-1)',
    ['process_type', 'automation_level']
)

cost_per_operation_aud = Histogram(
    'reagent_cost_per_operation_aud',
    'Cost per operation in AUD',
    ['operation_type', 'complexity_level'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0, 50.0, float('inf')]
)

# =================================================================
# REAL-TIME MONITORING METRICS
# =================================================================

real_time_alerts_total = Counter(
    'reagent_real_time_alerts_total',
    'Real-time alerts generated',
    ['alert_type', 'severity', 'component', 'tenant_id']
)

anomaloy_detection_score = Gauge(
    'reagent_anomaly_detection_score',
    'Anomaly detection confidence score (0-1)',
    ['metric_type', 'detection_algorithm', 'tenant_id']
)

health_check_status = Gauge(
    'reagent_health_check_status',
    'Health check status (1=healthy, 0.5=degraded, 0=unhealthy)',
    ['component', 'check_type']
)

performance_degradation_factor = Gauge(
    'reagent_performance_degradation_factor',
    'Performance degradation factor (1=normal, >1=degraded)',
    ['component', 'metric_type']
)

# =================================================================
# METRICS COLLECTION ENDPOINT
# =================================================================

def get_metrics() -> bytes:
    """Get Prometheus metrics in text format."""
    # Update system metrics before serving
    update_system_metrics()
    return generate_latest(REGISTRY)

# =================================================================
# ADVANCED UTILITY FUNCTIONS
# =================================================================

def record_agent_coordination(
    workflow_type: str,
    coordination_type: str,
    duration: float,
    tenant_id: str = "default"
):
    """Record agent coordination metrics."""
    agent_coordination_duration_seconds.labels(
        workflow_type=workflow_type,
        coordination_type=coordination_type,
        tenant_id=tenant_id
    ).observe(duration)

def record_state_transition(
    workflow_name: str,
    from_state: str,
    to_state: str,
    agent: str
):
    """Record agent state transitions."""
    agent_state_transitions_total.labels(
        workflow_name=workflow_name,
        from_state=from_state,
        to_state=to_state,
        agent=agent
    ).inc()

def update_property_intelligence_metrics(
    suburb: str,
    property_type: str,
    valuation_accuracy: float,
    market_activity: float,
    price_velocity: float,
    inventory_level: int
):
    """Update Sydney property intelligence metrics."""
    property_valuation_accuracy.labels(
        suburb=suburb,
        property_type=property_type,
        valuation_model="reagent_ai"
    ).set(valuation_accuracy)
    
    sydney_suburb_activity_score.labels(
        suburb=suburb,
        property_type=property_type
    ).set(market_activity)
    
    sydney_price_movement_velocity.labels(
        suburb=suburb,
        property_type=property_type,
        movement_direction="increase" if price_velocity > 0 else "decrease"
    ).set(abs(price_velocity))
    
    sydney_inventory_levels.labels(
        suburb=suburb,
        property_type=property_type,
        price_range="all"
    ).set(inventory_level)

def record_workflow_performance(
    workflow_name: str,
    complexity: int,
    success_rate: float,
    bottleneck_agent: str = None,
    bottleneck_duration: float = 0
):
    """Record workflow performance metrics."""
    workflow_complexity_score.labels(
        workflow_name=workflow_name,
        agent_count=complexity
    ).observe(complexity)
    
    workflow_success_rate.labels(
        workflow_name=workflow_name,
        time_window="1h"
    ).set(success_rate)
    
    if bottleneck_agent and bottleneck_duration > 0:
        workflow_bottleneck_duration_seconds.labels(
            workflow_name=workflow_name,
            bottleneck_agent=bottleneck_agent
        ).observe(bottleneck_duration)

def record_business_intelligence(
    funnel_stage: str,
    property_type: str,
    suburb: str,
    outcome: str,
    satisfaction_score: float = None,
    revenue_impact: float = None
):
    """Record business intelligence metrics."""
    conversion_funnel_metrics.labels(
        funnel_stage=funnel_stage,
        property_type=property_type,
        suburb=suburb,
        outcome=outcome
    ).inc()
    
    if satisfaction_score is not None:
        customer_satisfaction_score.labels(
            interaction_type=funnel_stage,
            agent="system",
            tenant_id="default"
        ).set(satisfaction_score)
    
    if revenue_impact is not None and revenue_impact > 0:
        revenue_impact_tracking.labels(
            impact_type="commission",
            property_type=property_type,
            suburb=suburb
        ).inc(revenue_impact)

def update_operational_metrics(
    sla_compliance: float,
    data_quality: float,
    automation_efficiency: float,
    cost_per_op: float,
    service: str = "reagent"
):
    """Update operational excellence metrics."""
    sla_compliance_score.labels(
        sla_type="response_time",
        service=service,
        tenant_id="default"
    ).set(sla_compliance)
    
    data_quality_score.labels(
        data_source="composite",
        quality_dimension="accuracy",
        tenant_id="default"
    ).set(data_quality)
    
    process_automation_efficiency.labels(
        process_type="property_analysis",
        automation_level="full"
    ).set(automation_efficiency)
    
    cost_per_operation_aud.labels(
        operation_type="property_analysis",
        complexity_level="standard"
    ).observe(cost_per_op)

def record_health_metrics(
    component: str,
    health_status: float,
    performance_factor: float = 1.0,
    anomaly_score: float = 0.0
):
    """Record real-time health and performance metrics."""
    health_check_status.labels(
        component=component,
        check_type="comprehensive"
    ).set(health_status)
    
    performance_degradation_factor.labels(
        component=component,
        metric_type="overall"
    ).set(performance_factor)
    
    if anomaly_score > 0:
        anomaloy_detection_score.labels(
            metric_type="performance",
            detection_algorithm="statistical",
            tenant_id="default"
        ).set(anomaly_score)

def trigger_real_time_alert(
    alert_type: str,
    severity: str,
    component: str,
    tenant_id: str = "default"
):
    """Trigger real-time alert metric."""
    real_time_alerts_total.labels(
        alert_type=alert_type,
        severity=severity,
        component=component,
        tenant_id=tenant_id
    ).inc()

# Initialize system info
reagent_info = Info(
    'reagent_info',
    'ReAgent Sydney system information'
)

reagent_info.info({
    'version': '2.0.0',
    'environment': 'production',
    'stack': 'langgraph_native',
    'agents': 'listing_watcher,suburb_signal,buyer_matchmaker,seller_strategy,off_market_radar,agent_whisperer',
    'data_sources': 'domain,realestate_com_au,corelogic,nsw_lpi',
    'monitoring': 'prometheus_opentelemetry',
    'observability_level': 'enterprise',
    'tracing_enabled': 'true',
    'correlation_tracking': 'enabled',
    'sydney_market_focus': 'true'
})