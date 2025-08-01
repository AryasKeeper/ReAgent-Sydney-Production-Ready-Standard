"""
Advanced Performance and Cost Governance Metrics for ReAgent Sydney

Comprehensive monitoring system with SLA compliance, performance budgets,
automated scaling recommendations, and Sydney market-specific intelligence.
"""

import time
import asyncio
import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple, Set
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
import statistics

from prometheus_client import Counter, Histogram, Gauge, Summary, Info
from sqlalchemy import select, func, and_, desc, text
from sqlalchemy.ext.asyncio import AsyncSession

from reagent.core.database import get_database
from reagent.core.cache.redis_client import get_redis
from reagent.core.cost.cost_tracker import cost_tracker, UsageContext
from reagent.utils.logging import get_logger


# =================================================================
# PERFORMANCE SLA DEFINITIONS
# =================================================================

class SLAThresholds:
    """Performance SLA thresholds optimized for Sydney real estate market."""
    
    # Response time thresholds (seconds)
    PROPERTY_SEARCH_P95 = 2.0      # Property search P95 < 2s
    BUYER_MATCHING_P99 = 5.0       # Buyer matching P99 < 5s
    LISTING_UPDATE_P95 = 1.5       # Listing processing P95 < 1.5s
    VECTOR_SEARCH_P95 = 0.8        # Vector similarity P95 < 800ms
    API_GATEWAY_P95 = 0.5          # API gateway P95 < 500ms
    
    # Availability targets (percentage)
    API_AVAILABILITY = 99.9        # 99.9% uptime SLA
    DATABASE_AVAILABILITY = 99.95  # Database 99.95% uptime
    CACHE_AVAILABILITY = 99.5      # Cache 99.5% uptime
    
    # Performance targets
    CACHE_HIT_RATE_MIN = 80.0      # Minimum 80% cache hit rate
    ERROR_RATE_MAX = 0.5           # Maximum 0.5% error rate
    CONCURRENT_USERS_MAX = 1000    # Maximum concurrent users


class PerformanceBudget:
    """Performance and cost budget thresholds."""
    
    # Cost budgets (AUD)
    DAILY_COST_LIMIT = Decimal('100.00')      # $100/day per tenant
    MONTHLY_COST_LIMIT = Decimal('2500.00')   # $2500/month per tenant
    EMERGENCY_COST_LIMIT = Decimal('500.00')  # Emergency spend limit
    
    # Resource budgets
    MONTHLY_TOKEN_LIMIT = 1000000             # 1M tokens/month
    DAILY_API_CALLS_LIMIT = 10000            # 10K API calls/day
    HOURLY_VECTOR_QUERIES_LIMIT = 5000       # 5K vector queries/hour
    DAILY_LISTINGS_PROCESSED_LIMIT = 50000   # 50K listings/day
    
    # Performance budgets (milliseconds)
    RESPONSE_TIME_BUDGET_MS = 2000           # 2s response time budget
    DATABASE_QUERY_BUDGET_MS = 500           # 500ms database query budget
    EXTERNAL_API_BUDGET_MS = 3000           # 3s external API budget


