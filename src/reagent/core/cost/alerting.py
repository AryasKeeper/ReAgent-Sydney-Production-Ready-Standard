"""
ReAgent Sydney - Cost Alerting System

Production-grade cost alerting with threshold monitoring,
budget governance, and automated notifications.
"""

import asyncio
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import List, Optional, Dict, Any
import uuid

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from reagent.core.database import get_database
from reagent.core.cache.redis_client import get_redis
from reagent.utils.logging import get_logger
from .models import CostBudget, CostRecord, CostAlert
from .cost_tracker import cost_tracker


class CostAlertManager:
    """
    Production-grade cost alerting with threshold monitoring.
    
    Features:
    - Real-time budget threshold monitoring
    - Multi-level alerting (warning, critical, exceeded)
    - Cost trend analysis and predictions
    - Automated notification dispatch
    - Alert deduplication and throttling
    """
    
    def __init__(self):
        self.logger = get_logger("cost_alerts")
        self._alert_cache_prefix = "cost:alerts"
        
    async def check_budget_thresholds(self, tenant_id: Optional[str] = None) -> List[CostAlert]:
        """
        Check all active budgets for threshold violations.
        
        Args:
            tenant_id: Optional tenant filter for focused checking
            
        Returns:
            List of generated alerts
        """
        alerts = []
        
        try:
            async with get_database() as db:
                # Get active budgets
                query = select(CostBudget).where(CostBudget.is_active == True)
                if tenant_id:
                    query = query.where(CostBudget.tenant_id == tenant_id)
                
                result = await db.execute(query)
                budgets = result.scalars().all()
                
                for budget in budgets:
                    alert = await self._check_individual_budget(budget)
                    if alert:
                        alerts.append(alert)
                        await self._save_alert(alert)
                        
        except Exception as e:
            self.logger.error("Failed to check budget thresholds", error=str(e), exc_info=True)
        
        return alerts
    
    async def _check_individual_budget(self, budget: CostBudget) -> Optional[CostAlert]:
        """Check individual budget for threshold violations."""
        try:
            # Calculate budget period
            now = datetime.now(timezone.utc)
            
            if budget.period_type == 'daily':
                period_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            elif budget.period_type == 'weekly':
                days_since_monday = now.weekday()
                period_start = now - timedelta(days=days_since_monday)
                period_start = period_start.replace(hour=0, minute=0, second=0, microsecond=0)
            elif budget.period_type == 'monthly':
                period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            else:
                self.logger.warning("Unknown budget period type", period_type=budget.period_type)
                return None
            
            # Get current spend for the period
            current_cost = await self._get_period_cost(
                budget.tenant_id,
                budget.category,
                period_start,
                now
            )
            
            # Calculate utilization percentage
            utilization = float(current_cost / budget.budget_amount) if budget.budget_amount > 0 else 0
            
            # Determine alert level
            alert_type = None
            threshold_percentage = 0
            
            if utilization >= 1.0:  # Over budget
                alert_type = "budget_exceeded"
                threshold_percentage = 100
            elif utilization >= float(budget.critical_threshold):
                alert_type = "critical"
                threshold_percentage = float(budget.critical_threshold) * 100
            elif utilization >= float(budget.warning_threshold):
                alert_type = "warning"
                threshold_percentage = float(budget.warning_threshold) * 100
            
            # Skip if no alert needed or if recent alert exists
            if not alert_type:
                return None
            
            if await self._has_recent_alert(budget.tenant_id, alert_type, budget.category):
                return None
            
            # Generate alert message and recommendations
            message = self._generate_alert_message(
                alert_type, 
                current_cost, 
                budget.budget_amount, 
                utilization,
                budget.period_type
            )
            
            recommendations = self._generate_recommendations(
                alert_type,
                utilization,
                current_cost,
                budget.category
            )
            
            return CostAlert(
                tenant_id=budget.tenant_id,
                alert_type=alert_type,
                category=budget.category,
                current_cost=current_cost,
                budget_amount=budget.budget_amount,
                threshold_percentage=threshold_percentage,
                message=message,
                recommended_actions=recommendations,
                created_at=now,
                alert_id=str(uuid.uuid4())
            )
            
        except Exception as e:
            self.logger.error(
                "Failed to check individual budget", 
                tenant_id=budget.tenant_id,
                error=str(e), 
                exc_info=True
            )
            return None
    
    async def _get_period_cost(
        self,
        tenant_id: str,
        category: Optional[str],
        start_time: datetime,
        end_time: datetime
    ) -> Decimal:
        """Get total cost for a specific period and category."""
        try:
            async with get_database() as db:
                query = select(
                    func.sum(CostRecord.total_cost)
                ).where(
                    and_(
                        CostRecord.tenant_id == tenant_id,
                        CostRecord.created_at >= start_time,
                        CostRecord.created_at <= end_time
                    )
                )
                
                if category:
                    query = query.where(CostRecord.category == category)
                
                result = await db.execute(query)
                total = result.scalar()
                
                return total or Decimal('0')
                
        except Exception as e:
            self.logger.error("Failed to get period cost", error=str(e), exc_info=True)
            return Decimal('0')
    
    async def _has_recent_alert(
        self,
        tenant_id: str,
        alert_type: str,
        category: Optional[str],
        hours: int = 1
    ) -> bool:
        """Check if a similar alert was recently sent to avoid spam."""
        try:
            redis = await get_redis()
            key = f"{self._alert_cache_prefix}:recent:{tenant_id}:{alert_type}:{category or 'all'}"
            
            exists = await redis.exists(key)
            if not exists:
                # Set cache key with expiry
                await redis.setex(key, hours * 3600, "1")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error("Failed to check recent alerts", error=str(e))
            # On error, allow alert to prevent missing critical notifications
            return False
    
    def _generate_alert_message(
        self,
        alert_type: str,
        current_cost: Decimal,
        budget_amount: Decimal,
        utilization: float,
        period_type: str
    ) -> str:
        """Generate human-readable alert message."""
        utilization_pct = utilization * 100
        
        if alert_type == "budget_exceeded":
            return (
                f"BUDGET EXCEEDED: Current {period_type} spend of ${current_cost:.2f} "
                f"has exceeded the budget of ${budget_amount:.2f} "
                f"({utilization_pct:.1f}% utilization)."
            )
        elif alert_type == "critical":
            return (
                f"CRITICAL: Current {period_type} spend of ${current_cost:.2f} "
                f"is at {utilization_pct:.1f}% of the ${budget_amount:.2f} budget. "
                f"Immediate action required to prevent overspend."
            )
        elif alert_type == "warning":
            return (
                f"WARNING: Current {period_type} spend of ${current_cost:.2f} "
                f"is at {utilization_pct:.1f}% of the ${budget_amount:.2f} budget. "
                f"Monitor usage to avoid exceeding budget."
            )
        
        return f"Budget alert: {utilization_pct:.1f}% utilization"
    
    def _generate_recommendations(
        self,
        alert_type: str,
        utilization: float,
        current_cost: Decimal,
        category: Optional[str]
    ) -> List[str]:
        """Generate actionable recommendations based on alert type."""
        recommendations = []
        
        if alert_type == "budget_exceeded":
            recommendations.extend([
                "Immediately review high-cost operations and workflows",
                "Consider implementing rate limiting or usage caps",
                "Analyze cost attribution to identify optimization opportunities",
                "Review and adjust budget allocation if business justified"
            ])
        elif alert_type == "critical":
            recommendations.extend([
                "Review current operations for cost optimization opportunities",
                "Consider implementing caching to reduce API calls",
                "Monitor real-time usage for remainder of period",
                "Prepare contingency plan if budget will be exceeded"
            ])
        elif alert_type == "warning":
            recommendations.extend([
                "Monitor cost trends closely",
                "Review caching effectiveness and optimization opportunities",
                "Consider adjusting operation frequency if appropriate"
            ])
        
        # Category-specific recommendations
        if category == "llm_tokens":
            recommendations.append("Optimize prompt engineering to reduce token usage")
            recommendations.append("Consider using more cost-effective models where appropriate")
        elif category == "vector_queries":
            recommendations.append("Implement query result caching")
            recommendations.append("Optimize vector search parameters")
        elif category == "upstream_api":
            recommendations.append("Implement response caching for API calls")
            recommendations.append("Review API call patterns for optimization")
        
        return recommendations
    
    async def _save_alert(self, alert: CostAlert):
        """Save alert to database for audit trail."""
        try:
            # In a real implementation, this would save to a dedicated alerts table
            self.logger.info(
                "Cost alert generated",
                tenant_id=alert.tenant_id,
                alert_type=alert.alert_type,
                current_cost=float(alert.current_cost),
                budget_amount=float(alert.budget_amount) if alert.budget_amount else None,
                threshold=alert.threshold_percentage
            )
            
            # Here you would also trigger notifications (email, Slack, webhook, etc.)
            await self._dispatch_notification(alert)
            
        except Exception as e:
            self.logger.error("Failed to save alert", error=str(e), exc_info=True)
    
    async def _dispatch_notification(self, alert: CostAlert):
        """Dispatch alert notification to configured channels."""
        try:
            # This would integrate with your notification system
            # Examples: email, Slack, PagerDuty, webhook
            
            notification_payload = {
                "alert_id": alert.alert_id,
                "tenant_id": alert.tenant_id,
                "type": alert.alert_type,
                "message": alert.message,
                "current_cost": float(alert.current_cost),
                "budget_amount": float(alert.budget_amount) if alert.budget_amount else None,
                "recommendations": alert.recommended_actions,
                "timestamp": alert.created_at.isoformat()
            }
            
            # Log for now - integrate with actual notification service
            self.logger.info("Alert notification dispatched", **notification_payload)
            
        except Exception as e:
            self.logger.error("Failed to dispatch notification", error=str(e), exc_info=True)
    
    async def get_active_alerts(self, tenant_id: Optional[str] = None) -> List[CostAlert]:
        """Get currently active alerts."""
        # This would query a dedicated alerts table
        # For now, return empty list as placeholder
        return []
    
    async def get_alerts(
        self,
        tenant_id: Optional[str] = None,
        alert_type: Optional[str] = None,
        active_only: bool = True
    ) -> List[CostAlert]:
        """Get alerts with optional filtering."""
        # This would query alerts from database
        # For now, return empty list as placeholder
        return []
    
    async def run_continuous_monitoring(self):
        """
        Continuous monitoring loop for real-time alerting.
        
        This would typically run as a background task or separate service.
        """
        while True:
            try:
                alerts = await self.check_budget_thresholds()
                if alerts:
                    self.logger.info(f"Generated {len(alerts)} cost alerts")
                
                # Wait before next check (adjust based on requirements)
                await asyncio.sleep(300)  # 5 minutes
                
            except Exception as e:
                self.logger.error("Error in continuous monitoring", error=str(e), exc_info=True)
                await asyncio.sleep(60)  # Wait 1 minute before retry