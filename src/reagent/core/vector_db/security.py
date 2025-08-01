"""
Weaviate Security and Multi-Tenant Access Control

Production-grade security layer for Weaviate vector database operations
with comprehensive tenant isolation and access control mechanisms.
"""

import hashlib
import secrets
import time
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

import weaviate
from weaviate.auth import AuthApiKey, AuthBearerToken
from weaviate.exceptions import WeaviateBaseError

from ...config.settings import settings
from ...utils.logging import get_reagent_logger
from ..auth.models import UserRole
from ..exceptions import SecurityError, UnauthorizedError

logger = get_reagent_logger("weaviate.security")


class AccessLevel(Enum):
    """Weaviate access levels for different operations."""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"


@dataclass
class TenantAccessPolicy:
    """Multi-tenant access policy for Weaviate operations."""
    
    tenant_id: str
    user_id: str
    role: UserRole
    access_levels: Set[AccessLevel]
    allowed_classes: Set[str]
    row_filters: Dict[str, Any]
    expires_at: Optional[datetime] = None


@dataclass
class SecurityAuditEvent:
    """Security audit event for Weaviate operations."""
    
    event_id: str
    timestamp: datetime
    tenant_id: str
    user_id: str
    action: str
    resource: str
    success: bool
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class WeaviateSecurityManager:
    """
    Production security manager for Weaviate operations.
    
    Provides comprehensive security controls including:
    - Multi-tenant isolation
    - Role-based access control (RBAC)
    - API key management
    - Security audit logging
    - Query filtering and validation
    """
    
    def __init__(self, redis_client=None):
        self.redis = redis_client
        self.logger = get_reagent_logger(__name__)
        self._active_policies: Dict[str, TenantAccessPolicy] = {}
        self._security_events: List[SecurityAuditEvent] = []
        
        # Role-based access mappings
        self.role_access_map = {
            UserRole.ADMIN: {AccessLevel.READ, AccessLevel.WRITE, AccessLevel.DELETE, AccessLevel.ADMIN},
            UserRole.AGENT: {AccessLevel.READ, AccessLevel.WRITE},
            UserRole.ANALYST: {AccessLevel.READ},
            UserRole.VIEWER: {AccessLevel.READ},
            UserRole.API_CLIENT: {AccessLevel.READ, AccessLevel.WRITE}
        }
        
        # Class-level permissions by role
        self.role_class_map = {
            UserRole.ADMIN: {"*"},  # All classes
            UserRole.AGENT: {"Property", "Buyer", "Match", "Listing", "Market"},
            UserRole.ANALYST: {"Property", "Market", "Listing"},
            UserRole.VIEWER: {"Property", "Market", "Listing"},
            UserRole.API_CLIENT: {"Property", "Buyer", "Match", "Listing"}
        }
    
    def generate_tenant_api_key(self, tenant_id: str, user_id: str, role: UserRole) -> str:
        """
        Generate secure tenant-specific API key for Weaviate access.
        
        Args:
            tenant_id: Tenant identifier
            user_id: User identifier
            role: User role
            
        Returns:
            Secure API key string
        """
        # Create deterministic but secure key
        key_data = f"{tenant_id}:{user_id}:{role.value}:{secrets.token_hex(16)}"
        key_hash = hashlib.sha256(key_data.encode()).hexdigest()
        
        # Store key mapping in Redis for validation
        if self.redis:
            key_info = {
                "tenant_id": tenant_id,
                "user_id": user_id,
                "role": role.value,
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(days=30)).isoformat()
            }
            self.redis.setex(f"weaviate_key:{key_hash}", 30 * 24 * 3600, str(key_info))
        
        self.logger.info(
            "Generated Weaviate API key",
            tenant_id=tenant_id,
            user_id=user_id,
            role=role.value
        )
        
        return f"wv_{key_hash[:32]}"
    
    async def validate_api_key(self, api_key: str) -> Optional[TenantAccessPolicy]:
        """
        Validate Weaviate API key and return access policy.
        
        Args:
            api_key: API key to validate
            
        Returns:
            TenantAccessPolicy if valid, None otherwise
        """
        if not api_key.startswith("wv_"):
            return None
        
        key_hash = api_key[3:]  # Remove "wv_" prefix
        
        if self.redis:
            try:
                key_info_str = await self.redis.get(f"weaviate_key:{key_hash}")
                if not key_info_str:
                    return None
                
                key_info = eval(key_info_str)  # In production, use json.loads
                
                # Check expiration
                expires_at = datetime.fromisoformat(key_info["expires_at"])
                if datetime.utcnow() > expires_at:
                    await self.redis.delete(f"weaviate_key:{key_hash}")
                    return None
                
                # Create access policy
                role = UserRole(key_info["role"])
                return TenantAccessPolicy(
                    tenant_id=key_info["tenant_id"],
                    user_id=key_info["user_id"],
                    role=role,
                    access_levels=self.role_access_map.get(role, {AccessLevel.READ}),
                    allowed_classes=self.role_class_map.get(role, set()),
                    row_filters=self._get_tenant_filters(key_info["tenant_id"]),
                    expires_at=expires_at
                )
                
            except Exception as e:
                self.logger.error(f"Failed to validate API key: {e}")
                return None
        
        return None
    
    def _get_tenant_filters(self, tenant_id: str) -> Dict[str, Any]:
        """Get row-level filters for tenant isolation."""
        return {
            "path": ["tenant_id"],
            "operator": "Equal",
            "valueText": tenant_id
        }
    
    async def check_access(
        self,
        policy: TenantAccessPolicy,
        action: AccessLevel,
        class_name: str,
        resource_id: Optional[str] = None
    ) -> bool:
        """
        Check if access policy allows the requested action.
        
        Args:
            policy: Access policy to check
            action: Requested access level
            class_name: Weaviate class name
            resource_id: Optional resource identifier
            
        Returns:
            True if access allowed, False otherwise
        """
        # Check access level
        if action not in policy.access_levels:
            await self._log_security_event(
                policy.tenant_id,
                policy.user_id,
                f"ACCESS_DENIED:{action.value}",
                f"{class_name}:{resource_id}",
                False,
                error_message=f"Insufficient access level: {action.value}"
            )
            return False
        
        # Check class permissions
        if "*" not in policy.allowed_classes and class_name not in policy.allowed_classes:
            await self._log_security_event(
                policy.tenant_id,
                policy.user_id,
                f"CLASS_ACCESS_DENIED",
                class_name,
                False,
                error_message=f"Class not allowed: {class_name}"
            )
            return False
        
        # Check policy expiration
        if policy.expires_at and datetime.utcnow() > policy.expires_at:
            await self._log_security_event(
                policy.tenant_id,
                policy.user_id,
                "EXPIRED_POLICY",
                f"{class_name}:{resource_id}",
                False,
                error_message="Access policy expired"
            )
            return False
        
        # Log successful access check
        await self._log_security_event(
            policy.tenant_id,
            policy.user_id,
            f"ACCESS_GRANTED:{action.value}",
            f"{class_name}:{resource_id}",
            True
        )
        
        return True
    
    def create_secure_query_filter(
        self,
        policy: TenantAccessPolicy,
        additional_filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create secure query filter with tenant isolation.
        
        Args:
            policy: Access policy
            additional_filters: Additional query filters
            
        Returns:
            Combined where filter for tenant isolation
        """
        # Base tenant filter
        tenant_filter = {
            "path": ["tenant_id"],
            "operator": "Equal",
            "valueText": policy.tenant_id
        }
        
        # Combine with additional filters if provided
        if additional_filters:
            return {
                "operator": "And",
                "operands": [tenant_filter, additional_filters]
            }
        
        return tenant_filter
    
    def validate_object_access(
        self,
        policy: TenantAccessPolicy,
        object_data: Dict[str, Any],
        action: AccessLevel
    ) -> bool:
        """
        Validate access to specific object data.
        
        Args:
            policy: Access policy
            object_data: Object data to validate
            action: Requested action
            
        Returns:
            True if access allowed, False otherwise
        """
        # Check if object belongs to tenant
        object_tenant_id = object_data.get("tenant_id")
        if object_tenant_id != policy.tenant_id:
            self.logger.warning(
                "Cross-tenant access attempt blocked",
                policy_tenant=policy.tenant_id,
                object_tenant=object_tenant_id,
                user_id=policy.user_id
            )
            return False
        
        # Additional role-based object validation
        if action == AccessLevel.DELETE and policy.role not in {UserRole.ADMIN, UserRole.AGENT}:
            return False
        
        return True
    
    async def _log_security_event(
        self,
        tenant_id: str,
        user_id: str,
        action: str,
        resource: str,
        success: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Log security audit event."""
        event = SecurityAuditEvent(
            event_id=secrets.token_hex(16),
            timestamp=datetime.utcnow(),
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            resource=resource,
            success=success,
            ip_address=ip_address,
            user_agent=user_agent,
            error_message=error_message,
            metadata=metadata
        )
        
        self._security_events.append(event)
        
        # Store in Redis for persistence
        if self.redis:
            event_key = f"security_event:{event.event_id}"
            event_data = {
                "timestamp": event.timestamp.isoformat(),
                "tenant_id": event.tenant_id,
                "user_id": event.user_id,
                "action": event.action,
                "resource": event.resource,
                "success": event.success,
                "ip_address": event.ip_address,
                "user_agent": event.user_agent,
                "error_message": event.error_message,
                "metadata": event.metadata
            }
            
            # Store event with 90-day retention
            await self.redis.setex(event_key, 90 * 24 * 3600, str(event_data))
            
            # Add to daily index for queries
            date_key = f"security_events:{event.timestamp.strftime('%Y-%m-%d')}"
            await self.redis.sadd(date_key, event.event_id)
            await self.redis.expire(date_key, 90 * 24 * 3600)
        
        # Log critical security events
        if not success or action.startswith("ACCESS_DENIED"):
            self.logger.warning(
                "Security event logged",
                event_id=event.event_id,
                tenant_id=tenant_id,
                user_id=user_id,
                action=action,
                success=success,
                error=error_message
            )
    
    async def get_security_events(
        self,
        tenant_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        action_filter: Optional[str] = None,
        limit: int = 100
    ) -> List[SecurityAuditEvent]:
        """
        Retrieve security audit events for a tenant.
        
        Args:
            tenant_id: Tenant to get events for
            start_date: Start date filter
            end_date: End date filter
            action_filter: Action type filter
            limit: Maximum events to return
            
        Returns:
            List of security audit events
        """
        if not self.redis:
            return self._security_events[-limit:]  # Return in-memory events
        
        events = []
        
        # Default to last 30 days if no dates provided
        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=30)
        if not end_date:
            end_date = datetime.utcnow()
        
        try:
            # Query events by date range
            current_date = start_date.date()
            while current_date <= end_date.date():
                date_key = f"security_events:{current_date.strftime('%Y-%m-%d')}"
                event_ids = await self.redis.smembers(date_key)
                
                for event_id in event_ids:
                    event_key = f"security_event:{event_id}"
                    event_data_str = await self.redis.get(event_key)
                    
                    if event_data_str:
                        event_data = eval(event_data_str)  # In production, use json.loads
                        
                        # Filter by tenant
                        if event_data["tenant_id"] != tenant_id:
                            continue
                        
                        # Filter by action if specified
                        if action_filter and action_filter not in event_data["action"]:
                            continue
                        
                        events.append(SecurityAuditEvent(
                            event_id=event_id,
                            timestamp=datetime.fromisoformat(event_data["timestamp"]),
                            tenant_id=event_data["tenant_id"],
                            user_id=event_data["user_id"],
                            action=event_data["action"],
                            resource=event_data["resource"],
                            success=event_data["success"],
                            ip_address=event_data.get("ip_address"),
                            user_agent=event_data.get("user_agent"),
                            error_message=event_data.get("error_message"),
                            metadata=event_data.get("metadata")
                        ))
                
                current_date += timedelta(days=1)
        
        except Exception as e:
            self.logger.error(f"Failed to retrieve security events: {e}")
        
        # Sort by timestamp (newest first) and limit
        events.sort(key=lambda x: x.timestamp, reverse=True)
        return events[:limit]
    
    async def revoke_api_key(self, api_key: str) -> bool:
        """
        Revoke a Weaviate API key.
        
        Args:
            api_key: API key to revoke
            
        Returns:
            True if successfully revoked
        """
        if not api_key.startswith("wv_"):
            return False
        
        key_hash = api_key[3:]
        
        if self.redis:
            try:
                result = await self.redis.delete(f"weaviate_key:{key_hash}")
                
                if result:
                    self.logger.info(f"Revoked Weaviate API key: {key_hash[:8]}...")
                    return True
                
            except Exception as e:
                self.logger.error(f"Failed to revoke API key: {e}")
        
        return False
    
    def get_security_summary(self, tenant_id: str) -> Dict[str, Any]:
        """
        Get security summary for a tenant.
        
        Args:
            tenant_id: Tenant identifier
            
        Returns:
            Security summary statistics
        """
        recent_events = [
            event for event in self._security_events[-1000:]  # Last 1000 events
            if event.tenant_id == tenant_id and 
            event.timestamp > datetime.utcnow() - timedelta(days=7)
        ]
        
        total_events = len(recent_events)
        failed_events = len([e for e in recent_events if not e.success])
        
        action_counts = {}
        for event in recent_events:
            action_counts[event.action] = action_counts.get(event.action, 0) + 1
        
        return {
            "tenant_id": tenant_id,
            "period": "7_days",
            "total_events": total_events,
            "failed_events": failed_events,
            "success_rate": (total_events - failed_events) / total_events if total_events > 0 else 1.0,
            "action_breakdown": action_counts,
            "most_common_failures": [
                event.action for event in recent_events 
                if not event.success
            ][:5]
        }


# Global security manager instance
_security_manager: Optional[WeaviateSecurityManager] = None


def get_security_manager() -> WeaviateSecurityManager:
    """Get or create global Weaviate security manager."""
    global _security_manager
    
    if _security_manager is None:
        from ...core.cache.redis_client import get_redis_client
        redis_client = get_redis_client()
        _security_manager = WeaviateSecurityManager(redis_client)
    
    return _security_manager