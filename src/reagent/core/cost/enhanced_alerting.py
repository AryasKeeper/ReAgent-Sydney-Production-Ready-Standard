"""
Enhanced Cost Alerting and Resource Usage Reporting for ReAgent Sydney

Intelligent alerting system with multi-channel notifications, escalation policies,
and comprehensive cost governance reporting for Sydney real estate operations.
"""

import asyncio
import json
import smtplib
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Set, Tuple
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart
from email.mime.base import MimeBase
from email import encoders
import uuid
import io
import csv

from sqlalchemy import select, and_, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from reagent.core.cache.redis_client import get_redis
from reagent.core.database import get_database
from reagent.core.cost.cost_tracker import cost_tracker
from reagent.utils.logging import get_logger
from .models import CostBudget, CostRecord, CostAlert


# =================================================================
# ALERT CONFIGURATION
# =================================================================

class AlertType(Enum):
    """Types of cost and performance alerts."""
    BUDGET_EXCEEDED = "budget_exceeded"
    BUDGET_WARNING = "budget_warning"
    COST_SPIKE = "cost_spike"
    UNUSUAL_USAGE = "unusual_usage"
    SLA_VIOLATION = "sla_violation"
    PERFORMANCE_DEGRADATION = "performance_degradation"
    RESOURCE_WASTE = "resource_waste"
    FORECAST_OVERAGE = "forecast_overage"


class NotificationChannel(Enum):
    """Notification delivery channels."""
    EMAIL = "email"
    SLACK = "slack"
    WEBHOOK = "webhook"
    SMS = "sms"
    PAGERDUTY = "pagerduty"
    DASHBOARD = "dashboard"


class AlertPriority(Enum):
    """Alert priority levels with escalation rules."""
    CRITICAL = "critical"    # Immediate response required
    HIGH = "high"           # Response within 30 minutes
    MEDIUM = "medium"       # Response within 4 hours
    LOW = "low"            # Response within 24 hours
    INFO = "info"          # Informational only


@dataclass
class AlertRule:
    """Alert rule configuration."""
    rule_id: str
    name: str
    alert_type: AlertType
    enabled: bool = True
    
    # Conditions
    metric: str
    operator: str  # gt, lt, gte, lte, eq
    threshold: Decimal
    threshold_percentage: Optional[float] = None
    duration_seconds: int = 300  # How long condition must persist
    
    # Recipients and channels
    notification_channels: List[NotificationChannel] = field(default_factory=list)
    recipients: List[str] = field(default_factory=list)  # Email addresses or user IDs
    
    # Escalation
    priority: AlertPriority = AlertPriority.MEDIUM
    escalation_rules: List[Dict[str, Any]] = field(default_factory=list)
    cooldown_seconds: int = 3600  # Minimum time between alerts
    
    # Context
    tenant_id: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_triggered_at: Optional[datetime] = None


@dataclass
class Alert:
    """Active alert instance."""
    alert_id: str
    rule_id: str
    alert_type: AlertType
    priority: AlertPriority
    
    # Alert details
    title: str
    message: str
    current_value: Decimal
    threshold_value: Decimal
    
    # Context
    tenant_id: Optional[str] = None
    resource_type: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Status tracking
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    resolution_notes: Optional[str] = None
    
    # Notification tracking
    notifications_sent: List[Dict[str, Any]] = field(default_factory=list)
    escalation_level: int = 0


@dataclass
class CostReport:
    """Cost and usage report."""
    report_id: str
    report_type: str  # daily, weekly, monthly, custom
    tenant_id: Optional[str] = None
    
    # Time period
    start_date: datetime
    end_date: datetime
    
    # Cost breakdown
    total_cost: Decimal
    cost_by_category: Dict[str, Decimal]
    cost_by_service: Dict[str, Decimal]
    cost_by_tenant: Dict[str, Decimal]
    
    # Usage metrics
    total_tokens: int
    total_api_calls: int
    total_vector_queries: int
    cache_hit_rate: float
    
    # Performance metrics
    avg_response_time_ms: float
    sla_compliance_percentage: float
    error_rate_percentage: float
    
    # Trends and insights
    cost_trend: str  # increasing, decreasing, stable
    usage_trend: str
    efficiency_score: float
    recommendations: List[Dict[str, Any]] = field(default_factory=list)
    
    # Report metadata
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    generated_by: str = "system"
    format: str = "json"  # json, csv, pdf