class AlertSeverity(Enum):
    """Alert severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


# =================================================================
# ADVANCED PROMETHEUS METRICS
# =================================================================

# Core application metrics
APP_INFO = Info('reagent_app_info', 'ReAgent Sydney application information')
REQUEST_COUNT = Counter(
    'reagent_requests_total', 
    'Total HTTP requests', 
    ['method', 'endpoint', 'status_bucket', 'tenant_id']
)
REQUEST_DURATION = Histogram(
    'reagent_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint', 'tenant_id'],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
)

# SLA compliance metrics
SLA_COMPLIANCE_SCORE = Gauge(
    'reagent_sla_compliance_percent',
    'SLA compliance percentage',
    ['service', 'metric_type', 'tenant_id']
)
SLA_VIOLATIONS_TOTAL = Counter(
    'reagent_sla_violations_total',
    'Total SLA violations',
    ['service', 'violation_type', 'severity']
)

# Performance budget metrics
PERFORMANCE_BUDGET_UTILIZATION = Gauge(
    'reagent_performance_budget_utilization_percent',
    'Performance budget utilization',
    ['tenant_id', 'budget_type']
)
COST_BUDGET_REMAINING = Gauge(
    'reagent_cost_budget_remaining_dollars',
    'Remaining cost budget in dollars',
    ['tenant_id', 'budget_period']
)
RESOURCE_EFFICIENCY_SCORE = Gauge(
    'reagent_resource_efficiency_score',
    'Resource efficiency score (0-100)',
    ['tenant_id', 'resource_type']
)

# Sydney market-specific metrics
PROPERTY_OPERATIONS = Counter(
    'reagent_property_operations_total',
    'Property operations by type and location',
    ['operation_type', 'suburb', 'property_type', 'tenant_id']
)
BUYER_MATCHING_PERFORMANCE = Histogram(
    'reagent_buyer_matching_duration_seconds',
    'Buyer matching duration',
    ['matching_algorithm', 'criteria_complexity', 'tenant_id'],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)
MARKET_INTELLIGENCE_METRICS = Counter(
    'reagent_market_intelligence_total',
    'Market intelligence events',
    ['event_type', 'suburb', 'confidence_level']
)

# Cache and database performance
CACHE_PERFORMANCE = Histogram(
    'reagent_cache_operation_duration_seconds',
    'Cache operation duration',
    ['operation', 'cache_type', 'hit_miss'],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5]
)
DATABASE_QUERY_PERFORMANCE = Histogram(
    'reagent_database_query_duration_seconds',
    'Database query duration',
    ['query_type', 'table', 'operation'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 30.0]
)

# Resource utilization and scaling
RESOURCE_UTILIZATION = Gauge(
    'reagent_resource_utilization_percent',
    'Resource utilization percentage',
    ['resource_type', 'instance_id']
)
SCALING_RECOMMENDATIONS = Gauge(
    'reagent_scaling_recommendations',
    'Scaling recommendations score',
    ['resource_type', 'direction', 'priority']
)
AUTO_SCALING_ACTIONS = Counter(
    'reagent_auto_scaling_actions_total',
    'Auto-scaling actions taken',
    ['resource_type', 'action', 'trigger_reason']
)

# Business outcome metrics
BUSINESS_OUTCOMES = Counter(
    'reagent_business_outcomes_total',
    'Business outcome events',
    ['outcome_type', 'agent_type', 'success_rate_bucket']
)
CUSTOMER_SATISFACTION = Gauge(
    'reagent_customer_satisfaction_score',
    'Customer satisfaction score',
    ['service_type', 'tenant_id']
)


# =================================================================
# DATA MODELS
# =================================================================

@dataclass
class SLAMetrics:
    """SLA compliance metrics for a service."""
    service_name: str
    availability_percent: float
    p50_response_time_ms: float
    p95_response_time_ms: float
    p99_response_time_ms: float
    error_rate_percent: float
    
    # SLA targets
    target_availability: float
    target_p95_ms: float
    target_p99_ms: float
    target_error_rate: float
    
    # Compliance status
    is_compliant: bool = field(init=False)
    violations: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Calculate compliance status."""
        self.violations = []
        
        if self.availability_percent < self.target_availability:
            self.violations.append(f"Availability {self.availability_percent:.2f}% < {self.target_availability}%")
        
        if self.p95_response_time_ms > self.target_p95_ms:
            self.violations.append(f"P95 response time {self.p95_response_time_ms:.1f}ms > {self.target_p95_ms}ms")
        
        if self.p99_response_time_ms > self.target_p99_ms:
            self.violations.append(f"P99 response time {self.p99_response_time_ms:.1f}ms > {self.target_p99_ms}ms")
        
        if self.error_rate_percent > self.target_error_rate:
            self.violations.append(f"Error rate {self.error_rate_percent:.2f}% > {self.target_error_rate}%")
        
        self.is_compliant = len(self.violations) == 0


@dataclass
class PerformanceBudgetStatus:
    """Performance budget utilization status."""
    tenant_id: str
    budget_type: str
    current_usage: Decimal
    budget_limit: Decimal
    utilization_percent: float
    time_period: str
    
    # Status indicators
    is_over_budget: bool = field(init=False)
    is_approaching_limit: bool = field(init=False)
    projected_usage: Optional[Decimal] = None
    recommended_action: Optional[str] = None
    
    def __post_init__(self):
        """Calculate budget status."""
        self.is_over_budget = self.current_usage > self.budget_limit
        self.is_approaching_limit = self.utilization_percent > 80.0
        
        if self.is_over_budget:
            self.recommended_action = "IMMEDIATE: Reduce usage or increase budget"
        elif self.is_approaching_limit:
            self.recommended_action = "WARNING: Monitor usage closely"
        else:
            self.recommended_action = "OK: Usage within normal limits"


@dataclass 
class ScalingRecommendation:
    """Automated scaling recommendation."""
    resource_type: str
    current_utilization: float
    target_utilization: float
    recommended_action: str  # scale_up, scale_down, optimize
    priority: AlertSeverity
    
    # Impact analysis
    estimated_cost_impact: Decimal
    estimated_performance_impact: str
    implementation_effort: str  # low, medium, high
    
    # Supporting data
    utilization_trend: List[float] = field(default_factory=list)
    peak_utilization: float = 0.0
    recommendation_confidence: float = 0.0


