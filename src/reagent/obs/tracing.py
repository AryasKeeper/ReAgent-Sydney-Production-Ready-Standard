"""
ReAgent Sydney - OpenTelemetry Tracing Integration

Comprehensive distributed tracing for LangGraph workflows, agent execution, 
and external service calls with proper correlation and span management.
"""

import os
import time
import functools
from typing import Dict, Any, Optional, Callable, List, Union
from contextvars import ContextVar
from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.psycopg2 import Psycopg2Instrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.trace import Status, StatusCode
from opentelemetry.semconv.trace import SpanAttributes

from reagent.utils.logging import get_logger

logger = get_logger(__name__)

# Import metrics for integration
try:
    from reagent.obs.metrics import (
        record_agent_coordination,
        record_state_transition,
        update_property_intelligence_metrics,
        record_workflow_performance
    )
except ImportError:
    logger.warning("Metrics integration not available")
    # Create no-op functions
    def record_agent_coordination(*args, **kwargs): pass
    def record_state_transition(*args, **kwargs): pass
    def update_property_intelligence_metrics(*args, **kwargs): pass
    def record_workflow_performance(*args, **kwargs): pass

# Context variables for distributed tracing
trace_id_context: ContextVar[str] = ContextVar('trace_id', default='')
span_id_context: ContextVar[str] = ContextVar('span_id', default='')
request_id_context: ContextVar[str] = ContextVar('request_id', default='')

class ReAgentTracer:
    """ReAgent Sydney distributed tracing manager."""
    
    def __init__(
        self,
        service_name: str = "reagent-sydney",
        service_version: str = "2.0.0",
        environment: str = "production",
        otlp_endpoint: Optional[str] = None,
        console_export: bool = False
    ):
        self.service_name = service_name
        self.service_version = service_version
        self.environment = environment
        self.otlp_endpoint = otlp_endpoint or os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
        self.console_export = console_export
        
        # Initialize tracer provider
        self._setup_tracer_provider()
        
        # Get tracer instance
        self.tracer = trace.get_tracer(
            __name__,
            version=service_version
        )
        
        logger.info(
            "OpenTelemetry tracing initialized",
            service_name=service_name,
            version=service_version,
            environment=environment,
            otlp_endpoint=self.otlp_endpoint
        )
    
    def _setup_tracer_provider(self):
        """Set up OpenTelemetry tracer provider with proper resource attributes."""
        resource = Resource.create({
            "service.name": self.service_name,
            "service.version": self.service_version,
            "deployment.environment": self.environment,
            "service.namespace": "reagent",
            "service.instance.id": str(uuid4()),
        })
        
        tracer_provider = TracerProvider(resource=resource)
        
        # Add span processors
        processors = []
        
        # Console exporter for development
        if self.console_export:
            console_processor = BatchSpanProcessor(ConsoleSpanExporter())
            processors.append(console_processor)
        
        # OTLP exporter for production
        if self.otlp_endpoint:
            otlp_exporter = OTLPSpanExporter(
                endpoint=self.otlp_endpoint,
                headers=self._get_otlp_headers()
            )
            otlp_processor = BatchSpanProcessor(otlp_exporter)
            processors.append(otlp_processor)
        
        # Add all processors
        for processor in processors:
            tracer_provider.add_span_processor(processor)
        
        # Set global tracer provider
        trace.set_tracer_provider(tracer_provider)
    
    def _get_otlp_headers(self) -> Dict[str, str]:
        """Get OTLP headers from environment."""
        headers = {}
        
        # Add authentication if available
        api_key = os.getenv("OTEL_EXPORTER_OTLP_HEADERS_API_KEY")
        if api_key:
            headers["api-key"] = api_key
        
        # Add custom headers
        headers_env = os.getenv("OTEL_EXPORTER_OTLP_HEADERS", "")
        if headers_env:
            for header in headers_env.split(","):
                if "=" in header:
                    key, value = header.split("=", 1)
                    headers[key.strip()] = value.strip()
        
        return headers
    
    def instrument_fastapi(self, app):
        """Instrument FastAPI application."""
        FastAPIInstrumentor.instrument_app(
            app, 
            tracer_provider=trace.get_tracer_provider()
        )
        
    def instrument_external_services(self):
        """Instrument external service clients."""
        # HTTP clients
        HTTPXClientInstrumentor().instrument()
        
        # Redis
        RedisInstrumentor().instrument()
        
        # PostgreSQL
        Psycopg2Instrumentor().instrument()
        SQLAlchemyInstrumentor().instrument()
        
        logger.info("External service instrumentation enabled")