# =================================================================
# ENHANCED COST ALERTING ENGINE
# =================================================================

class EnhancedCostAlertingEngine:
    """
    Intelligent cost alerting and resource usage reporting engine
    with multi-channel notifications and escalation policies.
    """
    
    def __init__(self):
        self.logger = get_logger("enhanced_cost_alerting")
        self._alert_rules: Dict[str, AlertRule] = {}
        self._active_alerts: Dict[str, Alert] = {}
        self._monitoring_tasks: Set[asyncio.Task] = set()
        
        # Initialize default alert rules
        self._initialize_default_alert_rules()
    
    def _initialize_default_alert_rules(self):
        """Initialize default alerting rules for cost governance."""
        
        # Daily budget exceeded alert
        daily_budget_rule = AlertRule(
            rule_id="daily_budget_exceeded",
            name="Daily Budget Exceeded",
            alert_type=AlertType.BUDGET_EXCEEDED,
            metric="daily_cost",
            operator="gt",
            threshold=Decimal('100.00'),
            notification_channels=[NotificationChannel.EMAIL, NotificationChannel.SLACK],
            recipients=["admin@reagent.ai", "finance@reagent.ai"],
            priority=AlertPriority.CRITICAL,
            cooldown_seconds=1800  # 30 minutes
        )
        self._alert_rules[daily_budget_rule.rule_id] = daily_budget_rule
        
        # Budget warning at 80% utilization
        budget_warning_rule = AlertRule(
            rule_id="budget_warning_80",
            name="Budget Warning - 80% Utilization",
            alert_type=AlertType.BUDGET_WARNING,
            metric="budget_utilization_percentage",
            operator="gt",
            threshold=Decimal('80.0'),
            notification_channels=[NotificationChannel.EMAIL],
            recipients=["team@reagent.ai"],
            priority=AlertPriority.HIGH,
            cooldown_seconds=3600  # 1 hour
        )
        self._alert_rules[budget_warning_rule.rule_id] = budget_warning_rule
        
        # Cost spike detection (50% increase over rolling average)
        cost_spike_rule = AlertRule(
            rule_id="cost_spike_detection",
            name="Unexpected Cost Spike",
            alert_type=AlertType.COST_SPIKE,
            metric="hourly_cost_increase_percentage",
            operator="gt",
            threshold=Decimal('50.0'),
            notification_channels=[NotificationChannel.EMAIL, NotificationChannel.WEBHOOK],
            recipients=["alerts@reagent.ai"],
            priority=AlertPriority.HIGH,
            duration_seconds=900,  # 15 minutes
            cooldown_seconds=1800
        )
        self._alert_rules[cost_spike_rule.rule_id] = cost_spike_rule
        
        # Resource waste detection (low utilization)
        resource_waste_rule = AlertRule(
            rule_id="resource_waste_detection",
            name="Resource Waste Detected",
            alert_type=AlertType.RESOURCE_WASTE,
            metric="resource_utilization_percentage",
            operator="lt",
            threshold=Decimal('20.0'),
            notification_channels=[NotificationChannel.EMAIL],
            recipients=["devops@reagent.ai"],
            priority=AlertPriority.MEDIUM,
            duration_seconds=3600,  # 1 hour
            cooldown_seconds=7200   # 2 hours
        )
        self._alert_rules[resource_waste_rule.rule_id] = resource_waste_rule
        
        # SLA violation alert
        sla_violation_rule = AlertRule(
            rule_id="sla_violation",
            name="SLA Compliance Violation",
            alert_type=AlertType.SLA_VIOLATION,
            metric="sla_compliance_percentage",
            operator="lt",
            threshold=Decimal('95.0'),
            notification_channels=[NotificationChannel.EMAIL, NotificationChannel.PAGERDUTY],
            recipients=["sre@reagent.ai", "management@reagent.ai"],
            priority=AlertPriority.CRITICAL,
            duration_seconds=300,
            cooldown_seconds=900
        )
        self._alert_rules[sla_violation_rule.rule_id] = sla_violation_rule
        
        self.logger.info("Default alert rules initialized", rule_count=len(self._alert_rules))
    
    async def start_monitoring(self):
        """Start cost and performance monitoring."""
        try:
            # Start alert evaluation task
            alert_task = asyncio.create_task(self._continuous_alert_evaluation())
            self._monitoring_tasks.add(alert_task)
            
            # Start escalation management task
            escalation_task = asyncio.create_task(self._manage_alert_escalations())
            self._monitoring_tasks.add(escalation_task)
            
            # Start report generation task
            report_task = asyncio.create_task(self._automated_report_generation())
            self._monitoring_tasks.add(report_task)
            
            self.logger.info("Enhanced cost alerting monitoring started", active_tasks=len(self._monitoring_tasks))
            
        except Exception as e:
            self.logger.error("Failed to start monitoring", error=str(e), exc_info=True)
    
    async def stop_monitoring(self):
        """Stop cost and performance monitoring."""
        for task in self._monitoring_tasks:
            task.cancel()
        
        await asyncio.gather(*self._monitoring_tasks, return_exceptions=True)
        self._monitoring_tasks.clear()
        
        self.logger.info("Enhanced cost alerting monitoring stopped")
    
    # =================================================================
    # ALERT MANAGEMENT
    # =================================================================
    
    async def evaluate_alert_rules(
        self,
        tenant_id: Optional[str] = None
    ) -> List[Alert]:
        """Evaluate all alert rules and generate alerts."""
        new_alerts = []
        
        try:
            for rule in self._alert_rules.values():
                # Skip if rule is for different tenant
                if tenant_id and rule.tenant_id and rule.tenant_id != tenant_id:
                    continue
                
                if not rule.enabled:
                    continue
                
                # Check cooldown period
                if rule.last_triggered_at:
                    cooldown_remaining = (
                        datetime.now(timezone.utc) - rule.last_triggered_at
                    ).total_seconds()
                    
                    if cooldown_remaining < rule.cooldown_seconds:
                        continue
                
                # Evaluate rule condition
                alert = await self._evaluate_alert_rule(rule)
                if alert:
                    new_alerts.append(alert)
                    await self._process_new_alert(alert)
            
            return new_alerts
            
        except Exception as e:
            self.logger.error("Failed to evaluate alert rules", error=str(e), exc_info=True)
            return []
    
    async def _evaluate_alert_rule(self, rule: AlertRule) -> Optional[Alert]:
        """Evaluate a single alert rule."""
        try:
            # Get current metric value
            current_value = await self._get_metric_value(rule.metric, rule.tenant_id)
            
            if current_value is None:
                return None
            
            # Check condition
            condition_met = False
            if rule.operator == "gt":
                condition_met = current_value > rule.threshold
            elif rule.operator == "lt":
                condition_met = current_value < rule.threshold
            elif rule.operator == "gte":
                condition_met = current_value >= rule.threshold
            elif rule.operator == "lte":
                condition_met = current_value <= rule.threshold
            elif rule.operator == "eq":
                condition_met = abs(current_value - rule.threshold) < Decimal('0.01')
            
            if not condition_met:
                return None
            
            # Check duration requirement
            if not await self._check_alert_duration(rule, current_value):
                return None
            
            # Generate alert
            alert = Alert(
                alert_id=str(uuid.uuid4()),
                rule_id=rule.rule_id,
                alert_type=rule.alert_type,
                priority=rule.priority,
                title=self._generate_alert_title(rule, current_value),
                message=self._generate_alert_message(rule, current_value),
                current_value=current_value,
                threshold_value=rule.threshold,
                tenant_id=rule.tenant_id,
                metadata={
                    "metric": rule.metric,
                    "operator": rule.operator,
                    "duration_seconds": rule.duration_seconds
                }
            )
            
            return alert
            
        except Exception as e:
            self.logger.error("Failed to evaluate alert rule", rule_id=rule.rule_id, error=str(e))
            return None
    
    async def _get_metric_value(
        self, 
        metric: str, 
        tenant_id: Optional[str]
    ) -> Optional[Decimal]:
        """Get current value for a metric."""
        try:
            if metric == "daily_cost":
                cost_metrics = await cost_tracker.get_cost_metrics(tenant_id=tenant_id)
                return cost_metrics.total_cost
            
            elif metric == "budget_utilization_percentage":
                # Mock budget utilization - would calculate from actual budgets
                return Decimal('85.0')  # 85% utilization
            
            elif metric == "hourly_cost_increase_percentage":
                # Mock cost spike detection - would calculate from time series data
                return Decimal('25.0')  # 25% increase
            
            elif metric == "resource_utilization_percentage":
                # Mock resource utilization - would aggregate from monitoring data
                return Decimal('35.0')  # 35% utilization
            
            elif metric == "sla_compliance_percentage":
                # Mock SLA compliance - would get from monitoring system
                return Decimal('94.5')  # 94.5% compliance
            
            else:
                self.logger.warning("Unknown metric requested", metric=metric)
                return None
                
        except Exception as e:
            self.logger.error("Failed to get metric value", metric=metric, error=str(e))
            return None
    
    async def _check_alert_duration(
        self, 
        rule: AlertRule, 
        current_value: Decimal
    ) -> bool:
        """Check if alert condition has persisted for required duration."""
        try:
            redis = await get_redis()
            duration_key = f"alert_duration:{rule.rule_id}"
            
            start_time = await redis.get(duration_key)
            current_time = time.time()
            
            if start_time:
                duration = current_time - float(start_time)
                if duration >= rule.duration_seconds:
                    # Clear the duration tracking
                    await redis.delete(duration_key)
                    return True
            else:
                # Start tracking duration
                await redis.setex(duration_key, rule.duration_seconds + 60, str(current_time))
            
            return False
            
        except Exception as e:
            self.logger.error("Failed to check alert duration", error=str(e))
            return False
    
    def _generate_alert_title(self, rule: AlertRule, current_value: Decimal) -> str:
        """Generate alert title."""
        return f"{rule.name}: {rule.metric} is {current_value} (threshold: {rule.threshold})"
    
    def _generate_alert_message(self, rule: AlertRule, current_value: Decimal) -> str:
        """Generate detailed alert message."""
        tenant_context = f" for tenant {rule.tenant_id}" if rule.tenant_id else ""
        
        return f"""
Alert: {rule.name}
Metric: {rule.metric}
Current Value: {current_value}
Threshold: {rule.threshold}
Operator: {rule.operator}
Priority: {rule.priority.value}
Tenant: {rule.tenant_id or 'System-wide'}

This alert was triggered because the {rule.metric} metric has {rule.operator} the threshold of {rule.threshold}{tenant_context}.

Recommended Actions:
{self._get_recommended_actions(rule.alert_type)}

Alert ID: {rule.rule_id}
Timestamp: {datetime.now(timezone.utc).isoformat()}
"""
    
    def _get_recommended_actions(self, alert_type: AlertType) -> str:
        """Get recommended actions for alert type."""
        actions = {
            AlertType.BUDGET_EXCEEDED: """
1. Review recent cost spikes and unusual usage patterns
2. Check for runaway processes or inefficient queries
3. Consider scaling down non-critical resources
4. Review budget allocation and adjust if necessary
""",
            AlertType.BUDGET_WARNING: """
1. Monitor usage closely for the remainder of the budget period
2. Identify optimization opportunities
3. Consider implementing cost controls
4. Plan for potential budget increase if needed
""",
            AlertType.COST_SPIKE: """
1. Investigate sudden increase in resource usage
2. Check for new deployments or configuration changes
3. Review logs for unusual activity or errors
4. Consider temporary scaling restrictions
""",
            AlertType.RESOURCE_WASTE: """
1. Review resource utilization patterns
2. Consider scaling down over-provisioned resources
3. Optimize resource allocation policies
4. Implement automated scaling policies
""",
            AlertType.SLA_VIOLATION: """
1. Investigate performance degradation causes
2. Check system health and resource constraints
3. Review recent deployments or changes
4. Consider emergency scaling if needed
"""
        }
        
        return actions.get(alert_type, "1. Investigate the issue and take appropriate action")
    
    async def _process_new_alert(self, alert: Alert):
        """Process a newly generated alert."""
        try:
            # Store alert
            self._active_alerts[alert.alert_id] = alert
            
            # Get corresponding rule
            rule = self._alert_rules.get(alert.rule_id)
            if not rule:
                return
            
            # Update rule last triggered time
            rule.last_triggered_at = datetime.now(timezone.utc)
            
            # Send notifications
            await self._send_alert_notifications(alert, rule)
            
            # Store alert in Redis and database
            await self._store_alert(alert)
            
            self.logger.warning(
                "Alert generated",
                alert_id=alert.alert_id,
                alert_type=alert.alert_type.value,
                priority=alert.priority.value,
                tenant_id=alert.tenant_id,
                current_value=float(alert.current_value),
                threshold=float(alert.threshold_value)
            )
            
        except Exception as e:
            self.logger.error("Failed to process new alert", error=str(e), exc_info=True)
    
    # =================================================================
    # NOTIFICATION SYSTEM
    # =================================================================
    
    async def _send_alert_notifications(self, alert: Alert, rule: AlertRule):
        """Send alert notifications through configured channels."""
        try:
            for channel in rule.notification_channels:
                if channel == NotificationChannel.EMAIL:
                    await self._send_email_notification(alert, rule)
                elif channel == NotificationChannel.SLACK:
                    await self._send_slack_notification(alert, rule)
                elif channel == NotificationChannel.WEBHOOK:
                    await self._send_webhook_notification(alert, rule)
                # Add more notification channels as needed
            
        except Exception as e:
            self.logger.error("Failed to send alert notifications", error=str(e), exc_info=True)
    
    async def _send_email_notification(self, alert: Alert, rule: AlertRule):
        """Send email notification for alert."""
        try:
            # Mock email sending - in production would use actual SMTP
            self.logger.info(
                "Email notification sent",
                alert_id=alert.alert_id,
                recipients=rule.recipients,
                subject=alert.title
            )
            
            # Record notification
            notification = {
                "channel": "email",
                "recipients": rule.recipients,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "status": "sent"
            }
            alert.notifications_sent.append(notification)
            
        except Exception as e:
            self.logger.error("Failed to send email notification", error=str(e))
    
    async def _send_slack_notification(self, alert: Alert, rule: AlertRule):
        """Send Slack notification for alert."""
        try:
            # Mock Slack notification - in production would use Slack API
            self.logger.info(
                "Slack notification sent",
                alert_id=alert.alert_id,
                priority=alert.priority.value
            )
            
            notification = {
                "channel": "slack",
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "status": "sent"
            }
            alert.notifications_sent.append(notification)
            
        except Exception as e:
            self.logger.error("Failed to send Slack notification", error=str(e))
    
    async def _send_webhook_notification(self, alert: Alert, rule: AlertRule):
        """Send webhook notification for alert."""
        try:
            # Mock webhook - in production would make HTTP request
            webhook_payload = {
                "alert_id": alert.alert_id,
                "alert_type": alert.alert_type.value,
                "priority": alert.priority.value,
                "title": alert.title,
                "message": alert.message,
                "current_value": str(alert.current_value),
                "threshold_value": str(alert.threshold_value),
                "tenant_id": alert.tenant_id,
                "timestamp": alert.created_at.isoformat()
            }
            
            self.logger.info(
                "Webhook notification sent",
                alert_id=alert.alert_id,
                payload_size=len(json.dumps(webhook_payload))
            )
            
            notification = {
                "channel": "webhook",
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "status": "sent",
                "payload": webhook_payload
            }
            alert.notifications_sent.append(notification)
            
        except Exception as e:
            self.logger.error("Failed to send webhook notification", error=str(e))
    
    async def _store_alert(self, alert: Alert):
        """Store alert in Redis and database."""
        try:
            redis = await get_redis()
            
            # Store in Redis for real-time access
            alert_key = f"alerts:enhanced:{alert.alert_id}"
            alert_data = {
                "alert_id": alert.alert_id,
                "rule_id": alert.rule_id,
                "alert_type": alert.alert_type.value,
                "priority": alert.priority.value,
                "title": alert.title,
                "current_value": str(alert.current_value),
                "threshold_value": str(alert.threshold_value),
                "tenant_id": alert.tenant_id,
                "created_at": alert.created_at.isoformat()
            }
            
            await redis.hset(alert_key, mapping=alert_data)
            await redis.expire(alert_key, 86400 * 30)  # 30 days
            
            # Add to tenant-specific alert list
            if alert.tenant_id:
                tenant_alerts_key = f"alerts:tenant:{alert.tenant_id}"
                await redis.lpush(tenant_alerts_key, alert.alert_id)
                await redis.ltrim(tenant_alerts_key, 0, 99)  # Keep last 100
                await redis.expire(tenant_alerts_key, 86400 * 30)
            
        except Exception as e:
            self.logger.error("Failed to store alert", error=str(e))
    
    # =================================================================
    # REPORTING SYSTEM
    # =================================================================
    
    async def generate_cost_report(
        self,
        report_type: str = "daily",
        tenant_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        format: str = "json"
    ) -> CostReport:
        """Generate comprehensive cost and usage report."""
        try:
            # Set default date range based on report type
            if not start_date or not end_date:
                end_date = datetime.now(timezone.utc)
                if report_type == "daily":
                    start_date = end_date - timedelta(days=1)
                elif report_type == "weekly":
                    start_date = end_date - timedelta(days=7)
                elif report_type == "monthly":
                    start_date = end_date - timedelta(days=30)
                else:
                    start_date = end_date - timedelta(days=1)
            
            # Get cost metrics
            cost_metrics = await cost_tracker.get_cost_metrics(
                tenant_id=tenant_id,
                start_time=start_date,
                end_time=end_date
            )
            
            # Calculate trends (mock for now - would use historical data)
            cost_trend = "stable"
            usage_trend = "increasing"
            
            # Build report
            report = CostReport(
                report_id=str(uuid.uuid4()),
                report_type=report_type,
                tenant_id=tenant_id,
                start_date=start_date,
                end_date=end_date,
                total_cost=cost_metrics.total_cost,
                cost_by_category=cost_metrics.cost_by_category,
                cost_by_service=cost_metrics.cost_by_tenant,
                cost_by_tenant=cost_metrics.cost_by_tenant,
                total_tokens=cost_metrics.total_tokens,
                total_api_calls=cost_metrics.total_api_calls,
                total_vector_queries=cost_metrics.total_vector_queries,
                cache_hit_rate=cost_metrics.cache_hit_rate,
                avg_response_time_ms=cost_metrics.avg_execution_time_ms,
                sla_compliance_percentage=98.5,  # Mock SLA compliance
                error_rate_percentage=0.2,      # Mock error rate
                cost_trend=cost_trend,
                usage_trend=usage_trend,
                efficiency_score=85.0,
                recommendations=[
                    {
                        "type": "cache_optimization",
                        "priority": "medium",
                        "description": "Improve cache hit rate to reduce API costs",
                        "estimated_savings": "15%"
                    },
                    {
                        "type": "resource_rightsizing",
                        "priority": "low",
                        "description": "Scale down over-provisioned resources",
                        "estimated_savings": "8%"
                    }
                ],
                format=format
            )
            
            # Store report
            await self._store_report(report)
            
            self.logger.info(
                "Cost report generated",
                report_id=report.report_id,
                report_type=report_type,
                tenant_id=tenant_id,
                total_cost=float(report.total_cost),
                period_days=(end_date - start_date).days
            )
            
            return report
            
        except Exception as e:
            self.logger.error("Failed to generate cost report", error=str(e), exc_info=True)
            
            # Return empty report on failure
            return CostReport(
                report_id=str(uuid.uuid4()),
                report_type=report_type,
                tenant_id=tenant_id,
                start_date=start_date or datetime.now(timezone.utc),
                end_date=end_date or datetime.now(timezone.utc),
                total_cost=Decimal('0'),
                cost_by_category={},
                cost_by_service={},
                cost_by_tenant={},
                total_tokens=0,
                total_api_calls=0,
                total_vector_queries=0,
                cache_hit_rate=0.0,
                avg_response_time_ms=0.0,
                sla_compliance_percentage=0.0,
                error_rate_percentage=100.0,
                cost_trend="unknown",
                usage_trend="unknown",
                efficiency_score=0.0,
                format=format
            )
    
    async def _store_report(self, report: CostReport):
        """Store report in Redis and database."""
        try:
            redis = await get_redis()
            
            # Store report data
            report_key = f"reports:cost:{report.report_id}"
            report_data = {
                "report_id": report.report_id,
                "report_type": report.report_type,
                "tenant_id": report.tenant_id or "",
                "total_cost": str(report.total_cost),
                "efficiency_score": report.efficiency_score,
                "generated_at": report.generated_at.isoformat(),
                "period_start": report.start_date.isoformat(),
                "period_end": report.end_date.isoformat()
            }
            
            await redis.hset(report_key, mapping=report_data)
            await redis.expire(report_key, 86400 * 90)  # 90 days
            
            # Add to report index
            index_key = f"reports:index:{report.report_type}"
            if report.tenant_id:
                index_key += f":{report.tenant_id}"
            
            await redis.lpush(index_key, report.report_id)
            await redis.ltrim(index_key, 0, 99)  # Keep last 100 reports
            await redis.expire(index_key, 86400 * 90)
            
        except Exception as e:
            self.logger.error("Failed to store report", error=str(e))
    
    async def export_report(
        self,
        report: CostReport,
        format: str = "csv"
    ) -> bytes:
        """Export report in specified format."""
        try:
            if format == "csv":
                return await self._export_csv(report)
            elif format == "json":
                return json.dumps(report.__dict__, default=str, indent=2).encode('utf-8')
            else:
                raise ValueError(f"Unsupported export format: {format}")
                
        except Exception as e:
            self.logger.error("Failed to export report", error=str(e), exc_info=True)
            return b""
    
    async def _export_csv(self, report: CostReport) -> bytes:
        """Export report as CSV."""
        try:
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Report header
            writer.writerow(["ReAgent Sydney - Cost Report"])
            writer.writerow(["Report ID", report.report_id])
            writer.writerow(["Report Type", report.report_type])
            writer.writerow(["Tenant ID", report.tenant_id or "All Tenants"])
            writer.writerow(["Period", f"{report.start_date.date()} to {report.end_date.date()}"])
            writer.writerow(["Generated", report.generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")])
            writer.writerow([])
            
            # Cost summary
            writer.writerow(["Cost Summary"])
            writer.writerow(["Total Cost", f"${report.total_cost}"])
            writer.writerow(["Efficiency Score", f"{report.efficiency_score:.1f}%"])
            writer.writerow(["Cost Trend", report.cost_trend])
            writer.writerow([])
            
            # Cost breakdown by category
            writer.writerow(["Cost by Category"])
            writer.writerow(["Category", "Cost"])
            for category, cost in report.cost_by_category.items():
                writer.writerow([category, f"${cost}"])
            writer.writerow([])
            
            # Usage metrics
            writer.writerow(["Usage Metrics"])
            writer.writerow(["Total Tokens", report.total_tokens])
            writer.writerow(["Total API Calls", report.total_api_calls])
            writer.writerow(["Total Vector Queries", report.total_vector_queries])
            writer.writerow(["Cache Hit Rate", f"{report.cache_hit_rate:.1f}%"])
            writer.writerow([])
            
            # Performance metrics
            writer.writerow(["Performance Metrics"])
            writer.writerow(["Avg Response Time", f"{report.avg_response_time_ms:.1f}ms"])
            writer.writerow(["SLA Compliance", f"{report.sla_compliance_percentage:.1f}%"])
            writer.writerow(["Error Rate", f"{report.error_rate_percentage:.2f}%"])
            writer.writerow([])
            
            # Recommendations
            writer.writerow(["Optimization Recommendations"])
            writer.writerow(["Priority", "Type", "Description"])
            for rec in report.recommendations:
                writer.writerow([
                    rec.get("priority", ""),
                    rec.get("type", ""),
                    rec.get("description", "")
                ])
            
            return output.getvalue().encode('utf-8')
            
        except Exception as e:
            self.logger.error("Failed to export CSV", error=str(e))
            return b""
    
    # =================================================================
    # BACKGROUND MONITORING TASKS
    # =================================================================
    
    async def _continuous_alert_evaluation(self):
        """Continuous alert evaluation background task."""
        while True:
            try:
                # Evaluate alerts every 2 minutes
                alerts = await self.evaluate_alert_rules()
                
                if alerts:
                    self.logger.info(
                        "Alert evaluation completed",
                        new_alerts=len(alerts),
                        active_alerts=len(self._active_alerts)
                    )
                
                await asyncio.sleep(120)  # 2 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Alert evaluation task error", error=str(e), exc_info=True)
                await asyncio.sleep(120)
    
    async def _manage_alert_escalations(self):
        """Manage alert escalations background task."""
        while True:
            try:
                # Check for escalations every 5 minutes
                current_time = datetime.now(timezone.utc)
                
                for alert in list(self._active_alerts.values()):
                    if alert.acknowledged_at or alert.resolved_at:
                        continue
                    
                    # Check if escalation is needed
                    age_minutes = (current_time - alert.created_at).total_seconds() / 60
                    
                    if (alert.priority == AlertPriority.CRITICAL and age_minutes > 30 and 
                        alert.escalation_level == 0):
                        await self._escalate_alert(alert, 1)
                    elif (alert.priority == AlertPriority.HIGH and age_minutes > 120 and 
                          alert.escalation_level == 0):
                        await self._escalate_alert(alert, 1)
                
                await asyncio.sleep(300)  # 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Alert escalation task error", error=str(e), exc_info=True)
                await asyncio.sleep(300)
    
    async def _escalate_alert(self, alert: Alert, escalation_level: int):
        """Escalate an alert to higher priority."""
        try:
            alert.escalation_level = escalation_level
            
            # Send escalation notifications
            self.logger.warning(
                "Alert escalated",
                alert_id=alert.alert_id,
                escalation_level=escalation_level,
                age_minutes=(datetime.now(timezone.utc) - alert.created_at).total_seconds() / 60
            )
            
            # In production, would send escalation notifications to management
            
        except Exception as e:
            self.logger.error("Failed to escalate alert", error=str(e))
    
    async def _automated_report_generation(self):
        """Automated report generation background task."""
        while True:
            try:
                current_time = datetime.now(timezone.utc)
                
                # Generate daily reports at midnight UTC
                if current_time.hour == 0 and current_time.minute < 5:
                    await self.generate_cost_report("daily")
                    
                    # Generate weekly reports on Mondays
                    if current_time.weekday() == 0:
                        await self.generate_cost_report("weekly")
                    
                    # Generate monthly reports on the 1st
                    if current_time.day == 1:
                        await self.generate_cost_report("monthly")
                
                await asyncio.sleep(300)  # 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Report generation task error", error=str(e), exc_info=True)
                await asyncio.sleep(300)


# Global enhanced cost alerting engine instance
enhanced_cost_alerting = EnhancedCostAlertingEngine()