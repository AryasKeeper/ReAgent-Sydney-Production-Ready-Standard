"""
ReAgent Sydney - Cost Tracking Service

High-performance cost tracking with LangGraph precision controls,
real-time attribution, and production-grade monitoring.
"""

import asyncio
import time
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Dict, Any, Optional, List, Tuple
from contextlib import asynccontextmanager
from dataclasses import dataclass
import json
import uuid

from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from prometheus_client import Counter, Histogram, Gauge

from reagent.core.database import get_database
from reagent.core.cache.redis_client import get_redis
from reagent.utils.logging import get_logger
from .models import CostRecord, CostBudget, CostCategory, CostMetrics, TenantCostStats


# Prometheus metrics
COST_COUNTER = Counter('reagent_cost_total', 'Total cost incurred', ['tenant_id', 'category'])
TOKEN_COUNTER = Counter('reagent_tokens_total', 'Total tokens consumed', ['tenant_id', 'model'])
VECTOR_QUERY_COUNTER = Counter('reagent_vector_queries_total', 'Vector queries', ['tenant_id'])
API_CALL_COUNTER = Counter('reagent_api_calls_total', 'API calls', ['tenant_id', 'provider'])
CACHE_HIT_RATIO = Gauge('reagent_cache_hit_ratio', 'Cache hit ratio', ['tenant_id', 'cache_type'])


@dataclass
class UsageContext:
    """Context for cost attribution and tracking."""
    tenant_id: str
    operation_id: Optional[str] = None
    workflow_id: Optional[str] = None
    agent_name: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    tags: Optional[Dict[str, str]] = None