# Global tracer instance
_tracer: Optional[ReAgentTracer] = None

def get_tracer() -> ReAgentTracer:
    """Get global tracer instance."""
    global _tracer
    if _tracer is None:
        _tracer = ReAgentTracer()
    return _tracer

def initialize_tracing(
    service_name: str = "reagent-sydney",
    service_version: str = "2.0.0",
    environment: str = None,
    otlp_endpoint: str = None,
    console_export: bool = False
) -> ReAgentTracer:
    """Initialize distributed tracing."""
    global _tracer
    
    # Get environment from env vars if not provided
    if environment is None:
        environment = os.getenv("ENVIRONMENT", "production")
    
    _tracer = ReAgentTracer(
        service_name=service_name,
        service_version=service_version,
        environment=environment,
        otlp_endpoint=otlp_endpoint,
        console_export=console_export
    )
    
    # Instrument external services
    _tracer.instrument_external_services()
    
    return _tracer

# =================================================================
# TRACING DECORATORS
# =================================================================

def trace_agent_execution(
    agent_name: str,
    operation: str = "execute",
    capture_input: bool = False,
    capture_output: bool = False
):
    """Decorator to trace agent execution with full context."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            
            # Create span with proper naming
            span_name = f"agent.{agent_name}.{operation}"
            
            with tracer.start_as_current_span(span_name) as span:
                # Set span attributes
                span.set_attributes({
                    "agent.name": agent_name,
                    "agent.operation": operation,
                    "request.id": request_id_context.get(''),
                    "tenant.id": kwargs.get('tenant_id', 'default'),
                    "execution.type": "async"
                })
                
                # Capture input if requested
                if capture_input and args:
                    span.set_attribute("agent.input.size", len(str(args[0])))
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    # Record success
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "agent.status": "success",
                        "agent.duration_ms": execution_time * 1000
                    })
                    
                    # Capture output if requested
                    if capture_output and result:
                        span.set_attribute("agent.output.size", len(str(result)))
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    # Record failure
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "agent.status": "failed",
                        "agent.duration_ms": execution_time * 1000,
                        "agent.error.type": type(e).__name__,
                        "agent.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"agent.{agent_name}.{operation}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "agent.name": agent_name,
                    "agent.operation": operation,
                    "request.id": request_id_context.get(''),
                    "execution.type": "sync"
                })
                
                try:
                    start_time = time.time()
                    result = func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "agent.status": "success",
                        "agent.duration_ms": execution_time * 1000
                    })
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "agent.status": "failed",
                        "agent.duration_ms": execution_time * 1000,
                        "agent.error.type": type(e).__name__,
                        "agent.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else sync_wrapper
    return decorator

def trace_langgraph_node(node_name: str, workflow_name: str = "unknown"):
    """Decorator to trace LangGraph node execution."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"langgraph.node.{node_name}"
            
            with tracer.start_as_current_span(span_name) as span:
                # Set LangGraph-specific attributes
                span.set_attributes({
                    "langgraph.node.name": node_name,
                    "langgraph.workflow.name": workflow_name,
                    "langgraph.execution.type": "node",
                    "request.id": request_id_context.get('')
                })
                
                # Extract state information if available
                if args and hasattr(args[0], 'get'):
                    state = args[0]
                    span.set_attributes({
                        "langgraph.state.keys": list(state.keys()) if hasattr(state, 'keys') else [],
                        "langgraph.state.size": len(state) if hasattr(state, '__len__') else 0
                    })
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "langgraph.node.status": "success",
                        "langgraph.node.duration_ms": execution_time * 1000
                    })
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "langgraph.node.status": "failed",
                        "langgraph.node.duration_ms": execution_time * 1000,
                        "langgraph.error.type": type(e).__name__,
                        "langgraph.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def trace_external_api_call(
    api_name: str,
    endpoint: str = "",
    capture_request: bool = False,
    capture_response: bool = False
):
    """Decorator to trace external API calls."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"external_api.{api_name}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "http.client.name": api_name,
                    "http.url": endpoint,
                    "external.api.name": api_name,
                    "external.api.endpoint": endpoint,
                    "request.id": request_id_context.get('')
                })
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "external.api.status": "success",
                        "external.api.duration_ms": execution_time * 1000
                    })
                    
                    # Capture response data if requested
                    if capture_response and result:
                        if hasattr(result, 'status_code'):
                            span.set_attribute("http.status_code", result.status_code)
                        span.set_attribute("external.api.response.size", len(str(result)))
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "external.api.status": "failed",
                        "external.api.duration_ms": execution_time * 1000,
                        "external.api.error.type": type(e).__name__,
                        "external.api.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def trace_database_operation(
    operation: str,
    table: str = "",
    query_type: str = "unknown"
):
    """Decorator to trace database operations."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"db.{operation}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "db.operation": operation,
                    "db.table": table,
                    "db.query.type": query_type,
                    "db.system": "postgresql",
                    "request.id": request_id_context.get('')
                })
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "db.operation.status": "success",
                        "db.operation.duration_ms": execution_time * 1000
                    })
                    
                    # Capture result metadata
                    if hasattr(result, 'rowcount'):
                        span.set_attribute("db.rows_affected", result.rowcount)
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "db.operation.status": "failed",
                        "db.operation.duration_ms": execution_time * 1000,
                        "db.error.type": type(e).__name__,
                        "db.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def trace_vector_operation(
    operation: str,
    collection: str = "",
    vector_dim: int = 0
):
    """Decorator to trace vector database operations."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"vector_db.{operation}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "vector.operation": operation,
                    "vector.collection": collection,
                    "vector.dimension": vector_dim,
                    "vector.system": "weaviate",
                    "request.id": request_id_context.get('')
                })
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "vector.operation.status": "success",
                        "vector.operation.duration_ms": execution_time * 1000
                    })
                    
                    # Capture search results
                    if operation == "search" and result:
                        if hasattr(result, '__len__'):
                            span.set_attribute("vector.search.results_count", len(result))
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "vector.operation.status": "failed",
                        "vector.operation.duration_ms": execution_time * 1000,
                        "vector.error.type": type(e).__name__,
                        "vector.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def trace_llm_call(
    model: str,
    provider: str = "openai",
    operation: str = "completion"
):
    """Decorator to trace LLM API calls."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"llm.{provider}.{operation}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "llm.provider": provider,
                    "llm.model": model,
                    "llm.operation": operation,
                    "request.id": request_id_context.get('')
                })
                
                # Capture token usage if available in kwargs
                if 'max_tokens' in kwargs:
                    span.set_attribute("llm.request.max_tokens", kwargs['max_tokens'])
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "llm.operation.status": "success",
                        "llm.operation.duration_ms": execution_time * 1000
                    })
                    
                    # Capture token usage from response
                    if hasattr(result, 'usage'):
                        usage = result.usage
                        span.set_attributes({
                            "llm.tokens.prompt": usage.prompt_tokens,
                            "llm.tokens.completion": usage.completion_tokens,
                            "llm.tokens.total": usage.total_tokens
                        })
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "llm.operation.status": "failed",
                        "llm.operation.duration_ms": execution_time * 1000,
                        "llm.error.type": type(e).__name__,
                        "llm.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

