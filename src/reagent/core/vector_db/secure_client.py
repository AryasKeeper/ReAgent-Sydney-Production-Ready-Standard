"""
Secure Weaviate Client with Multi-Tenant Access Control

Production-ready Weaviate client wrapper that enforces security policies,
tenant isolation, and comprehensive audit logging for all vector operations.
"""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from datetime import datetime
from contextlib import asynccontextmanager

import weaviate
from weaviate.auth import AuthApiKey
from weaviate.exceptions import WeaviateBaseError

from .client import WeaviateClient, VectorSearchResult, SearchQuery
from .security import (
    WeaviateSecurityManager, 
    TenantAccessPolicy, 
    AccessLevel,
    get_security_manager
)
from ...config.settings import settings
from ...utils.logging import get_reagent_logger
from ...core.exceptions import SecurityError, UnauthorizedError

logger = get_reagent_logger("weaviate.secure_client")


@dataclass
class SecureSearchQuery(SearchQuery):
    """Extended search query with security context."""
    
    tenant_id: str
    user_id: str
    api_key: str


class SecureWeaviateClient(WeaviateClient):
    """
    Security-enhanced Weaviate client with comprehensive access control.
    
    Provides all standard Weaviate operations with:
    - Multi-tenant data isolation
    - Role-based access control
    - API key authentication
    - Security audit logging
    - Query filtering and validation
    """
    
    def __init__(self, settings=None):
        super().__init__(settings)
        self.security_manager = get_security_manager()
        self._active_policy: Optional[TenantAccessPolicy] = None
    
    @asynccontextmanager
    async def secure_context(self, api_key: str, ip_address: Optional[str] = None):
        """
        Create secure context with validated access policy.
        
        Args:
            api_key: Weaviate API key for authentication
            ip_address: Client IP address for audit logging
            
        Yields:
            Validated access policy
            
        Raises:
            UnauthorizedError: If API key is invalid
            SecurityError: If security validation fails
        """
        # Validate API key and get access policy
        policy = await self.security_manager.validate_api_key(api_key)
        if not policy:
            raise UnauthorizedError("Invalid or expired Weaviate API key")
        
        # Store policy for request context
        self._active_policy = policy
        
        try:
            # Log context creation
            await self.security_manager._log_security_event(
                policy.tenant_id,
                policy.user_id,
                "CONTEXT_CREATED",
                "weaviate_client",
                True,
                ip_address=ip_address,
                metadata={"role": policy.role.value}
            )
            
            yield policy
            
        except Exception as e:
            # Log security error
            await self.security_manager._log_security_event(
                policy.tenant_id,
                policy.user_id,
                "CONTEXT_ERROR",
                "weaviate_client",
                False,
                ip_address=ip_address,
                error_message=str(e)
            )
            raise
            
        finally:
            self._active_policy = None
    
    def _require_policy(self) -> TenantAccessPolicy:
        """Require active security policy."""
        if not self._active_policy:
            raise SecurityError("No active security context. Use secure_context() first.")
        return self._active_policy
    
    async def secure_create_schema(self, schema: Dict[str, Any]) -> bool:
        """Create schema with security validation."""
        policy = self._require_policy()
        
        # Check admin access
        if not await self.security_manager.check_access(
            policy, AccessLevel.ADMIN, schema.get("class", "unknown")
        ):
            raise UnauthorizedError("Insufficient permissions to create schema")
        
        # Add tenant isolation to schema
        if "properties" not in schema:
            schema["properties"] = []
        
        # Ensure tenant_id property exists
        tenant_prop_exists = any(
            prop.get("name") == "tenant_id" 
            for prop in schema["properties"]
        )
        
        if not tenant_prop_exists:
            schema["properties"].append({
                "name": "tenant_id",
                "dataType": ["text"],
                "description": "Tenant identifier for multi-tenant isolation"
            })
        
        # Call parent method
        result = await super().create_schema(schema)
        
        # Log schema creation
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "SCHEMA_CREATED",
            schema.get("class", "unknown"),
            result,
            metadata={"schema": schema}
        )
        
        return result
    
    async def secure_insert_object(
        self,
        class_name: str,
        properties: Dict[str, Any],
        vector: Optional[List[float]] = None,
        object_id: Optional[str] = None
    ) -> Optional[str]:
        """Insert object with security validation and tenant isolation."""
        policy = self._require_policy()
        
        # Check write access
        if not await self.security_manager.check_access(
            policy, AccessLevel.WRITE, class_name, object_id
        ):
            raise UnauthorizedError(f"Insufficient permissions to write to {class_name}")
        
        # Enforce tenant isolation
        properties["tenant_id"] = policy.tenant_id
        
        # Validate object data
        if not self.security_manager.validate_object_access(
            policy, properties, AccessLevel.WRITE
        ):
            raise SecurityError("Object validation failed")
        
        # Call parent method
        result = await super().insert_object(class_name, properties, vector, object_id)
        
        # Log insertion
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "OBJECT_INSERTED",
            f"{class_name}:{result or object_id}",
            result is not None,
            metadata={"class": class_name, "has_vector": vector is not None}
        )
        
        return result
    
    async def secure_batch_insert_objects(
        self,
        class_name: str,
        objects: List[Dict[str, Any]],
        vectors: Optional[List[List[float]]] = None,
        batch_size: int = 100
    ) -> List[str]:
        """Batch insert objects with security validation."""
        policy = self._require_policy()
        
        # Check write access
        if not await self.security_manager.check_access(
            policy, AccessLevel.WRITE, class_name
        ):
            raise UnauthorizedError(f"Insufficient permissions to write to {class_name}")
        
        # Enforce tenant isolation on all objects
        for obj in objects:
            obj["tenant_id"] = policy.tenant_id
            
            # Validate each object
            if not self.security_manager.validate_object_access(
                policy, obj, AccessLevel.WRITE
            ):
                raise SecurityError(f"Object validation failed: {obj.get('id', 'unknown')}")
        
        # Call parent method
        result = await super().batch_insert_objects(class_name, objects, vectors, batch_size)
        
        # Log batch insertion
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "BATCH_INSERTED",
            f"{class_name}",
            len(result) > 0,
            metadata={
                "class": class_name,
                "object_count": len(objects),
                "inserted_count": len(result),
                "has_vectors": vectors is not None
            }
        )
        
        return result
    
    async def secure_update_object(
        self,
        class_name: str,
        object_id: str,
        properties: Dict[str, Any],
        vector: Optional[List[float]] = None
    ) -> bool:
        """Update object with security validation."""
        policy = self._require_policy()
        
        # Check write access
        if not await self.security_manager.check_access(
            policy, AccessLevel.WRITE, class_name, object_id
        ):
            raise UnauthorizedError(f"Insufficient permissions to update {class_name}:{object_id}")
        
        # Get existing object to validate tenant ownership
        existing_obj = await super().get_object(class_name, object_id)
        if not existing_obj:
            raise SecurityError(f"Object not found: {class_name}:{object_id}")
        
        # Validate tenant ownership
        existing_properties = existing_obj.get("properties", {})
        if not self.security_manager.validate_object_access(
            policy, existing_properties, AccessLevel.WRITE
        ):
            raise UnauthorizedError("Cannot modify object from different tenant")
        
        # Ensure tenant_id is preserved
        properties["tenant_id"] = policy.tenant_id
        
        # Call parent method
        result = await super().update_object(class_name, object_id, properties, vector)
        
        # Log update
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "OBJECT_UPDATED",
            f"{class_name}:{object_id}",
            result,
            metadata={"class": class_name, "has_vector": vector is not None}
        )
        
        return result
    
    async def secure_delete_object(self, class_name: str, object_id: str) -> bool:
        """Delete object with security validation."""
        policy = self._require_policy()
        
        # Check delete access
        if not await self.security_manager.check_access(
            policy, AccessLevel.DELETE, class_name, object_id
        ):
            raise UnauthorizedError(f"Insufficient permissions to delete {class_name}:{object_id}")
        
        # Get existing object to validate tenant ownership
        existing_obj = await super().get_object(class_name, object_id)
        if not existing_obj:
            # Object doesn't exist, consider it successful
            return True
        
        # Validate tenant ownership
        existing_properties = existing_obj.get("properties", {})
        if not self.security_manager.validate_object_access(
            policy, existing_properties, AccessLevel.DELETE
        ):
            raise UnauthorizedError("Cannot delete object from different tenant")
        
        # Call parent method
        result = await super().delete_object(class_name, object_id)
        
        # Log deletion
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "OBJECT_DELETED",
            f"{class_name}:{object_id}",
            result,
            metadata={"class": class_name}
        )
        
        return result
    
    async def secure_get_object(
        self,
        class_name: str,
        object_id: str,
        additional_properties: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """Get object with security validation."""
        policy = self._require_policy()
        
        # Check read access
        if not await self.security_manager.check_access(
            policy, AccessLevel.READ, class_name, object_id
        ):
            raise UnauthorizedError(f"Insufficient permissions to read {class_name}:{object_id}")
        
        # Call parent method
        result = await super().get_object(class_name, object_id, additional_properties)
        
        if result:
            # Validate tenant ownership
            properties = result.get("properties", {})
            if not self.security_manager.validate_object_access(
                policy, properties, AccessLevel.READ
            ):
                # Log unauthorized access attempt
                await self.security_manager._log_security_event(
                    policy.tenant_id,
                    policy.user_id,
                    "UNAUTHORIZED_READ",
                    f"{class_name}:{object_id}",
                    False,
                    error_message="Cross-tenant access blocked"
                )
                return None
        
        # Log read access
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "OBJECT_READ",
            f"{class_name}:{object_id}",
            result is not None,
            metadata={"class": class_name}
        )
        
        return result
    
    async def secure_vector_search(self, query: SecureSearchQuery) -> List[VectorSearchResult]:
        """Perform secure vector search with tenant isolation."""
        policy = self._require_policy()
        
        # Validate API key matches context
        if query.api_key and policy.tenant_id != query.tenant_id:
            raise SecurityError("API key does not match search context")
        
        # Check read access
        if not await self.security_manager.check_access(
            policy, AccessLevel.READ, query.class_name
        ):
            raise UnauthorizedError(f"Insufficient permissions to search {query.class_name}")
        
        # Add tenant isolation filter
        tenant_filter = self.security_manager.create_secure_query_filter(
            policy, query.where_filter
        )
        
        # Create modified query with security filters
        secure_query = SearchQuery(
            vector=query.vector,
            class_name=query.class_name,
            limit=query.limit,
            where_filter=tenant_filter,
            certainty=query.certainty,
            distance=query.distance,
            additional_properties=query.additional_properties
        )
        
        # Call parent method
        results = await super().vector_search(secure_query)
        
        # Log search
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "VECTOR_SEARCH",
            query.class_name,
            True,
            metadata={
                "class": query.class_name,
                "limit": query.limit,
                "results_count": len(results),
                "has_filter": query.where_filter is not None
            }
        )
        
        return results
    
    async def secure_hybrid_search(
        self,
        class_name: str,
        query_text: str,
        query_vector: Optional[List[float]] = None,
        alpha: float = 0.5,
        limit: int = 10,
        where_filter: Optional[Dict[str, Any]] = None
    ) -> List[VectorSearchResult]:
        """Perform secure hybrid search with tenant isolation."""
        policy = self._require_policy()
        
        # Check read access
        if not await self.security_manager.check_access(
            policy, AccessLevel.READ, class_name
        ):
            raise UnauthorizedError(f"Insufficient permissions to search {class_name}")
        
        # Add tenant isolation filter
        tenant_filter = self.security_manager.create_secure_query_filter(
            policy, where_filter
        )
        
        # Call parent method with security filter
        results = await super().hybrid_search(
            class_name, query_text, query_vector, alpha, limit, tenant_filter
        )
        
        # Log search
        await self.security_manager._log_security_event(
            policy.tenant_id,
            policy.user_id,
            "HYBRID_SEARCH",
            class_name,
            True,
            metadata={
                "class": class_name,
                "query_text": query_text[:100],  # Truncate for privacy
                "alpha": alpha,
                "limit": limit,
                "results_count": len(results)
            }
        )
        
        return results
    
    async def secure_get_object_count(self, class_name: str) -> int:
        """Get tenant-specific object count."""
        policy = self._require_policy()
        
        # Check read access
        if not await self.security_manager.check_access(
            policy, AccessLevel.READ, class_name
        ):
            raise UnauthorizedError(f"Insufficient permissions to count {class_name}")
        
        try:
            # Query with tenant filter
            result = (
                self._client.query
                .aggregate(class_name)
                .with_where(self.security_manager._get_tenant_filters(policy.tenant_id))
                .with_meta_count()
                .do()
            )
            
            count = result["data"]["Aggregate"][class_name][0]["meta"]["count"]
            
            # Log count query
            await self.security_manager._log_security_event(
                policy.tenant_id,
                policy.user_id,
                "COUNT_QUERY",
                class_name,
                True,
                metadata={"class": class_name, "count": count}
            )
            
            return count
            
        except WeaviateBaseError as e:
            self.logger.error(f"Failed to get secure object count: {e}")
            return 0
    
    async def get_tenant_security_summary(self) -> Dict[str, Any]:
        """Get security summary for current tenant."""
        policy = self._require_policy()
        return self.security_manager.get_security_summary(policy.tenant_id)
    
    async def get_tenant_security_events(
        self,
        limit: int = 100,
        action_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get security audit events for current tenant."""
        policy = self._require_policy()
        
        events = await self.security_manager.get_security_events(
            policy.tenant_id,
            action_filter=action_filter,
            limit=limit
        )
        
        return [
            {
                "event_id": event.event_id,
                "timestamp": event.timestamp.isoformat(),
                "action": event.action,
                "resource": event.resource,
                "success": event.success,
                "user_id": event.user_id,
                "error_message": event.error_message,
                "metadata": event.metadata
            }
            for event in events
        ]


# Global secure client instance
_secure_client: Optional[SecureWeaviateClient] = None


async def get_secure_weaviate_client() -> SecureWeaviateClient:
    """Get or create global secure Weaviate client instance."""
    global _secure_client
    
    if _secure_client is None:
        _secure_client = SecureWeaviateClient()
        await _secure_client.connect()
    
    return _secure_client


async def close_secure_weaviate_client() -> None:
    """Close global secure Weaviate client."""
    global _secure_client
    
    if _secure_client:
        await _secure_client.disconnect()
        _secure_client = None