class CostTracker:
    """
    Production-grade cost tracking with precision controls.
    
    Features:
    - Real-time cost attribution
    - LangGraph workflow integration  
    - Prometheus metrics export
    - Budget threshold monitoring
    - Performance optimization insights
    """
    
    # Cost rates (configurable via environment)
    OPENAI_TOKEN_RATES = {
        'gpt-4': {'input': Decimal('0.00003'), 'output': Decimal('0.00006')},
        'gpt-3.5-turbo': {'input': Decimal('0.0000015'), 'output': Decimal('0.000002')},
        'text-embedding-ada-002': {'input': Decimal('0.0000001'), 'output': Decimal('0')},
    }
    
    WEAVIATE_QUERY_RATE = Decimal('0.0001')  # Per query
    UPSTREAM_API_RATES = {
        'domain': Decimal('0.01'),      # Per API call
        'realestate': Decimal('0.005'), # Per API call  
        'corelogic': Decimal('0.02'),   # Per API call
    }
    
    def __init__(self):
        self.logger = get_logger("cost_tracker")
        self._cache_key_prefix = "cost:tracker"
        
    async def track_llm_usage(
        self,
        context: UsageContext,
        model: str,
        input_tokens: int,
        output_tokens: int,
        execution_time_ms: Optional[int] = None,
        cache_hit: bool = False
    ) -> Decimal:
        """
        Track LLM token usage with precise cost calculation.
        
        Args:
            context: Attribution context
            model: LLM model name
            input_tokens: Input token count
            output_tokens: Output token count  
            execution_time_ms: Execution time in milliseconds
            cache_hit: Whether this was a cache hit
            
        Returns:
            Total cost incurred
        """
        try:
            # Calculate cost
            rates = self.OPENAI_TOKEN_RATES.get(model, self.OPENAI_TOKEN_RATES['gpt-3.5-turbo'])
            input_cost = Decimal(input_tokens) * rates['input']
            output_cost = Decimal(output_tokens) * rates['output']
            total_cost = input_cost + output_cost
            
            # Create cost record
            cost_record = CostRecord(
                tenant_id=context.tenant_id,
                category=CostCategory.LLM_TOKENS.value,
                subcategory=model,
                usage_amount=Decimal(input_tokens + output_tokens),
                usage_unit='tokens',
                unit_cost=rates['input'],  # Weighted average could be calculated
                total_cost=total_cost,
                operation_id=context.operation_id,
                workflow_id=context.workflow_id,
                agent_name=context.agent_name,
                execution_time_ms=execution_time_ms,
                cache_hit=cache_hit,
                metadata={
                    'model': model,
                    'input_tokens': input_tokens,
                    'output_tokens': output_tokens,
                    'input_cost': str(input_cost),
                    'output_cost': str(output_cost)
                },
                tags=context.tags or {}
            )
            
            # Persist to database
            await self._save_cost_record(cost_record)
            
            # Update Prometheus metrics
            TOKEN_COUNTER.labels(
                tenant_id=context.tenant_id,
                model=model
            ).inc(input_tokens + output_tokens)
            
            COST_COUNTER.labels(
                tenant_id=context.tenant_id,
                category=CostCategory.LLM_TOKENS.value
            ).inc(float(total_cost))
            
            # Update real-time cache
            await self._update_realtime_metrics(context.tenant_id, total_cost, CostCategory.LLM_TOKENS)
            
            self.logger.info(
                "LLM usage tracked",
                tenant_id=context.tenant_id,
                model=model,
                tokens=input_tokens + output_tokens,
                cost=float(total_cost),
                cache_hit=cache_hit
            )
            
            return total_cost
            
        except Exception as e:
            self.logger.error("Failed to track LLM usage", error=str(e), exc_info=True)
            return Decimal('0')
    
    async def track_vector_query(
        self,
        context: UsageContext,
        query_type: str,
        result_count: int,
        execution_time_ms: Optional[int] = None,
        cache_hit: bool = False
    ) -> Decimal:
        """
        Track vector database query costs.
        
        Args:
            context: Attribution context
            query_type: Type of vector query (similarity, hybrid, etc)
            result_count: Number of results returned
            execution_time_ms: Query execution time
            cache_hit: Whether this was a cache hit
            
        Returns:
            Total cost incurred
        """
        try:
            # Cost per query regardless of results
            total_cost = self.WEAVIATE_QUERY_RATE
            
            cost_record = CostRecord(
                tenant_id=context.tenant_id,
                category=CostCategory.VECTOR_QUERIES.value,
                subcategory=query_type,
                usage_amount=Decimal('1'),  # Per query
                usage_unit='queries',
                unit_cost=self.WEAVIATE_QUERY_RATE,
                total_cost=total_cost,
                operation_id=context.operation_id,
                workflow_id=context.workflow_id,
                agent_name=context.agent_name,
                execution_time_ms=execution_time_ms,
                cache_hit=cache_hit,
                metadata={
                    'query_type': query_type,
                    'result_count': result_count
                },
                tags=context.tags or {}
            )
            
            await self._save_cost_record(cost_record)
            
            # Update metrics
            VECTOR_QUERY_COUNTER.labels(tenant_id=context.tenant_id).inc()
            COST_COUNTER.labels(
                tenant_id=context.tenant_id,
                category=CostCategory.VECTOR_QUERIES.value
            ).inc(float(total_cost))
            
            await self._update_realtime_metrics(context.tenant_id, total_cost, CostCategory.VECTOR_QUERIES)
            
            return total_cost
            
        except Exception as e:
            self.logger.error("Failed to track vector query", error=str(e), exc_info=True)
            return Decimal('0')
    
    async def track_api_call(
        self,
        context: UsageContext,
        provider: str,
        endpoint: str,
        response_size_bytes: Optional[int] = None,
        execution_time_ms: Optional[int] = None,
        cache_hit: bool = False
    ) -> Decimal:
        """
        Track upstream API call costs.
        
        Args:
            context: Attribution context
            provider: API provider (domain, realestate, corelogic)
            endpoint: API endpoint called
            response_size_bytes: Response payload size
            execution_time_ms: API call duration
            cache_hit: Whether this was a cache hit
            
        Returns:
            Total cost incurred
        """
        try:
            rate = self.UPSTREAM_API_RATES.get(provider, Decimal('0.001'))  # Default rate
            total_cost = rate
            
            cost_record = CostRecord(
                tenant_id=context.tenant_id,
                category=CostCategory.UPSTREAM_API.value,
                subcategory=provider,
                usage_amount=Decimal('1'),  # Per call
                usage_unit='api_calls',
                unit_cost=rate,
                total_cost=total_cost,
                operation_id=context.operation_id,
                workflow_id=context.workflow_id,
                agent_name=context.agent_name,
                api_provider=provider,
                api_endpoint=endpoint,
                api_response_size=response_size_bytes,
                execution_time_ms=execution_time_ms,
                cache_hit=cache_hit,
                metadata={
                    'endpoint': endpoint,
                    'response_size_bytes': response_size_bytes
                },
                tags=context.tags or {}
            )
            
            await self._save_cost_record(cost_record)
            
            # Update metrics
            API_CALL_COUNTER.labels(
                tenant_id=context.tenant_id,
                provider=provider
            ).inc()
            
            COST_COUNTER.labels(
                tenant_id=context.tenant_id,
                category=CostCategory.UPSTREAM_API.value
            ).inc(float(total_cost))
            
            await self._update_realtime_metrics(context.tenant_id, total_cost, CostCategory.UPSTREAM_API)
            
            return total_cost
            
        except Exception as e:
            self.logger.error("Failed to track API call", error=str(e), exc_info=True)
            return Decimal('0')
    
    async def get_cost_metrics(
        self,
        tenant_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> CostMetrics:
        """
        Get comprehensive cost metrics for a time period.
        
        Args:
            tenant_id: Optional tenant filter
            start_time: Period start (default: last 24h)
            end_time: Period end (default: now)
            
        Returns:
            Cost metrics summary
        """
        if not start_time:
            start_time = datetime.now(timezone.utc) - timedelta(hours=24)
        if not end_time:
            end_time = datetime.now(timezone.utc)
            
        try:
            async with get_database() as db:
                # Base query
                query = select(
                    func.sum(CostRecord.total_cost).label('total_cost'),
                    func.sum(CostRecord.usage_amount).label('total_usage'),
                    CostRecord.category,
                    CostRecord.tenant_id
                ).where(
                    and_(
                        CostRecord.created_at >= start_time,
                        CostRecord.created_at <= end_time
                    )
                )
                
                if tenant_id:
                    query = query.where(CostRecord.tenant_id == tenant_id)
                
                query = query.group_by(CostRecord.category, CostRecord.tenant_id)
                
                result = await db.execute(query)
                rows = result.fetchall()
                
                # Aggregate results
                total_cost = Decimal('0')
                cost_by_category = {}
                cost_by_tenant = {}
                
                # Token and query counters
                total_tokens = 0
                total_vector_queries = 0
                total_api_calls = 0
                
                for row in rows:
                    cost = row.total_cost or Decimal('0')
                    category = row.category
                    tenant = row.tenant_id
                    usage = row.total_usage or 0
                    
                    total_cost += cost
                    cost_by_category[category] = cost_by_category.get(category, Decimal('0')) + cost  
                    cost_by_tenant[tenant] = cost_by_tenant.get(tenant, Decimal('0')) + cost
                    
                    # Count usage by category
                    if category == CostCategory.LLM_TOKENS.value:
                        total_tokens += int(usage)
                    elif category == CostCategory.VECTOR_QUERIES.value:
                        total_vector_queries += int(usage)
                    elif category == CostCategory.UPSTREAM_API.value:
                        total_api_calls += int(usage)
                
                # Calculate cache hit rate
                cache_hit_rate = await self._calculate_cache_hit_rate(tenant_id, start_time, end_time)
                
                # Calculate average execution time
                avg_execution_time = await self._calculate_avg_execution_time(tenant_id, start_time, end_time)
                
                return CostMetrics(
                    total_cost=total_cost,
                    cost_by_category={k: v for k, v in cost_by_category.items()},
                    cost_by_tenant={k: v for k, v in cost_by_tenant.items()},
                    total_tokens=total_tokens,
                    total_vector_queries=total_vector_queries,
                    total_api_calls=total_api_calls,
                    cache_hit_rate=cache_hit_rate,
                    avg_execution_time_ms=avg_execution_time,
                    period_start=start_time,
                    period_end=end_time
                )
                
        except Exception as e:
            self.logger.error("Failed to get cost metrics", error=str(e), exc_info=True)
            # Return empty metrics
            return CostMetrics(
                total_cost=Decimal('0'),
                cost_by_category={},
                cost_by_tenant={},
                total_tokens=0,
                total_vector_queries=0,
                total_api_calls=0,
                cache_hit_rate=0.0,
                avg_execution_time_ms=0.0,
                period_start=start_time,
                period_end=end_time
            )
    
    async def get_tenant_costs(
        self,
        tenant_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> TenantCostStats:
        """Get detailed cost statistics for a specific tenant."""
        if not start_time:
            start_time = datetime.now(timezone.utc) - timedelta(hours=24)
        if not end_time:
            end_time = datetime.now(timezone.utc)
            
        try:
            async with get_database() as db:
                query = select(
                    func.sum(CostRecord.total_cost).label('total_cost'),
                    func.sum(CostRecord.usage_amount).label('total_usage'),
                    func.avg(CostRecord.execution_time_ms).label('avg_execution_time'),
                    func.sum(func.case((CostRecord.cache_hit == True, 1), else_=0)).label('cache_hits'),
                    func.count().label('total_operations'),
                    CostRecord.category
                ).where(
                    and_(
                        CostRecord.tenant_id == tenant_id,
                        CostRecord.created_at >= start_time,
                        CostRecord.created_at <= end_time
                    )
                ).group_by(CostRecord.category)
                
                result = await db.execute(query)
                rows = result.fetchall()
                
                # Initialize stats
                stats = TenantCostStats(
                    tenant_id=tenant_id,
                    total_cost=Decimal('0')
                )
                
                total_operations = 0
                total_cache_hits = 0
                execution_times = []
                
                for row in rows:
                    cost = row.total_cost or Decimal('0')
                    category = row.category
                    usage = row.total_usage or 0
                    operations = row.total_operations or 0
                    cache_hits = row.cache_hits or 0
                    avg_time = row.avg_execution_time or 0
                    
                    stats.total_cost += cost
                    total_operations += operations
                    total_cache_hits += cache_hits
                    
                    if avg_time:
                        execution_times.append(avg_time)
                    
                    # Category-specific assignments
                    if category == CostCategory.LLM_TOKENS.value:
                        stats.llm_cost = cost
                        stats.total_tokens = int(usage)
                    elif category == CostCategory.EMBEDDINGS.value:
                        stats.embeddings_cost = cost
                    elif category == CostCategory.VECTOR_QUERIES.value:
                        stats.vector_queries_cost = cost
                        stats.total_queries = int(usage)
                    elif category == CostCategory.UPSTREAM_API.value:
                        stats.api_cost = cost
                        stats.total_api_calls = int(usage)
                
                # Calculate averages
                if total_operations > 0:
                    stats.cache_hit_rate = (total_cache_hits / total_operations) * 100
                    
                if execution_times:
                    stats.avg_response_time_ms = sum(execution_times) / len(execution_times)
                
                # Check budget status
                budget = await self._get_tenant_budget(tenant_id)
                if budget:
                    stats.budget_amount = budget.budget_amount
                    stats.budget_utilization = float(stats.total_cost / budget.budget_amount) * 100
                    stats.is_over_budget = stats.total_cost > budget.budget_amount
                
                return stats
                
        except Exception as e:
            self.logger.error("Failed to get tenant costs", error=str(e), exc_info=True)
            return TenantCostStats(tenant_id=tenant_id, total_cost=Decimal('0'))
    
    @asynccontextmanager
    async def track_workflow(self, context: UsageContext):
        """
        Context manager for tracking complete workflow costs.
        
        Usage:
            async with cost_tracker.track_workflow(context) as tracker:
                # ... perform operations
                await tracker.track_llm_usage(...)
        """
        workflow_id = context.workflow_id or str(uuid.uuid4())
        start_time = time.time()
        
        # Create workflow context
        workflow_context = UsageContext(
            tenant_id=context.tenant_id,
            operation_id=context.operation_id,
            workflow_id=workflow_id,
            agent_name=context.agent_name,
            user_id=context.user_id,
            session_id=context.session_id,
            tags=context.tags
        )
        
        try:
            yield self
        finally:
            execution_time = int((time.time() - start_time) * 1000)
            self.logger.info(
                "Workflow tracking completed",
                workflow_id=workflow_id,
                tenant_id=context.tenant_id,
                execution_time_ms=execution_time
            )
    
    # Private helper methods
    
    async def _save_cost_record(self, record: CostRecord):
        """Save cost record to TimescaleDB."""
        try:
            async with get_database() as db:
                db.add(record)
                await db.commit()
        except Exception as e:
            self.logger.error("Failed to save cost record", error=str(e), exc_info=True)
    
    async def _update_realtime_metrics(self, tenant_id: str, cost: Decimal, category: CostCategory):
        """Update real-time cost metrics in Redis."""
        try:
            redis = await get_redis()
            key = f"{self._cache_key_prefix}:realtime:{tenant_id}:{category.value}"
            await redis.incrbyfloat(key, float(cost))
            await redis.expire(key, 3600)  # 1 hour expiry
        except Exception as e:
            self.logger.error("Failed to update realtime metrics", error=str(e))
    
    async def _calculate_cache_hit_rate(
        self, 
        tenant_id: Optional[str],
        start_time: datetime,
        end_time: datetime
    ) -> float:
        """Calculate cache hit rate for the period."""
        try:
            async with get_database() as db:
                query = select(
                    func.sum(func.case((CostRecord.cache_hit == True, 1), else_=0)).label('hits'),
                    func.count().label('total')
                ).where(
                    and_(
                        CostRecord.created_at >= start_time,
                        CostRecord.created_at <= end_time
                    )
                )
                
                if tenant_id:
                    query = query.where(CostRecord.tenant_id == tenant_id)
                
                result = await db.execute(query)
                row = result.fetchone()
                
                if row and row.total > 0:
                    return (row.hits / row.total) * 100
                return 0.0
                
        except Exception as e:
            self.logger.error("Failed to calculate cache hit rate", error=str(e))
            return 0.0
    
    async def _calculate_avg_execution_time(
        self,
        tenant_id: Optional[str],
        start_time: datetime,
        end_time: datetime
    ) -> float:
        """Calculate average execution time for the period."""
        try:
            async with get_database() as db:
                query = select(
                    func.avg(CostRecord.execution_time_ms)
                ).where(
                    and_(
                        CostRecord.created_at >= start_time,
                        CostRecord.created_at <= end_time,
                        CostRecord.execution_time_ms.is_not(None)
                    )
                )
                
                if tenant_id:
                    query = query.where(CostRecord.tenant_id == tenant_id)
                
                result = await db.execute(query)
                avg_time = result.scalar()
                
                return float(avg_time) if avg_time else 0.0
                
        except Exception as e:
            self.logger.error("Failed to calculate avg execution time", error=str(e))
            return 0.0
    
    async def _get_tenant_budget(self, tenant_id: str) -> Optional[CostBudget]:
        """Get active budget for tenant."""
        try:
            async with get_database() as db:
                query = select(CostBudget).where(
                    and_(
                        CostBudget.tenant_id == tenant_id,
                        CostBudget.is_active == True,
                        CostBudget.category.is_(None)  # Overall budget
                    )
                ).order_by(desc(CostBudget.created_at)).limit(1)
                
                result = await db.execute(query)
                return result.scalar_one_or_none()
                
        except Exception as e:
            self.logger.error("Failed to get tenant budget", error=str(e))
            return None


# Global cost tracker instance
cost_tracker = CostTracker()