# =================================================================
# CONTEXT MANAGERS
# =================================================================

class TracedWorkflow:
    """Context manager for tracing entire workflows."""
    
    def __init__(
        self,
        workflow_name: str,
        workflow_type: str = "langgraph",
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.workflow_name = workflow_name
        self.workflow_type = workflow_type
        self.metadata = metadata or {}
        self.span = None
        self.tracer = get_tracer().tracer
    
    def __enter__(self):
        span_name = f"workflow.{self.workflow_name}"
        self.span = self.tracer.start_span(span_name)
        
        # Set workflow attributes
        self.span.set_attributes({
            "workflow.name": self.workflow_name,
            "workflow.type": self.workflow_type,
            "request.id": request_id_context.get('')
        })
        
        # Add custom metadata
        for key, value in self.metadata.items():
            self.span.set_attribute(f"workflow.{key}", str(value))
        
        return self.span
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.span.set_attributes({
                "workflow.status": "failed",
                "workflow.error.type": exc_type.__name__,
                "workflow.error.message": str(exc_val)
            })
            self.span.set_status(Status(StatusCode.ERROR, str(exc_val)))
            self.span.record_exception(exc_val)
        else:
            self.span.set_attributes({
                "workflow.status": "success"
            })
            self.span.set_status(Status(StatusCode.OK))
        
        self.span.end()

# =================================================================
# UTILITY FUNCTIONS
# =================================================================

def set_trace_context(request_id: str = None, user_id: str = None, tenant_id: str = None):
    """Set trace context for correlation."""
    if request_id:
        request_id_context.set(request_id)
    
    # Add context to current span if available
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        if request_id:
            current_span.set_attribute("request.id", request_id)
        if user_id:
            current_span.set_attribute("user.id", user_id)
        if tenant_id:
            current_span.set_attribute("tenant.id", tenant_id)

def add_span_event(name: str, attributes: Optional[Dict[str, Any]] = None):
    """Add event to current span."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        current_span.add_event(name, attributes or {})

def add_span_attribute(key: str, value: Any):
    """Add attribute to current span."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        current_span.set_attribute(key, str(value))

def get_trace_id() -> str:
    """Get current trace ID."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        return format(current_span.get_span_context().trace_id, '032x')
    return ""

def get_span_id() -> str:
    """Get current span ID."""
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        return format(current_span.get_span_context().span_id, '016x')
    return ""

# =================================================================
# ADVANCED WORKFLOW TRACING
# =================================================================

def trace_workflow_execution(
    workflow_name: str,
    workflow_type: str = "langgraph",
    capture_state: bool = True
):
    """Decorator to trace complete workflow execution with state capture."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"workflow.{workflow_name}.execute"
            
            with tracer.start_as_current_span(span_name) as span:
                # Set workflow attributes
                span.set_attributes({
                    "workflow.name": workflow_name,
                    "workflow.type": workflow_type,
                    "workflow.execution.mode": "full",
                    "request.id": request_id_context.get(''),
                    "tenant.id": kwargs.get('tenant_id', 'default')
                })
                
                # Capture input state if requested
                if capture_state and args:
                    try:
                        state = args[0] if hasattr(args[0], 'get') else {}
                        span.set_attributes({
                            "workflow.input.agent_count": len(state.get('agent_outputs', {})),
                            "workflow.input.property_count": len(state.get('property_data', {}).get('properties', [])),
                            "workflow.input.buyer_count": len(state.get('buyer_profiles', [])),
                            "workflow.input.state_size": len(str(state))
                        })
                    except Exception as e:
                        span.set_attribute("workflow.input.capture_error", str(e))
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "workflow.status": "completed",
                        "workflow.duration_ms": execution_time * 1000,
                        "workflow.execution.successful": True
                    })
                    
                    # Capture output state if requested
                    if capture_state and result:
                        try:
                            if hasattr(result, 'get'):
                                span.set_attributes({
                                    "workflow.output.agent_count": len(result.get('agent_outputs', {})),
                                    "workflow.output.final_recommendations": len(result.get('recommendations', [])),
                                    "workflow.output.state_size": len(str(result))
                                })
                        except Exception as e:
                            span.set_attribute("workflow.output.capture_error", str(e))
                    
                    # Record metrics
                    record_workflow_performance(
                        workflow_name=workflow_name,
                        complexity=len(state.get('agent_outputs', {})) if 'state' in locals() else 1,
                        success_rate=1.0
                    )
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "workflow.status": "failed",
                        "workflow.duration_ms": execution_time * 1000,
                        "workflow.execution.successful": False,
                        "workflow.error.type": type(e).__name__,
                        "workflow.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def trace_property_intelligence(
    analysis_type: str,
    suburb: str = "",
    property_type: str = ""
):
    """Decorator to trace property intelligence operations."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"property_intelligence.{analysis_type}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "property.analysis.type": analysis_type,
                    "property.suburb": suburb,
                    "property.type": property_type,
                    "property.market": "sydney",
                    "request.id": request_id_context.get('')
                })
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "property.analysis.status": "completed",
                        "property.analysis.duration_ms": execution_time * 1000
                    })
                    
                    # Capture intelligence results
                    if result and isinstance(result, dict):
                        if 'accuracy_score' in result:
                            span.set_attribute("property.analysis.accuracy", result['accuracy_score'])
                        if 'confidence_level' in result:
                            span.set_attribute("property.analysis.confidence", result['confidence_level'])
                        if 'recommendations_count' in result:
                            span.set_attribute("property.analysis.recommendations", result['recommendations_count'])
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "property.analysis.status": "failed",
                        "property.analysis.duration_ms": execution_time * 1000,
                        "property.analysis.error.type": type(e).__name__,
                        "property.analysis.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def trace_sydney_property_operation(
    operation_type: str,
    suburb: str,
    property_type: str = ""
):
    """Decorator for Sydney-specific property operations."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer().tracer
            span_name = f"sydney.property.{operation_type}"
            
            with tracer.start_as_current_span(span_name) as span:
                span.set_attributes({
                    "sydney.operation.type": operation_type,
                    "sydney.suburb": suburb,
                    "sydney.property.type": property_type,
                    "sydney.market.region": get_sydney_region(suburb),
                    "sydney.market.postcode": get_sydney_postcode(suburb),
                    "request.id": request_id_context.get('')
                })
                
                try:
                    start_time = time.time()
                    result = await func(*args, **kwargs)
                    
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "sydney.operation.status": "completed",
                        "sydney.operation.duration_ms": execution_time * 1000
                    })
                    
                    span.set_status(Status(StatusCode.OK))
                    return result
                    
                except Exception as e:
                    execution_time = time.time() - start_time
                    span.set_attributes({
                        "sydney.operation.status": "failed",
                        "sydney.operation.duration_ms": execution_time * 1000,
                        "sydney.operation.error.type": type(e).__name__,
                        "sydney.operation.error.message": str(e)
                    })
                    
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    span.record_exception(e)
                    raise
        
        return async_wrapper if hasattr(func, '__await__') else func
    return decorator

