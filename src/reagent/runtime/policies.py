"""
Automated Scaling Policies and Resource Optimization for ReAgent Sydney

Intelligent resource management with predictive scaling, cost optimization,
and Sydney real estate market workload awareness.
"""

import asyncio
import time
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple, Set
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
import statistics
import uuid

from reagent.core.cache.redis_client import get_redis
from reagent.core.database import get_database
from reagent.core.cost.cost_tracker import cost_tracker
from reagent.utils.logging import get_logger
from reagent.utils.monitoring.advanced_metrics import (
    advanced_metrics, ScalingRecommendation, AlertSeverity, 
    PerformanceBudget, SLAThresholds
)


# =================================================================
# SCALING POLICY CONFIGURATION
# =================================================================

class ScalingTrigger(Enum):
    """Scaling trigger types."""
    CPU_UTILIZATION = "cpu_utilization"
    MEMORY_UTILIZATION = "memory_utilization"
    REQUEST_RATE = "request_rate"
    RESPONSE_TIME = "response_time"
    QUEUE_DEPTH = "queue_depth"
    ERROR_RATE = "error_rate"
    COST_BUDGET = "cost_budget"
    CUSTOM_METRIC = "custom_metric"


class ScalingAction(Enum):
    """Scaling action types."""
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    SCALE_OUT = "scale_out"  # Horizontal scaling
    SCALE_IN = "scale_in"    # Reduce instances
    OPTIMIZE = "optimize"    # Resource optimization
    ALERT_ONLY = "alert_only"


class ResourceType(Enum):
    """Resource types for scaling policies."""
    API_GATEWAY = "api_gateway"
    AGENT_WORKERS = "agent_workers"
    DATABASE = "database"
    CACHE = "cache"
    VECTOR_DB = "vector_db"
    CELERY_WORKERS = "celery_workers"
    WEB_SERVERS = "web_servers"


@dataclass
class ScalingThreshold:
    """Scaling threshold configuration."""
    metric: str
    operator: str  # gt, lt, gte, lte, eq
    value: float
    duration_seconds: int  # How long threshold must be exceeded
    cooldown_seconds: int = 300  # Cooldown period after scaling


@dataclass
class ScalingPolicy:
    """Automated scaling policy definition."""
    policy_id: str
    name: str
    resource_type: ResourceType
    enabled: bool = True
    
    # Scaling triggers and thresholds
    scale_up_thresholds: List[ScalingThreshold] = field(default_factory=list)
    scale_down_thresholds: List[ScalingThreshold] = field(default_factory=list)
    
    # Scaling parameters
    min_instances: int = 1
    max_instances: int = 10
    scale_up_step: int = 1
    scale_down_step: int = 1
    
    # Cost and performance constraints
    max_hourly_cost: Optional[Decimal] = None
    target_utilization: float = 70.0
    
    # Policy metadata
    tenant_id: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_action_at: Optional[datetime] = None


@dataclass
class ScalingEvent:
    """Record of a scaling action taken."""
    event_id: str
    policy_id: str
    resource_type: ResourceType
    action: ScalingAction
    
    # Event details
    trigger_metric: str
    trigger_value: float
    threshold_value: float
    instances_before: int
    instances_after: int
    
    # Cost and performance impact
    estimated_cost_impact: Decimal
    expected_performance_improvement: str
    
    # Event metadata
    tenant_id: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    execution_time_ms: Optional[int] = None
    success: bool = True
    error_message: Optional[str] = None


# =================================================================
# RESOURCE OPTIMIZATION ENGINE
# =================================================================