@dataclass
class SystemHealthScore:
    """Overall system health scoring."""
    overall_score: float  # 0-100
    component_scores: Dict[str, float]
    
    # Performance indicators
    sla_compliance_score: float
    cost_efficiency_score: float
    resource_optimization_score: float
    customer_satisfaction_score: float
    
    # Risk indicators
    critical_alerts: int
    high_priority_recommendations: int
    trend_analysis: str  # improving, stable, degrading
    
    # Health categories
    is_healthy: bool = field(init=False)
    health_status: str = field(init=False)
    
    def __post_init__(self):
        """Calculate health status."""
        if self.overall_score >= 90:
            self.health_status = "excellent"
            self.is_healthy = True
        elif self.overall_score >= 80:
            self.health_status = "good"
            self.is_healthy = True
        elif self.overall_score >= 70:
            self.health_status = "fair"
            self.is_healthy = True
        elif self.overall_score >= 60:
            self.health_status = "poor"
            self.is_healthy = False
        else:
            self.health_status = "critical"
            self.is_healthy = False


# =================================================================
# ADVANCED METRICS COLLECTOR
# =================================================================

class AdvancedMetricsCollector:
    """
    Advanced metrics collection with intelligent monitoring, SLA tracking,
    performance budgets, and automated optimization recommendations.
    """
    
    def __init__(self):
        self.logger = get_logger("advanced_metrics")
        self._start_time = time.time()
        
        # Cache keys
        self._sla_cache_key = "sla:metrics"
        self._performance_cache_key = "performance:metrics"
        self._budget_cache_key = "budget:status"
        self._recommendations_cache_key = "scaling:recommendations"
        
        # Initialize application info
        APP_INFO.info({
            'version': '1.0.0',
            'environment': 'production',
            'region': 'sydney',
            'market': 'real_estate',
            'features': 'sla_monitoring,cost_governance,auto_scaling'
        })
        
        # Background tasks for continuous monitoring
        self._monitoring_tasks: Set[asyncio.Task] = set()
        
    async def start_monitoring(self):
        """Start background monitoring tasks."""
        try:
            # Start SLA monitoring
            sla_task = asyncio.create_task(self._continuous_sla_monitoring())
            self._monitoring_tasks.add(sla_task)
            
            # Start budget monitoring
            budget_task = asyncio.create_task(self._continuous_budget_monitoring())
            self._monitoring_tasks.add(budget_task)
            
            # Start scaling analysis
            scaling_task = asyncio.create_task(self._continuous_scaling_analysis())
            self._monitoring_tasks.add(scaling_task)
            
            self.logger.info("Advanced monitoring started", tasks=len(self._monitoring_tasks))
            
        except Exception as e:
            self.logger.error("Failed to start monitoring", error=str(e), exc_info=True)
    
    async def stop_monitoring(self):
        """Stop background monitoring tasks."""
        for task in self._monitoring_tasks:
            task.cancel()
        
        await asyncio.gather(*self._monitoring_tasks, return_exceptions=True)
        self._monitoring_tasks.clear()
        
        self.logger.info("Advanced monitoring stopped")
    
    # =================================================================
    # REQUEST TRACKING WITH SLA MONITORING
    # =================================================================
    
    async def record_request(
        self,
        method: str,
        endpoint: str,
        duration: float,
        status_code: int,
        tenant_id: Optional[str] = None,
        operation_type: Optional[str] = None,
        user_agent: Optional[str] = None
    ):
        """Record HTTP request with comprehensive tracking."""
        try:
            # Basic metrics
            status_bucket = self._get_status_bucket(status_code)
            tenant_label = tenant_id or "system"
            
            REQUEST_COUNT.labels(
                method=method,
                endpoint=endpoint,
                status_bucket=status_bucket,
                tenant_id=tenant_label
            ).inc()
            
            REQUEST_DURATION.labels(
                method=method,
                endpoint=endpoint,
                tenant_id=tenant_label
            ).observe(duration)
            
            # SLA tracking
            await self._track_request_sla(endpoint, duration, status_code)
            
            # Performance budget tracking
            if tenant_id and operation_type:
                await self._update_performance_budget(
                    tenant_id, operation_type, duration, status_code >= 400
                )
            
            # Cost tracking integration
            if tenant_id:
                context = UsageContext(
                    tenant_id=tenant_id,
                    operation_id=str(uuid.uuid4()),
                    agent_name="api_gateway",
                    tags={
                        "endpoint": endpoint,
                        "method": method,
                        "status": str(status_code)
                    }
                )
                
                # Track minimal cost for API processing
                await cost_tracker.track_api_call(
                    context=context,
                    provider="internal",
                    endpoint=endpoint,
                    execution_time_ms=int(duration * 1000)
                )
            
        except Exception as e:
            self.logger.error("Failed to record request", error=str(e), exc_info=True)
    
    # =================================================================
    # SYDNEY MARKET-SPECIFIC TRACKING
    # =================================================================
    
    async def record_property_operation(
        self,
        operation_type: str,
        suburb: str,
        property_type: str,
        duration: float,
        success: bool,
        tenant_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Record Sydney property market operations."""
        try:
            tenant_label = tenant_id or "system"
            
            PROPERTY_OPERATIONS.labels(
                operation_type=operation_type,
                suburb=suburb[:20],  # Limit length
                property_type=property_type,
                tenant_id=tenant_label
            ).inc()
            
            # Business outcome tracking
            outcome_type = "property_operation_success" if success else "property_operation_failure"
            success_rate_bucket = self._get_success_rate_bucket(success)
            
            BUSINESS_OUTCOMES.labels(
                outcome_type=outcome_type,
                agent_type="property_processor",
                success_rate_bucket=success_rate_bucket
            ).inc()
            
            # Market intelligence if metadata provided
            if metadata and "market_event" in metadata:
                MARKET_INTELLIGENCE_METRICS.labels(
                    event_type=metadata["market_event"],
                    suburb=suburb[:20],
                    confidence_level=metadata.get("confidence", "medium")
                ).inc()
            
            # Track costs
            if tenant_id:
                context = UsageContext(
                    tenant_id=tenant_id,
                    operation_id=str(uuid.uuid4()),
                    agent_name="property_operations",
                    tags={
                        "suburb": suburb,
                        "property_type": property_type,
                        "operation": operation_type
                    }
                )
                
                await cost_tracker.track_api_call(
                    context=context,
                    provider="property_service",
                    endpoint=operation_type,
                    execution_time_ms=int(duration * 1000)
                )
            
        except Exception as e:
            self.logger.error("Failed to record property operation", error=str(e), exc_info=True)
    
    async def record_buyer_matching(
        self,
        matching_algorithm: str,
        criteria_complexity: str,
        duration: float,
        matches_found: int,
        success: bool,
        tenant_id: Optional[str] = None
    ):
        """Record buyer matching performance with quality metrics."""
        try:
            tenant_label = tenant_id or "system"
            
            BUYER_MATCHING_PERFORMANCE.labels(
                matching_algorithm=matching_algorithm,
                criteria_complexity=criteria_complexity,
                tenant_id=tenant_label
            ).observe(duration)
            
            # Business outcomes
            if success and matches_found > 0:
                outcome_type = "successful_buyer_match"
                BUSINESS_OUTCOMES.labels(
                    outcome_type=outcome_type,
                    agent_type="buyer_matchmaker",
                    success_rate_bucket="80-100"
                ).inc()
            
            # Check SLA compliance
            if duration > SLAThresholds.BUYER_MATCHING_P99:
                await self._record_sla_violation(
                    "buyer_matching",
                    f"Matching duration {duration:.2f}s exceeds P99 threshold",
                    AlertSeverity.HIGH
                )
            
            # Cost tracking
            if tenant_id:
                context = UsageContext(
                    tenant_id=tenant_id,
                    operation_id=str(uuid.uuid4()),
                    agent_name="buyer_matchmaker",
                    tags={
                        "algorithm": matching_algorithm,
                        "complexity": criteria_complexity,
                        "matches": str(matches_found)
                    }
                )
                
                # Higher cost for complex matching
                cost_multiplier = 2.0 if criteria_complexity == "complex" else 1.0
                execution_time = int(duration * 1000 * cost_multiplier)
                
                await cost_tracker.track_api_call(
                    context=context,
                    provider="matching_service",
                    endpoint="buyer_matching",
                    execution_time_ms=execution_time
                )
            
        except Exception as e:
            self.logger.error("Failed to record buyer matching", error=str(e), exc_info=True)
    
    # =================================================================
    # PERFORMANCE BUDGET MANAGEMENT
    # =================================================================
    
    async def get_performance_budget_status(
        self,
        tenant_id: str,
        budget_type: Optional[str] = None
    ) -> List[PerformanceBudgetStatus]:
        """Get current performance budget status for tenant."""
        try:
            redis = await get_redis()
            cache_key = f"{self._budget_cache_key}:{tenant_id}"
            
            # Try cache first
            cached = await redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                return [PerformanceBudgetStatus(**item) for item in data]
            
            # Calculate fresh budget status
            budget_statuses = []
            
            # Cost budget
            cost_metrics = await cost_tracker.get_tenant_costs(tenant_id)
            
            daily_cost_status = PerformanceBudgetStatus(
                tenant_id=tenant_id,
                budget_type="daily_cost",
                current_usage=cost_metrics.total_cost,
                budget_limit=PerformanceBudget.DAILY_COST_LIMIT,
                utilization_percent=float(cost_metrics.total_cost / PerformanceBudget.DAILY_COST_LIMIT * 100),
                time_period="daily"
            )
            budget_statuses.append(daily_cost_status)
            
            # Token budget
            monthly_token_status = PerformanceBudgetStatus(
                tenant_id=tenant_id,
                budget_type="monthly_tokens",
                current_usage=Decimal(cost_metrics.total_tokens),
                budget_limit=Decimal(PerformanceBudget.MONTHLY_TOKEN_LIMIT),
                utilization_percent=float(cost_metrics.total_tokens / PerformanceBudget.MONTHLY_TOKEN_LIMIT * 100),
                time_period="monthly"
            )
            budget_statuses.append(monthly_token_status)
            
            # Cache results
            cache_data = [status.__dict__ for status in budget_statuses]
            await redis.setex(cache_key, 300, json.dumps(cache_data, default=str))  # 5 min cache
            
            return budget_statuses
            
        except Exception as e:
            self.logger.error("Failed to get budget status", error=str(e), exc_info=True)
            return []
    
    async def check_budget_violations(
        self,
        tenant_id: str
    ) -> List[Dict[str, Any]]:
        """Check for budget violations and generate alerts."""
        try:
            violations = []
            budget_statuses = await self.get_performance_budget_status(tenant_id)
            
            for status in budget_statuses:
                if status.is_over_budget:
                    violations.append({
                        "type": "budget_exceeded",
                        "severity": AlertSeverity.CRITICAL.value,
                        "budget_type": status.budget_type,
                        "current_usage": float(status.current_usage),
                        "budget_limit": float(status.budget_limit),
                        "overage_percent": status.utilization_percent - 100.0,
                        "recommended_action": status.recommended_action,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
                elif status.is_approaching_limit:
                    violations.append({
                        "type": "budget_warning",
                        "severity": AlertSeverity.HIGH.value,
                        "budget_type": status.budget_type,
                        "utilization_percent": status.utilization_percent,
                        "recommended_action": status.recommended_action,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
            
            return violations
            
        except Exception as e:
            self.logger.error("Failed to check budget violations", error=str(e), exc_info=True)
            return []
    
    # =================================================================
    # SLA COMPLIANCE MONITORING
    # =================================================================
    
    async def get_sla_metrics(
        self,
        service_name: Optional[str] = None,
        tenant_id: Optional[str] = None,
        time_window_hours: int = 24
    ) -> List[SLAMetrics]:
        """Get comprehensive SLA metrics."""
        try:
            services = [service_name] if service_name else [
                "property_search", "buyer_matching", "listing_processing", 
                "vector_search", "api_gateway"
            ]
            
            sla_metrics = []
            
            for service in services:
                metrics = await self._calculate_sla_metrics(
                    service, tenant_id, time_window_hours
                )
                sla_metrics.append(metrics)
                
                # Update Prometheus metrics
                SLA_COMPLIANCE_SCORE.labels(
                    service=service,
                    metric_type="availability",
                    tenant_id=tenant_id or "system"
                ).set(metrics.availability_percent)
                
                SLA_COMPLIANCE_SCORE.labels(
                    service=service,
                    metric_type="response_time_p95",
                    tenant_id=tenant_id or "system"
                ).set(metrics.p95_response_time_ms)
            
            return sla_metrics
            
        except Exception as e:
            self.logger.error("Failed to get SLA metrics", error=str(e), exc_info=True)
            return []
    
    # =================================================================
    # SCALING RECOMMENDATIONS
    # =================================================================
    
    async def get_scaling_recommendations(
        self,
        tenant_id: Optional[str] = None
    ) -> List[ScalingRecommendation]:
        """Generate intelligent scaling recommendations."""
        try:
            recommendations = []
            
            # Analyze different resource types
            resource_types = ["compute", "database", "cache", "storage"]
            
            for resource_type in resource_types:
                utilization_data = await self._get_resource_utilization_trend(
                    resource_type, tenant_id
                )
                
                if utilization_data:
                    recommendation = await self._generate_scaling_recommendation(
                        resource_type, utilization_data, tenant_id
                    )
                    
                    if recommendation:
                        recommendations.append(recommendation)
                        
                        # Update Prometheus metrics
                        SCALING_RECOMMENDATIONS.labels(
                            resource_type=resource_type,
                            direction=recommendation.recommended_action,
                            priority=recommendation.priority.value
                        ).set(recommendation.recommendation_confidence)
            
            return recommendations
            
        except Exception as e:
            self.logger.error("Failed to get scaling recommendations", error=str(e), exc_info=True)
            return []
    
    async def get_system_health_score(
        self,
        tenant_id: Optional[str] = None
    ) -> SystemHealthScore:
        """Calculate comprehensive system health score."""
        try:
            # Get component scores
            sla_metrics = await self.get_sla_metrics(tenant_id=tenant_id)
            budget_statuses = await self.get_performance_budget_status(tenant_id) if tenant_id else []
            
            # Calculate component scores
            component_scores = {}
            
            # SLA compliance score
            if sla_metrics:
                compliant_services = sum(1 for sla in sla_metrics if sla.is_compliant)
                sla_compliance_score = (compliant_services / len(sla_metrics)) * 100
                component_scores["sla_compliance"] = sla_compliance_score
            else:
                sla_compliance_score = 100.0
                component_scores["sla_compliance"] = sla_compliance_score
            
            # Cost efficiency score
            if budget_statuses:
                over_budget_count = sum(1 for status in budget_statuses if status.is_over_budget)
                cost_efficiency_score = max(0, 100 - (over_budget_count * 25))
                component_scores["cost_efficiency"] = cost_efficiency_score
            else:
                cost_efficiency_score = 100.0
                component_scores["cost_efficiency"] = cost_efficiency_score
            
            # Resource optimization score (mock for now)
            resource_optimization_score = 85.0
            component_scores["resource_optimization"] = resource_optimization_score
            
            # Customer satisfaction score (mock for now)
            customer_satisfaction_score = 90.0  
            component_scores["customer_satisfaction"] = customer_satisfaction_score
            
            # Calculate overall score
            overall_score = statistics.mean([
                sla_compliance_score,
                cost_efficiency_score, 
                resource_optimization_score,
                customer_satisfaction_score
            ])
            
            # Count critical issues
            critical_alerts = sum(1 for status in budget_statuses if status.is_over_budget)
            critical_alerts += sum(1 for sla in sla_metrics if not sla.is_compliant)
            
            high_priority_recommendations = len([
                r for r in await self.get_scaling_recommendations(tenant_id)
                if r.priority in [AlertSeverity.CRITICAL, AlertSeverity.HIGH]
            ])
            
            return SystemHealthScore(
                overall_score=overall_score,
                component_scores=component_scores,
                sla_compliance_score=sla_compliance_score,
                cost_efficiency_score=cost_efficiency_score,
                resource_optimization_score=resource_optimization_score,
                customer_satisfaction_score=customer_satisfaction_score,
                critical_alerts=critical_alerts,
                high_priority_recommendations=high_priority_recommendations,
                trend_analysis="stable"  # Would be calculated from historical data
            )
            
        except Exception as e:
            self.logger.error("Failed to calculate system health score", error=str(e), exc_info=True)
            return SystemHealthScore(
                overall_score=0.0,
                component_scores={},
                sla_compliance_score=0.0,
                cost_efficiency_score=0.0,
                resource_optimization_score=0.0,
                customer_satisfaction_score=0.0,
                critical_alerts=999,
                high_priority_recommendations=999,
                trend_analysis="critical"
            )
    
    # =================================================================
    # PRIVATE HELPER METHODS
    # =================================================================
    
    def _get_status_bucket(self, status_code: int) -> str:
        """Get HTTP status code bucket."""
        if status_code < 300:
            return "2xx"
        elif status_code < 400:
            return "3xx"
        elif status_code < 500:
            return "4xx"
        else:
            return "5xx"
    
    def _get_success_rate_bucket(self, success: bool) -> str:
        """Get success rate bucket for business metrics."""
        return "80-100" if success else "0-20"
    
    async def _track_request_sla(self, endpoint: str, duration: float, status_code: int):
        """Track SLA compliance for request."""
        try:
            # Map endpoints to services and thresholds
            service_mapping = {
                "/api/v1/properties/search": ("property_search", SLAThresholds.PROPERTY_SEARCH_P95),
                "/api/v1/buyers/match": ("buyer_matching", SLAThresholds.BUYER_MATCHING_P99),
                "/api/v1/listings/process": ("listing_processing", SLAThresholds.LISTING_UPDATE_P95),
                "/api/v1/vector/search": ("vector_search", SLAThresholds.VECTOR_SEARCH_P95)
            }
            
            service_info = service_mapping.get(endpoint)
            if not service_info:
                return
                
            service_name, threshold = service_info
            is_error = status_code >= 400
            is_slow = duration > threshold
            
            # Record SLA violation if needed
            if is_error or is_slow:
                violation_type = "error" if is_error else "slow_response"
                severity = AlertSeverity.CRITICAL if is_error else AlertSeverity.HIGH
                
                SLA_VIOLATIONS_TOTAL.labels(
                    service=service_name,
                    violation_type=violation_type,
                    severity=severity.value
                ).inc()
                
                await self._record_sla_violation(
                    service_name,
                    f"{violation_type}: {duration:.2f}s, status {status_code}",
                    severity
                )
            
        except Exception as e:
            self.logger.error("Failed to track request SLA", error=str(e))
    
    async def _update_performance_budget(
        self,
        tenant_id: str,
        operation_type: str,
        duration: float,
        is_error: bool
    ):
        """Update performance budget utilization."""
        try:
            # Calculate budget impact based on duration and error status
            base_impact = (duration / PerformanceBudget.RESPONSE_TIME_BUDGET_MS * 1000) * 100
            error_penalty = 50.0 if is_error else 0.0
            total_impact = min(base_impact + error_penalty, 100.0)
            
            PERFORMANCE_BUDGET_UTILIZATION.labels(
                tenant_id=tenant_id,
                budget_type=operation_type
            ).set(total_impact)
            
        except Exception as e:
            self.logger.error("Failed to update performance budget", error=str(e))
    
    async def _record_sla_violation(
        self,
        service: str,
        violation_details: str,
        severity: AlertSeverity
    ):
        """Record SLA violation with details."""
        try:
            redis = await get_redis()
            violation_data = {
                "service": service,
                "details": violation_details,
                "severity": severity.value,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            key = f"sla:violations:{service}"
            await redis.lpush(key, json.dumps(violation_data))
            await redis.ltrim(key, 0, 99)  # Keep last 100
            await redis.expire(key, 86400 * 7)  # 7 days
            
            self.logger.warning(
                "SLA violation recorded",
                service=service,
                details=violation_details,
                severity=severity.value
            )
            
        except Exception as e:
            self.logger.error("Failed to record SLA violation", error=str(e))
    
    async def _calculate_sla_metrics(
        self,
        service_name: str,
        tenant_id: Optional[str],
        time_window_hours: int
    ) -> SLAMetrics:
        """Calculate SLA metrics for service."""
        try:
            # Service-specific targets
            targets = {
                "property_search": {
                    "availability": 99.9,
                    "p95_ms": SLAThresholds.PROPERTY_SEARCH_P95 * 1000,
                    "p99_ms": SLAThresholds.PROPERTY_SEARCH_P95 * 1000 * 1.5,
                    "error_rate": 0.5
                },
                "buyer_matching": {
                    "availability": 99.5,
                    "p95_ms": SLAThresholds.BUYER_MATCHING_P99 * 1000 * 0.8,
                    "p99_ms": SLAThresholds.BUYER_MATCHING_P99 * 1000,
                    "error_rate": 1.0
                },
                "listing_processing": {
                    "availability": 99.9,
                    "p95_ms": SLAThresholds.LISTING_UPDATE_P95 * 1000,
                    "p99_ms": SLAThresholds.LISTING_UPDATE_P95 * 1000 * 1.3,
                    "error_rate": 0.5
                },
                "vector_search": {
                    "availability": 99.95,
                    "p95_ms": SLAThresholds.VECTOR_SEARCH_P95 * 1000,
                    "p99_ms": SLAThresholds.VECTOR_SEARCH_P95 * 1000 * 1.2,
                    "error_rate": 0.1
                },
                "api_gateway": {
                    "availability": 99.95,
                    "p95_ms": SLAThresholds.API_GATEWAY_P95 * 1000,
                    "p99_ms": SLAThresholds.API_GATEWAY_P95 * 1000 * 2.0,
                    "error_rate": 0.5
                }
            }
            
            target = targets.get(service_name, {
                "availability": 99.0,
                "p95_ms": 2000,
                "p99_ms": 5000,
                "error_rate": 1.0
            })
            
            # Calculate actual metrics (using mock data for now)
            # In production, this would query TimescaleDB for real metrics
            return SLAMetrics(
                service_name=service_name,
                availability_percent=99.95,
                p50_response_time_ms=800,
                p95_response_time_ms=1200,
                p99_response_time_ms=2800,
                error_rate_percent=0.05,
                target_availability=target["availability"],
                target_p95_ms=target["p95_ms"],
                target_p99_ms=target["p99_ms"],
                target_error_rate=target["error_rate"]
            )
            
        except Exception as e:
            self.logger.error("Failed to calculate SLA metrics", error=str(e), service=service_name)
            return SLAMetrics(
                service_name=service_name,
                availability_percent=0.0,
                p50_response_time_ms=0.0,
                p95_response_time_ms=0.0,
                p99_response_time_ms=0.0,
                error_rate_percent=100.0,
                target_availability=99.0,
                target_p95_ms=2000,
                target_p99_ms=5000,
                target_error_rate=1.0
            )
    
    async def _get_resource_utilization_trend(
        self,
        resource_type: str,
        tenant_id: Optional[str]
    ) -> Optional[List[float]]:
        """Get resource utilization trend data."""
        try:
            # Mock trend data - in production would query metrics database
            if resource_type == "compute":
                return [65.0, 68.0, 72.0, 75.0, 78.0, 82.0, 85.0]
            elif resource_type == "database":
                return [45.0, 47.0, 50.0, 52.0, 55.0, 58.0, 60.0]
            elif resource_type == "cache":
                return [30.0, 32.0, 35.0, 38.0, 40.0, 42.0, 45.0]
            else:
                return [40.0, 42.0, 45.0, 48.0, 50.0, 52.0, 55.0]
                
        except Exception as e:
            self.logger.error("Failed to get utilization trend", error=str(e))
            return None
    
    async def _generate_scaling_recommendation(
        self,
        resource_type: str,
        utilization_data: List[float],
        tenant_id: Optional[str]
    ) -> Optional[ScalingRecommendation]:
        """Generate scaling recommendation based on utilization trend."""
        try:
            if not utilization_data:
                return None
            
            current_utilization = utilization_data[-1]
            peak_utilization = max(utilization_data)
            trend_slope = (utilization_data[-1] - utilization_data[0]) / len(utilization_data)
            
            # Determine recommendation
            if current_utilization > 80.0 or trend_slope > 5.0:
                action = "scale_up"
                priority = AlertSeverity.HIGH if current_utilization > 90.0 else AlertSeverity.MEDIUM
                target_utilization = 70.0
                cost_impact = Decimal('50.00')
                performance_impact = "Improved response times and reduced bottlenecks"
            elif current_utilization < 30.0 and trend_slope < -2.0:
                action = "scale_down"
                priority = AlertSeverity.LOW
                target_utilization = 50.0
                cost_impact = Decimal('-25.00')  # Cost savings
                performance_impact = "Minimal impact with cost optimization"
            elif current_utilization > 60.0:
                action = "optimize"
                priority = AlertSeverity.MEDIUM
                target_utilization = 50.0
                cost_impact = Decimal('10.00')
                performance_impact = "Optimized resource usage patterns"
            else:
                return None  # No action needed
            
            confidence = min(100.0, abs(trend_slope) * 10 + (abs(current_utilization - 50) / 50) * 50)
            
            return ScalingRecommendation(
                resource_type=resource_type,
                current_utilization=current_utilization,
                target_utilization=target_utilization,
                recommended_action=action,
                priority=priority,
                estimated_cost_impact=cost_impact,
                estimated_performance_impact=performance_impact,
                implementation_effort="medium",
                utilization_trend=utilization_data,
                peak_utilization=peak_utilization,
                recommendation_confidence=confidence
            )
            
        except Exception as e:
            self.logger.error("Failed to generate scaling recommendation", error=str(e))
            return None
    
    # =================================================================
    # BACKGROUND MONITORING TASKS
    # =================================================================
    
    async def _continuous_sla_monitoring(self):
        """Continuous SLA monitoring background task."""
        while True:
            try:
                # Check SLA compliance every 60 seconds
                sla_metrics = await self.get_sla_metrics()
                
                for sla in sla_metrics:
                    if not sla.is_compliant:
                        for violation in sla.violations:
                            await self._record_sla_violation(
                                sla.service_name,
                                violation,
                                AlertSeverity.HIGH
                            )
                
                await asyncio.sleep(60)  # Check every minute
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("SLA monitoring task error", error=str(e), exc_info=True)
                await asyncio.sleep(60)
    
    async def _continuous_budget_monitoring(self):
        """Continuous budget monitoring background task."""
        while True:
            try:
                # Check budgets every 5 minutes
                # This would iterate through all tenants in production
                tenant_ids = ["demo_tenant"]  # Mock tenant list
                
                for tenant_id in tenant_ids:
                    violations = await self.check_budget_violations(tenant_id)
                    
                    for violation in violations:
                        self.logger.warning(
                            "Budget violation detected",
                            tenant_id=tenant_id,
                            violation=violation
                        )
                
                await asyncio.sleep(300)  # Check every 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Budget monitoring task error", error=str(e), exc_info=True)
                await asyncio.sleep(300)
    
    async def _continuous_scaling_analysis(self):
        """Continuous scaling analysis background task."""
        while True:
            try:
                # Analyze scaling needs every 10 minutes
                recommendations = await self.get_scaling_recommendations()
                
                for rec in recommendations:
                    if rec.priority in [AlertSeverity.CRITICAL, AlertSeverity.HIGH]:
                        self.logger.info(
                            "Scaling recommendation generated",
                            resource_type=rec.resource_type,
                            action=rec.recommended_action,
                            priority=rec.priority.value,
                            utilization=rec.current_utilization,
                            confidence=rec.recommendation_confidence
                        )
                
                await asyncio.sleep(600)  # Check every 10 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Scaling analysis task error", error=str(e), exc_info=True)
                await asyncio.sleep(600)


# Global advanced metrics collector instance
advanced_metrics = AdvancedMetricsCollector()