def get_sydney_region(suburb: str) -> str:
    """Map Sydney suburb to region for tracing context."""
    # Simplified mapping - in production, use comprehensive suburb database
    region_map = {
        'bondi': 'eastern_suburbs',
        'manly': 'northern_beaches', 
        'parramatta': 'western_sydney',
        'chatswood': 'north_shore',
        'newtown': 'inner_west',
        'cronulla': 'sutherland_shire',
        'penrith': 'outer_western_sydney'
    }
    return region_map.get(suburb.lower(), 'unknown')

def get_sydney_postcode(suburb: str) -> str:
    """Map Sydney suburb to postcode for tracing context."""
    # Simplified mapping - in production, use comprehensive suburb database
    postcode_map = {
        'bondi': '2026',
        'manly': '2095',
        'parramatta': '2150',
        'chatswood': '2067',
        'newtown': '2042',
        'cronulla': '2230',
        'penrith': '2750'
    }
    return postcode_map.get(suburb.lower(), '0000')

def get_correlation_headers() -> Dict[str, str]:
    """Get correlation headers for external API calls."""
    headers = {}
    
    trace_id = get_trace_id()
    if trace_id:
        headers['X-Trace-Id'] = trace_id
    
    span_id = get_span_id()
    if span_id:
        headers['X-Span-Id'] = span_id
    
    request_id = request_id_context.get('')
    if request_id:
        headers['X-Request-Id'] = request_id
    
    return headers

def create_correlation_id() -> str:
    """Create a new correlation ID for request tracking."""
    return str(uuid4())

def propagate_correlation_context(
    correlation_id: str,
    workflow_id: str = None,
    tenant_id: str = "default"
):
    """Propagate correlation context through the system."""
    request_id_context.set(correlation_id)
    
    current_span = trace.get_current_span()
    if current_span and current_span.is_recording():
        current_span.set_attributes({
            "correlation.id": correlation_id,
            "correlation.workflow_id": workflow_id or "",
            "correlation.tenant_id": tenant_id,
            "correlation.propagated": True
        })

# Export commonly used tracing utilities
__all__ = [
    'initialize_tracing',
    'get_tracer', 
    'trace_agent_execution',
    'trace_langgraph_node',
    'trace_workflow_execution',
    'trace_property_intelligence',
    'trace_sydney_property_operation',
    'TracedWorkflow',
    'set_trace_context',
    'get_correlation_headers',
    'create_correlation_id',
    'propagate_correlation_context'
]