class ResourceOptimizationEngine:
    """
    Intelligent resource optimization engine with predictive scaling,
    cost optimization, and Sydney market workload awareness.
    """
    
    def __init__(self):
        self.logger = get_logger("resource_optimization")
        self._policies: Dict[str, ScalingPolicy] = {}
        self._active_tasks: Set[asyncio.Task] = set()
        self._last_metrics_update = time.time()
        
        # Load default policies
        self._initialize_default_policies()
    
    def _initialize_default_policies(self):
        """Initialize default scaling policies for Sydney real estate workloads."""
        
        # API Gateway scaling policy
        api_policy = ScalingPolicy(
            policy_id="api_gateway_standard",
            name="API Gateway Auto-scaling",
            resource_type=ResourceType.API_GATEWAY,
            scale_up_thresholds=[
                ScalingThreshold(
                    metric="cpu_utilization_percent",
                    operator="gt",
                    value=75.0,
                    duration_seconds=300,
                    cooldown_seconds=600
                ),
                ScalingThreshold(
                    metric="avg_response_time_ms",
                    operator="gt", 
                    value=SLAThresholds.API_GATEWAY_P95 * 1000,
                    duration_seconds=180,
                    cooldown_seconds=300
                )
            ],
            scale_down_thresholds=[
                ScalingThreshold(
                    metric="cpu_utilization_percent",
                    operator="lt",
                    value=30.0,
                    duration_seconds=900,
                    cooldown_seconds=1800
                )
            ],
            min_instances=2,
            max_instances=20,
            max_hourly_cost=Decimal('50.00'),
            target_utilization=65.0
        )
        self._policies[api_policy.policy_id] = api_policy
        
        # Agent Workers scaling policy (for property processing)
        agent_policy = ScalingPolicy(
            policy_id="agent_workers_property",
            name="Property Processing Agents",
            resource_type=ResourceType.AGENT_WORKERS,
            scale_up_thresholds=[
                ScalingThreshold(
                    metric="queue_depth",
                    operator="gt",
                    value=100.0,
                    duration_seconds=120,
                    cooldown_seconds=300
                ),
                ScalingThreshold(
                    metric="property_operations_per_minute",
                    operator="gt",
                    value=500.0,
                    duration_seconds=300,
                    cooldown_seconds=600
                )
            ],
            scale_down_thresholds=[
                ScalingThreshold(
                    metric="queue_depth",
                    operator="lt",
                    value=10.0,
                    duration_seconds=600,
                    cooldown_seconds=1200
                )
            ],
            min_instances=3,
            max_instances=50,
            max_hourly_cost=Decimal('200.00'),
            target_utilization=80.0
        )
        self._policies[agent_policy.policy_id] = agent_policy
        
        # Database scaling policy
        db_policy = ScalingPolicy(
            policy_id="database_timescale",
            name="TimescaleDB Auto-scaling",
            resource_type=ResourceType.DATABASE,
            scale_up_thresholds=[
                ScalingThreshold(
                    metric="connection_usage_percent",
                    operator="gt",
                    value=80.0,
                    duration_seconds=300,
                    cooldown_seconds=900
                ),
                ScalingThreshold(
                    metric="query_response_time_p95_ms",
                    operator="gt",
                    value=500.0,
                    duration_seconds=180,
                    cooldown_seconds=600
                )
            ],
            scale_down_thresholds=[
                ScalingThreshold(
                    metric="connection_usage_percent",
                    operator="lt",
                    value=40.0,
                    duration_seconds=1800,
                    cooldown_seconds=3600
                )
            ],
            min_instances=1,
            max_instances=5,
            max_hourly_cost=Decimal('100.00'),
            target_utilization=70.0
        )
        self._policies[db_policy.policy_id] = db_policy
        
        # Cache scaling policy
        cache_policy = ScalingPolicy(
            policy_id="redis_cache_cluster",
            name="Redis Cache Scaling",
            resource_type=ResourceType.CACHE,
            scale_up_thresholds=[
                ScalingThreshold(
                    metric="memory_utilization_percent",
                    operator="gt",
                    value=85.0,
                    duration_seconds=120,
                    cooldown_seconds=300
                ),
                ScalingThreshold(
                    metric="cache_hit_rate",
                    operator="lt",
                    value=SLAThresholds.CACHE_HIT_RATE_MIN,
                    duration_seconds=600,
                    cooldown_seconds=900
                )
            ],
            scale_down_thresholds=[
                ScalingThreshold(
                    metric="memory_utilization_percent",
                    operator="lt",
                    value=50.0,
                    duration_seconds=1200,
                    cooldown_seconds=1800
                )
            ],
            min_instances=2,
            max_instances=10,
            max_hourly_cost=Decimal('75.00'),
            target_utilization=75.0
        )
        self._policies[cache_policy.policy_id] = cache_policy
        
        self.logger.info("Default scaling policies initialized", policy_count=len(self._policies))
    
    async def start_monitoring(self):
        """Start automated scaling monitoring."""
        try:
            # Start policy evaluation task
            eval_task = asyncio.create_task(self._continuous_policy_evaluation())
            self._active_tasks.add(eval_task)
            
            # Start cost optimization task
            cost_task = asyncio.create_task(self._continuous_cost_optimization())
            self._active_tasks.add(cost_task)
            
            # Start performance optimization task  
            perf_task = asyncio.create_task(self._continuous_performance_optimization())
            self._active_tasks.add(perf_task)
            
            self.logger.info("Resource optimization monitoring started", active_tasks=len(self._active_tasks))
            
        except Exception as e:
            self.logger.error("Failed to start monitoring", error=str(e), exc_info=True)
    
    async def stop_monitoring(self):
        """Stop automated scaling monitoring."""
        for task in self._active_tasks:
            task.cancel()
        
        await asyncio.gather(*self._active_tasks, return_exceptions=True)
        self._active_tasks.clear()
        
        self.logger.info("Resource optimization monitoring stopped")
    
    async def evaluate_scaling_policies(
        self,
        tenant_id: Optional[str] = None
    ) -> List[ScalingEvent]:
        """Evaluate all scaling policies and execute actions."""
        events = []
        
        try:
            for policy in self._policies.values():
                # Skip if policy is for different tenant
                if tenant_id and policy.tenant_id and policy.tenant_id != tenant_id:
                    continue
                
                if not policy.enabled:
                    continue
                
                # Check cooldown period
                if policy.last_action_at:
                    cooldown_remaining = (
                        datetime.now(timezone.utc) - policy.last_action_at
                    ).total_seconds()
                    
                    # Use minimum cooldown from thresholds
                    min_cooldown = min(
                        [t.cooldown_seconds for t in policy.scale_up_thresholds] +
                        [t.cooldown_seconds for t in policy.scale_down_thresholds]
                    )
                    
                    if cooldown_remaining < min_cooldown:
                        continue
                
                # Evaluate policy
                scaling_event = await self._evaluate_policy(policy)
                if scaling_event:
                    events.append(scaling_event)
            
            return events
            
        except Exception as e:
            self.logger.error("Failed to evaluate scaling policies", error=str(e), exc_info=True)
            return []
    
    async def get_resource_recommendations(
        self,
        resource_type: Optional[ResourceType] = None,
        tenant_id: Optional[str] = None
    ) -> List[ScalingRecommendation]:
        """Get intelligent resource scaling recommendations."""
        try:
            # Get recommendations from advanced metrics
            base_recommendations = await advanced_metrics.get_scaling_recommendations(tenant_id)
            
            # Enhance with policy-aware analysis
            enhanced_recommendations = []
            
            for rec in base_recommendations:
                # Map resource types
                policy_resource_type = self._map_resource_type(rec.resource_type)
                
                if resource_type and policy_resource_type != resource_type:
                    continue
                
                # Get relevant policy
                policy = self._get_policy_for_resource(policy_resource_type, tenant_id)
                
                if policy:
                    # Enhance recommendation with policy constraints
                    enhanced_rec = await self._enhance_recommendation_with_policy(rec, policy)
                    enhanced_recommendations.append(enhanced_rec)
                else:
                    enhanced_recommendations.append(rec)
            
            # Add policy-specific recommendations
            policy_recommendations = await self._generate_policy_recommendations(
                resource_type, tenant_id
            )
            enhanced_recommendations.extend(policy_recommendations)
            
            return enhanced_recommendations
            
        except Exception as e:
            self.logger.error("Failed to get resource recommendations", error=str(e), exc_info=True)
            return []
    
    async def execute_scaling_action(
        self,
        policy_id: str,
        action: ScalingAction,
        trigger_metric: str,
        trigger_value: float,
        instances_before: int
    ) -> ScalingEvent:
        """Execute a scaling action and record the event."""
        try:
            policy = self._policies.get(policy_id)
            if not policy:
                raise ValueError(f"Policy {policy_id} not found")
            
            start_time = time.time()
            
            # Calculate new instance count
            if action == ScalingAction.SCALE_UP:
                instances_after = min(
                    instances_before + policy.scale_up_step,
                    policy.max_instances
                )
            elif action == ScalingAction.SCALE_DOWN:
                instances_after = max(
                    instances_before - policy.scale_down_step,
                    policy.min_instances
                )
            elif action == ScalingAction.SCALE_OUT:
                instances_after = min(
                    instances_before + 2,  # Scale out by 2
                    policy.max_instances
                )
            elif action == ScalingAction.SCALE_IN:
                instances_after = max(
                    instances_before - 1,  # Scale in by 1
                    policy.min_instances
                )
            else:
                instances_after = instances_before
            
            # Execute the scaling action
            success, error_message = await self._execute_scaling_command(
                policy.resource_type,
                instances_before,
                instances_after,
                action
            )
            
            execution_time = int((time.time() - start_time) * 1000)
            
            # Calculate cost impact
            cost_impact = await self._calculate_cost_impact(
                policy.resource_type,
                instances_before,
                instances_after
            )
            
            # Create scaling event
            event = ScalingEvent(
                event_id=str(uuid.uuid4()),
                policy_id=policy_id,
                resource_type=policy.resource_type,
                action=action,
                trigger_metric=trigger_metric,
                trigger_value=trigger_value,
                threshold_value=0.0,  # Would be set based on threshold that triggered
                instances_before=instances_before,
                instances_after=instances_after,
                estimated_cost_impact=cost_impact,
                expected_performance_improvement=self._get_performance_impact_description(action),
                tenant_id=policy.tenant_id,
                execution_time_ms=execution_time,
                success=success,
                error_message=error_message
            )
            
            # Record event
            await self._record_scaling_event(event)
            
            # Update policy last action time
            policy.last_action_at = datetime.now(timezone.utc)
            
            self.logger.info(
                "Scaling action executed",
                policy_id=policy_id,
                action=action.value,
                resource_type=policy.resource_type.value,
                instances_before=instances_before,
                instances_after=instances_after,
                success=success,
                execution_time_ms=execution_time
            )
            
            return event
            
        except Exception as e:
            self.logger.error("Failed to execute scaling action", error=str(e), exc_info=True)
            
            # Return failed event
            return ScalingEvent(
                event_id=str(uuid.uuid4()),
                policy_id=policy_id,
                resource_type=ResourceType.API_GATEWAY,  # Default
                action=action,
                trigger_metric=trigger_metric,
                trigger_value=trigger_value,
                threshold_value=0.0,
                instances_before=instances_before,
                instances_after=instances_before,
                estimated_cost_impact=Decimal('0'),
                expected_performance_improvement="Failed to execute",
                success=False,
                error_message=str(e)
            )
    
    async def get_cost_optimization_recommendations(
        self,
        tenant_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get cost optimization recommendations."""
        try:
            recommendations = []
            
            # Get cost metrics
            cost_metrics = await cost_tracker.get_cost_metrics(tenant_id=tenant_id)
            
            # Analyze cost patterns
            if cost_metrics.cache_hit_rate < SLAThresholds.CACHE_HIT_RATE_MIN:
                recommendations.append({
                    "type": "cache_optimization",
                    "priority": "high",
                    "current_hit_rate": cost_metrics.cache_hit_rate,
                    "target_hit_rate": 85.0,
                    "estimated_savings": cost_metrics.total_cost * Decimal('0.20'),
                    "implementation": "Increase cache capacity and optimize cache keys",
                    "effort": "medium"
                })
            
            # Check for over-provisioned resources
            for policy in self._policies.values():
                if policy.tenant_id == tenant_id or (not tenant_id and not policy.tenant_id):
                    # Mock resource utilization check
                    current_instances = 5  # Would be fetched from actual infrastructure
                    if current_instances > policy.min_instances:
                        avg_utilization = 45.0  # Would be calculated from metrics
                        
                        if avg_utilization < 40.0:
                            potential_savings = Decimal('25.00') * (current_instances - policy.min_instances)
                            
                            recommendations.append({
                                "type": "resource_rightsizing",
                                "priority": "medium",
                                "resource_type": policy.resource_type.value,
                                "current_instances": current_instances,
                                "recommended_instances": max(policy.min_instances, current_instances - 1),
                                "current_utilization": avg_utilization,
                                "estimated_savings": potential_savings,
                                "implementation": f"Scale down {policy.resource_type.value} instances",
                                "effort": "low"
                            })
            
            return recommendations
            
        except Exception as e:
            self.logger.error("Failed to get cost optimization recommendations", error=str(e), exc_info=True)
            return []
    
    # =================================================================
    # PRIVATE HELPER METHODS
    # =================================================================
    
    async def _evaluate_policy(self, policy: ScalingPolicy) -> Optional[ScalingEvent]:
        """Evaluate a single scaling policy."""
        try:
            # Get current metrics for the resource
            metrics = await self._get_resource_metrics(policy.resource_type, policy.tenant_id)
            
            if not metrics:
                return None
            
            # Check scale-up conditions
            for threshold in policy.scale_up_thresholds:
                if await self._check_threshold(metrics, threshold, "scale_up"):
                    current_instances = metrics.get("instance_count", 1)
                    
                    if current_instances < policy.max_instances:
                        # Check cost constraints
                        if await self._check_cost_constraints(policy, current_instances + 1):
                            return await self.execute_scaling_action(
                                policy.policy_id,
                                ScalingAction.SCALE_UP,
                                threshold.metric,
                                metrics.get(threshold.metric, 0.0),
                                current_instances
                            )
            
            # Check scale-down conditions
            for threshold in policy.scale_down_thresholds:
                if await self._check_threshold(metrics, threshold, "scale_down"):
                    current_instances = metrics.get("instance_count", 1)
                    
                    if current_instances > policy.min_instances:
                        return await self.execute_scaling_action(
                            policy.policy_id,
                            ScalingAction.SCALE_DOWN,
                            threshold.metric,
                            metrics.get(threshold.metric, 0.0),
                            current_instances
                        )
            
            return None
            
        except Exception as e:
            self.logger.error("Failed to evaluate policy", policy_id=policy.policy_id, error=str(e))
            return None
    
    async def _get_resource_metrics(
        self,
        resource_type: ResourceType,
        tenant_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        """Get current metrics for a resource type."""
        try:
            # Mock metrics - in production this would query Prometheus/TimescaleDB
            base_metrics = {
                "cpu_utilization_percent": 65.0,
                "memory_utilization_percent": 70.0,
                "instance_count": 3,
                "avg_response_time_ms": 150.0,
                "error_rate_percent": 0.1,
                "queue_depth": 25.0
            }
            
            # Add resource-specific metrics
            if resource_type == ResourceType.API_GATEWAY:
                base_metrics.update({
                    "requests_per_second": 450.0,
                    "active_connections": 1200
                })
            elif resource_type == ResourceType.DATABASE:
                base_metrics.update({
                    "connection_usage_percent": 65.0,
                    "query_response_time_p95_ms": 200.0,
                    "transaction_rate": 850.0
                })
            elif resource_type == ResourceType.CACHE:
                base_metrics.update({
                    "cache_hit_rate": 82.0,
                    "memory_utilization_percent": 75.0,
                    "operations_per_second": 5000.0
                })
            elif resource_type == ResourceType.AGENT_WORKERS:
                base_metrics.update({
                    "property_operations_per_minute": 320.0,
                    "queue_depth": 45.0,
                    "worker_efficiency": 85.0
                })
            
            return base_metrics
            
        except Exception as e:
            self.logger.error("Failed to get resource metrics", error=str(e))
            return None
    
    async def _check_threshold(
        self,
        metrics: Dict[str, Any],
        threshold: ScalingThreshold,
        action_type: str
    ) -> bool:
        """Check if a threshold condition is met."""
        try:
            metric_value = metrics.get(threshold.metric)
            if metric_value is None:
                return False
            
            # Check threshold condition
            condition_met = False
            if threshold.operator == "gt":
                condition_met = metric_value > threshold.value
            elif threshold.operator == "lt":
                condition_met = metric_value < threshold.value
            elif threshold.operator == "gte":
                condition_met = metric_value >= threshold.value
            elif threshold.operator == "lte":
                condition_met = metric_value <= threshold.value
            elif threshold.operator == "eq":
                condition_met = abs(metric_value - threshold.value) < 0.001
            
            if not condition_met:
                return False
            
            # Check duration requirement (simplified - would use time series data)
            # For now, assume condition has been met for required duration
            redis = await get_redis()
            duration_key = f"threshold_duration:{threshold.metric}:{action_type}"
            
            start_time = await redis.get(duration_key)
            current_time = time.time()
            
            if start_time:
                duration = current_time - float(start_time)
                if duration >= threshold.duration_seconds:
                    # Clear the duration tracking
                    await redis.delete(duration_key)
                    return True
            else:
                # Start tracking duration
                await redis.setex(duration_key, threshold.duration_seconds + 60, str(current_time))
            
            return False
            
        except Exception as e:
            self.logger.error("Failed to check threshold", error=str(e))
            return False
    
    async def _check_cost_constraints(
        self,
        policy: ScalingPolicy,
        target_instances: int
    ) -> bool:
        """Check if scaling action violates cost constraints."""
        try:
            if not policy.max_hourly_cost:
                return True
            
            # Calculate estimated hourly cost for target instances
            base_hourly_cost = {
                ResourceType.API_GATEWAY: Decimal('5.00'),
                ResourceType.AGENT_WORKERS: Decimal('8.00'),
                ResourceType.DATABASE: Decimal('25.00'),
                ResourceType.CACHE: Decimal('10.00'),
                ResourceType.VECTOR_DB: Decimal('15.00'),
                ResourceType.CELERY_WORKERS: Decimal('6.00'),
                ResourceType.WEB_SERVERS: Decimal('4.00')
            }
            
            cost_per_instance = base_hourly_cost.get(policy.resource_type, Decimal('5.00'))
            estimated_cost = cost_per_instance * target_instances
            
            return estimated_cost <= policy.max_hourly_cost
            
        except Exception as e:
            self.logger.error("Failed to check cost constraints", error=str(e))
            return True  # Default to allowing scaling
    
    async def _execute_scaling_command(
        self,
        resource_type: ResourceType,
        instances_before: int,
        instances_after: int,
        action: ScalingAction
    ) -> Tuple[bool, Optional[str]]:
        """Execute the actual scaling command."""
        try:
            # Mock scaling execution - in production this would interface with
            # Docker Compose, Kubernetes, or cloud provider APIs
            
            self.logger.info(
                "Executing scaling command",
                resource_type=resource_type.value,
                instances_before=instances_before,
                instances_after=instances_after,
                action=action.value
            )
            
            # Simulate scaling delay
            await asyncio.sleep(0.5)
            
            # Mock success (95% success rate)
            import random
            success = random.random() > 0.05
            
            if success:
                return True, None
            else:
                return False, "Simulated scaling failure for testing"
            
        except Exception as e:
            return False, str(e)
    
    async def _calculate_cost_impact(
        self,
        resource_type: ResourceType,
        instances_before: int,
        instances_after: int
    ) -> Decimal:
        """Calculate the cost impact of scaling action."""
        try:
            hourly_costs = {
                ResourceType.API_GATEWAY: Decimal('5.00'),
                ResourceType.AGENT_WORKERS: Decimal('8.00'),
                ResourceType.DATABASE: Decimal('25.00'),
                ResourceType.CACHE: Decimal('10.00'),
                ResourceType.VECTOR_DB: Decimal('15.00'),
                ResourceType.CELERY_WORKERS: Decimal('6.00'),
                ResourceType.WEB_SERVERS: Decimal('4.00')
            }
            
            cost_per_instance = hourly_costs.get(resource_type, Decimal('5.00'))
            instance_delta = instances_after - instances_before
            
            return cost_per_instance * instance_delta
            
        except Exception as e:
            self.logger.error("Failed to calculate cost impact", error=str(e))
            return Decimal('0')
    
    def _get_performance_impact_description(self, action: ScalingAction) -> str:
        """Get description of expected performance impact."""
        if action == ScalingAction.SCALE_UP:
            return "Improved response times and increased throughput"
        elif action == ScalingAction.SCALE_DOWN:
            return "Reduced costs with minimal performance impact"
        elif action == ScalingAction.SCALE_OUT:
            return "Increased capacity and improved fault tolerance"
        elif action == ScalingAction.SCALE_IN:
            return "Cost optimization with maintained service levels"
        elif action == ScalingAction.OPTIMIZE:
            return "Improved resource efficiency and performance"
        else:
            return "Alert generated for manual review"
    
    async def _record_scaling_event(self, event: ScalingEvent):
        """Record scaling event for audit and analysis."""
        try:
            redis = await get_redis()
            
            # Store event in Redis for real-time access
            event_key = f"scaling_events:{event.policy_id}"
            event_data = {
                "event_id": event.event_id,
                "action": event.action.value,
                "resource_type": event.resource_type.value,
                "instances_before": event.instances_before,
                "instances_after": event.instances_after,
                "cost_impact": str(event.estimated_cost_impact),
                "success": event.success,
                "timestamp": event.timestamp.isoformat()
            }
            
            await redis.lpush(event_key, json.dumps(event_data))
            await redis.ltrim(event_key, 0, 99)  # Keep last 100 events
            await redis.expire(event_key, 86400 * 30)  # 30 days
            
            # Store in database for long-term analysis
            # This would typically insert into a scaling_events table
            
        except Exception as e:
            self.logger.error("Failed to record scaling event", error=str(e))
    
    def _map_resource_type(self, resource_name: str) -> ResourceType:
        """Map resource name to ResourceType enum."""
        mapping = {
            "compute": ResourceType.API_GATEWAY,
            "database": ResourceType.DATABASE,
            "cache": ResourceType.CACHE,
            "storage": ResourceType.VECTOR_DB
        }
        return mapping.get(resource_name, ResourceType.API_GATEWAY)
    
    def _get_policy_for_resource(
        self,
        resource_type: ResourceType,
        tenant_id: Optional[str]
    ) -> Optional[ScalingPolicy]:
        """Get scaling policy for resource type and tenant."""
        for policy in self._policies.values():
            if (policy.resource_type == resource_type and
                (not tenant_id or policy.tenant_id == tenant_id or not policy.tenant_id)):
                return policy
        return None
    
    async def _enhance_recommendation_with_policy(
        self,
        recommendation: ScalingRecommendation,
        policy: ScalingPolicy
    ) -> ScalingRecommendation:
        """Enhance recommendation with policy constraints."""
        # Adjust recommendation based on policy limits
        if recommendation.recommended_action == "scale_up":
            # Check max instances constraint
            current_instances = 3  # Mock current instance count
            if current_instances >= policy.max_instances:
                recommendation.recommended_action = "optimize"
                recommendation.estimated_performance_impact = "Resource optimization recommended due to scaling limits"
        
        # Check cost constraints
        if policy.max_hourly_cost:
            estimated_cost = recommendation.estimated_cost_impact
            if estimated_cost > policy.max_hourly_cost:
                recommendation.priority = AlertSeverity.MEDIUM
                recommendation.implementation_effort = "high"
                recommendation.estimated_performance_impact += " (Cost constraints may limit implementation)"
        
        return recommendation
    
    async def _generate_policy_recommendations(
        self,
        resource_type: Optional[ResourceType],
        tenant_id: Optional[str]
    ) -> List[ScalingRecommendation]:
        """Generate policy-specific recommendations."""
        recommendations = []
        
        try:
            for policy in self._policies.values():
                if resource_type and policy.resource_type != resource_type:
                    continue
                
                if tenant_id and policy.tenant_id and policy.tenant_id != tenant_id:
                    continue
                
                # Check if policy needs adjustment
                metrics = await self._get_resource_metrics(policy.resource_type, policy.tenant_id)
                if not metrics:
                    continue
                
                current_utilization = metrics.get("cpu_utilization_percent", 0.0)
                
                # Recommend policy adjustments
                if current_utilization > 90.0 and policy.max_instances < 20:
                    recommendations.append(ScalingRecommendation(
                        resource_type=policy.resource_type.value,
                        current_utilization=current_utilization,
                        target_utilization=policy.target_utilization,
                        recommended_action="increase_max_instances",
                        priority=AlertSeverity.MEDIUM,
                        estimated_cost_impact=Decimal('50.00'),
                        estimated_performance_impact="Increased maximum instance limit for better scalability",
                        implementation_effort="low",
                        recommendation_confidence=85.0
                    ))
        
        except Exception as e:
            self.logger.error("Failed to generate policy recommendations", error=str(e))
        
        return recommendations
    
    # =================================================================
    # BACKGROUND MONITORING TASKS
    # =================================================================
    
    async def _continuous_policy_evaluation(self):
        """Continuous policy evaluation background task."""
        while True:
            try:
                # Evaluate policies every 60 seconds
                events = await self.evaluate_scaling_policies()
                
                if events:
                    self.logger.info(
                        "Scaling policies evaluated",
                        events_generated=len(events),
                        successful_actions=sum(1 for e in events if e.success)
                    )
                
                await asyncio.sleep(60)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Policy evaluation task error", error=str(e), exc_info=True)
                await asyncio.sleep(60)
    
    async def _continuous_cost_optimization(self):
        """Continuous cost optimization background task."""
        while True:
            try:
                # Check for cost optimization opportunities every 15 minutes
                recommendations = await self.get_cost_optimization_recommendations()
                
                for rec in recommendations:
                    if rec["priority"] == "high":
                        self.logger.warning(
                            "High priority cost optimization opportunity",
                            recommendation=rec
                        )
                
                await asyncio.sleep(900)  # 15 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Cost optimization task error", error=str(e), exc_info=True)
                await asyncio.sleep(900)
    
    async def _continuous_performance_optimization(self):
        """Continuous performance optimization background task."""
        while True:
            try:
                # Check performance optimization opportunities every 10 minutes
                recommendations = await self.get_resource_recommendations()
                
                critical_recommendations = [
                    r for r in recommendations 
                    if r.priority == AlertSeverity.CRITICAL
                ]
                
                if critical_recommendations:
                    self.logger.critical(
                        "Critical performance optimization needed",
                        critical_count=len(critical_recommendations)
                    )
                
                await asyncio.sleep(600)  # 10 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Performance optimization task error", error=str(e), exc_info=True)
                await asyncio.sleep(600)


# Global resource optimization engine instance
resource_optimizer = ResourceOptimizationEngine()