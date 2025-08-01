"""
ReAgent Sydney - Cost Tracking Models

High-performance cost accounting with TimescaleDB hypertables
for real-time cost governance and tenant attribution.
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Any, Optional, List
from enum import Enum

from sqlalchemy import (
    Column, String, Integer, Decimal as SQLDecimal, DateTime, 
    Text, JSON, Index, ForeignKey, Boolean, BigInteger
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from pydantic import BaseModel, Field

from reagent.data.models.base import BaseEntity


class CostCategory(str, Enum):
    """Cost categories for tracking different expense types."""
    LLM_TOKENS = "llm_tokens"
    EMBEDDINGS = "embeddings" 
    VECTOR_QUERIES = "vector_queries"
    UPSTREAM_API = "upstream_api"
    STORAGE = "storage"
    COMPUTE = "compute"
    CACHE_MISSES = "cache_misses"


class CostRecord(BaseEntity):
    """
    Cost tracking record - TimescaleDB hypertable for high-performance analytics.
    Partitioned by time for optimal query performance.
    """
    __tablename__ = 'cost_records'
    
    # Tenant attribution
    tenant_id = Column(String(255), nullable=False, index=True)
    
    # Cost categorization
    category = Column(String(50), nullable=False, index=True)
    subcategory = Column(String(100), nullable=True)
    
    # Usage metrics
    usage_amount = Column(SQLDecimal(precision=20, scale=6), nullable=False)
    usage_unit = Column(String(50), nullable=False)  # tokens, queries, MB, etc
    
    # Cost calculation
    unit_cost = Column(SQLDecimal(precision=10, scale=8), nullable=False)
    total_cost = Column(SQLDecimal(precision=15, scale=6), nullable=False)
    currency = Column(String(3), default='USD')
    
    # Context and attribution
    operation_id = Column(String(255), nullable=True, index=True)
    workflow_id = Column(String(255), nullable=True, index=True)
    agent_name = Column(String(100), nullable=True, index=True)
    
    # External API attribution
    api_provider = Column(String(100), nullable=True)
    api_endpoint = Column(String(255), nullable=True)
    api_response_size = Column(BigInteger, nullable=True)
    
    # Performance metrics
    execution_time_ms = Column(Integer, nullable=True)
    cache_hit = Column(Boolean, default=False, index=True)
    
    # Metadata
    metadata = Column(JSON, nullable=True)
    tags = Column(JSON, nullable=True)
    
    # Indexes for high-performance queries
    __table_args__ = (
        Index('ix_cost_records_tenant_time', 'tenant_id', 'created_at'),
        Index('ix_cost_records_category_time', 'category', 'created_at'),
        Index('ix_cost_records_workflow', 'workflow_id', 'created_at'),
        Index('ix_cost_records_agent', 'agent_name', 'created_at'),
        Index('ix_cost_records_api_provider', 'api_provider', 'created_at'),
        # Partial index for cache misses - high-cost operations
        Index('ix_cost_records_cache_miss', 'tenant_id', 'created_at', 
              postgresql_where="cache_hit = false"),
    )


class CostBudget(BaseEntity):
    """
    Cost budgets and thresholds for governance and alerting.
    """
    __tablename__ = 'cost_budgets'
    
    tenant_id = Column(String(255), nullable=False, index=True)
    category = Column(String(50), nullable=True)  # None for overall budget
    
    # Budget configuration
    budget_amount = Column(SQLDecimal(precision=15, scale=2), nullable=False)
    currency = Column(String(3), default='USD')
    period_type = Column(String(20), nullable=False)  # daily, weekly, monthly
    
    # Alert thresholds
    warning_threshold = Column(SQLDecimal(precision=5, scale=2), default=Decimal('0.8'))  # 80%
    critical_threshold = Column(SQLDecimal(precision=5, scale=2), default=Decimal('0.95'))  # 95%
    
    # Status tracking
    is_active = Column(Boolean, default=True)
    last_alert_sent = Column(DateTime(timezone=True), nullable=True)
    
    # Metadata
    description = Column(Text, nullable=True)
    created_by = Column(String(255), nullable=True)
    
    __table_args__ = (
        Index('ix_cost_budgets_tenant_category', 'tenant_id', 'category'),
    )


# Pydantic models for API responses

class CostMetrics(BaseModel):
    """Real-time cost metrics for monitoring."""
    
    total_cost: Decimal = Field(description="Total cost in USD")
    cost_by_category: Dict[str, Decimal] = Field(description="Cost breakdown by category")
    cost_by_tenant: Dict[str, Decimal] = Field(description="Cost breakdown by tenant")
    
    # Usage metrics
    total_tokens: int = Field(description="Total LLM tokens consumed")
    total_vector_queries: int = Field(description="Total vector database queries")
    total_api_calls: int = Field(description="Total upstream API calls")
    
    # Performance metrics
    cache_hit_rate: float = Field(description="Cache hit rate percentage")
    avg_execution_time_ms: float = Field(description="Average execution time")
    
    # Time period
    period_start: datetime = Field(description="Period start time")
    period_end: datetime = Field(description="Period end time")


class TenantCostStats(BaseModel):
    """Tenant-specific cost statistics."""
    
    tenant_id: str
    total_cost: Decimal
    
    # Category breakdown
    llm_cost: Decimal = Field(default=Decimal('0'))
    embeddings_cost: Decimal = Field(default=Decimal('0'))
    vector_queries_cost: Decimal = Field(default=Decimal('0'))
    api_cost: Decimal = Field(default=Decimal('0'))
    
    # Usage stats
    total_tokens: int = Field(default=0)
    total_queries: int = Field(default=0)
    total_api_calls: int = Field(default=0)
    
    # Performance stats
    cache_hit_rate: float = Field(default=0.0)
    avg_response_time_ms: float = Field(default=0.0)
    
    # Budget status
    budget_amount: Optional[Decimal] = None
    budget_utilization: Optional[float] = None
    is_over_budget: bool = Field(default=False)


class CostSummary(BaseModel):
    """Comprehensive cost summary for reporting."""
    
    # Overview
    total_cost: Decimal
    total_usage_events: int
    unique_tenants: int
    period_hours: float
    
    # Cost breakdown
    cost_by_category: Dict[str, Decimal]
    cost_by_hour: List[Dict[str, Any]]
    
    # Top consumers
    top_tenants: List[TenantCostStats]
    top_workflows: List[Dict[str, Any]]
    top_agents: List[Dict[str, Any]]
    
    # Performance insights
    cache_effectiveness: Dict[str, float]
    cost_optimization_opportunities: List[Dict[str, Any]]
    
    # Alerts and budget status
    budget_alerts: List[Dict[str, Any]]
    cost_trends: Dict[str, float]
    
    # Metadata
    generated_at: datetime
    report_period: str


class CostAlert(BaseModel):
    """Cost alert model for notifications."""
    
    tenant_id: str
    alert_type: str  # warning, critical, budget_exceeded
    category: Optional[str] = None
    
    current_cost: Decimal
    budget_amount: Optional[Decimal] = None
    threshold_percentage: float
    
    message: str
    recommended_actions: List[str]
    
    created_at: datetime
    alert_id: str