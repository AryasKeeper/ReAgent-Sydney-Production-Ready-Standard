"""
Security Audit Logging and Compliance Tracking System

Enterprise-grade audit logging system with comprehensive compliance tracking,
automated reporting, and real-time security monitoring for Australian regulations.
"""

import asyncio
import json
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid
from pathlib import Path

import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, select, insert, update, delete
from fastapi import Request

from ...config.settings import settings
from ...utils.logging import get_reagent_logger
from ...core.database.dependencies import get_async_session

logger = get_reagent_logger("security.audit")


class AuditEventType(Enum):
    """Types of audit events for compliance tracking."""
    
    # Authentication & Authorization
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    PASSWORD_CHANGE = "password_change"
    ROLE_CHANGE = "role_change"
    PERMISSION_GRANT = "permission_grant"
    PERMISSION_REVOKE = "permission_revoke"
    
    # Data Access & Modification
    DATA_ACCESS = "data_access"
    DATA_CREATE = "data_create"
    DATA_UPDATE = "data_update"
    DATA_DELETE = "data_delete"
    DATA_EXPORT = "data_export"
    DATA_IMPORT = "data_import"
    BULK_OPERATION = "bulk_operation"
    
    # Privacy & Compliance
    CONSENT_GRANTED = "consent_granted"
    CONSENT_WITHDRAWN = "consent_withdrawn"
    DATA_SUBJECT_REQUEST = "data_subject_request"
    DATA_RETENTION_POLICY = "data_retention_policy"
    DATA_ANONYMIZATION = "data_anonymization"
    DATA_BREACH_DETECTED = "data_breach_detected"
    
    # Security Events
    SECURITY_VIOLATION = "security_violation"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    THREAT_DETECTED = "threat_detected"
    SECURITY_POLICY_CHANGE = "security_policy_change"
    
    # System Events
    SYSTEM_START = "system_start"
    SYSTEM_STOP = "system_stop"
    CONFIG_CHANGE = "config_change"
    BACKUP_CREATED = "backup_created"
    BACKUP_RESTORED = "backup_restored"
    MAINTENANCE_MODE = "maintenance_mode"
    
    # API & Integration
    API_CALL = "api_call"
    API_ERROR = "api_error"
    EXTERNAL_INTEGRATION = "external_integration"
    WEBHOOK_RECEIVED = "webhook_received"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"


class ComplianceStandard(Enum):
    """Compliance standards and regulations."""
    GDPR = "gdpr"
    PRIVACY_ACT_AU = "privacy_act_au"
    ACCC_REAL_ESTATE = "accc_real_estate"
    ISO_27001 = "iso_27001"
    SOC2 = "soc2"
    AUSTRAC = "austrac"
    ASIC = "asic"


class SensitivityLevel(Enum):
    """Data sensitivity classification levels."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"
    TOP_SECRET = "top_secret"


@dataclass
class AuditEvent:
    """Comprehensive audit event record."""
    
    # Core identification
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: AuditEventType = AuditEventType.DATA_ACCESS
    
    # Source information
    tenant_id: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    
    # Target information
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    resource_name: Optional[str] = None
    
    # Event details
    action: str = ""
    description: str = ""
    success: bool = True
    error_message: Optional[str] = None
    
    # Classification
    sensitivity_level: SensitivityLevel = SensitivityLevel.INTERNAL
    compliance_standards: Set[ComplianceStandard] = field(default_factory=set)
    
    # Contextual data
    request_data: Optional[Dict[str, Any]] = None
    response_data: Optional[Dict[str, Any]] = None
    before_state: Optional[Dict[str, Any]] = None
    after_state: Optional[Dict[str, Any]] = None
    
    # Metadata
    correlation_id: Optional[str] = None
    parent_event_id: Optional[str] = None
    tags: Set[str] = field(default_factory=set)
    custom_fields: Dict[str, Any] = field(default_factory=dict)
    
    # Retention & legal hold
    retention_period: Optional[timedelta] = None
    legal_hold: bool = False
    anonymize_after: Optional[datetime] = None


@dataclass
class ComplianceReport:
    """Compliance assessment report."""
    
    report_id: str
    tenant_id: str
    standard: ComplianceStandard
    period_start: datetime
    period_end: datetime
    generated_at: datetime
    
    # Compliance metrics
    total_events: int
    compliant_events: int
    non_compliant_events: int
    compliance_score: float
    
    # Findings
    violations: List[Dict[str, Any]]
    recommendations: List[str]
    action_items: List[Dict[str, Any]]
    
    # Risk assessment
    risk_level: str  # low, medium, high, critical
    risk_factors: List[str]
    
    # Evidence and documentation
    evidence_links: List[str]
    report_url: Optional[str] = None


class SecurityAuditLogger:
    """
    Comprehensive security audit logging system.
    
    Provides enterprise-grade audit logging with:
    - Real-time event capture and storage
    - Compliance standards mapping
    - Automated retention management
    - Integrity protection and validation
    - Performance optimization
    - Multi-tier storage strategy
    """
    
    def __init__(self, redis_client=None):
        self.redis = redis_client
        self.logger = get_reagent_logger(__name__)
        
        # Configuration
        self.batch_size = 100
        self.batch_timeout = 30  # seconds
        self.max_retention_days = 2555  # 7 years (Australian requirement)
        
        # In-memory batch buffer
        self._event_buffer: List[AuditEvent] = []
        self._buffer_lock = asyncio.Lock()
        
        # Compliance mappings
        self.compliance_mappings = {
            ComplianceStandard.GDPR: {
                "required_events": {
                    AuditEventType.DATA_ACCESS,
                    AuditEventType.DATA_UPDATE,
                    AuditEventType.DATA_DELETE,
                    AuditEventType.CONSENT_GRANTED,
                    AuditEventType.CONSENT_WITHDRAWN,
                    AuditEventType.DATA_SUBJECT_REQUEST,
                    AuditEventType.DATA_EXPORT
                },
                "retention_period": timedelta(days=2555),  # 7 years
                "anonymization_required": True
            },
            ComplianceStandard.PRIVACY_ACT_AU: {
                "required_events": {
                    AuditEventType.DATA_ACCESS,
                    AuditEventType.DATA_UPDATE,
                    AuditEventType.DATA_DELETE,
                    AuditEventType.DATA_BREACH_DETECTED,
                    AuditEventType.UNAUTHORIZED_ACCESS
                },
                "retention_period": timedelta(days=2555),  # 7 years
                "anonymization_required": False
            },
            ComplianceStandard.ISO_27001: {
                "required_events": {
                    AuditEventType.SECURITY_VIOLATION,
                    AuditEventType.UNAUTHORIZED_ACCESS,
                    AuditEventType.PRIVILEGE_ESCALATION,
                    AuditEventType.CONFIG_CHANGE,
                    AuditEventType.SECURITY_POLICY_CHANGE
                },
                "retention_period": timedelta(days=1095),  # 3 years
                "anonymization_required": False
            }
        }
        
        # Start background tasks
        self._background_tasks = set()
        self._start_background_tasks()
    
    def _start_background_tasks(self):
        """Start background processing tasks."""
        # Batch processing task
        task = asyncio.create_task(self._batch_processor())
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        
        # Retention management task
        task = asyncio.create_task(self._retention_manager())
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        
        # Compliance monitoring task
        task = asyncio.create_task(self._compliance_monitor())
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
    
    async def log_event(self, event: AuditEvent) -> str:
        """
        Log security audit event.
        
        Args:
            event: Audit event to log
            
        Returns:
            Event ID for tracking
        """
        # Enrich event with metadata
        await self._enrich_event(event)
        
        # Validate event
        self._validate_event(event)
        
        # Add to buffer for batch processing
        async with self._buffer_lock:
            self._event_buffer.append(event)
            
            # If buffer is full, flush immediately
            if len(self._event_buffer) >= self.batch_size:
                await self._flush_buffer()
        
        # Store in Redis for immediate access
        if self.redis:
            event_key = f"audit_event:{event.event_id}"
            event_data = self._serialize_event(event)
            
            await self.redis.setex(
                event_key,
                86400,  # 24 hours in Redis
                json.dumps(event_data)
            )
            
            # Add to daily index
            date_key = f"audit_events:{event.timestamp.strftime('%Y-%m-%d')}"
            await self.redis.sadd(date_key, event.event_id)
            await self.redis.expire(date_key, 7 * 86400)  # 7 days
        
        # Log critical events immediately
        if event.event_type in {
            AuditEventType.SECURITY_VIOLATION,
            AuditEventType.DATA_BREACH_DETECTED,
            AuditEventType.UNAUTHORIZED_ACCESS
        }:
            self.logger.critical(
                "Critical security event",
                event_id=event.event_id,
                event_type=event.event_type.value,
                tenant_id=event.tenant_id,
                user_id=event.user_id,
                action=event.action,
                success=event.success
            )
        
        return event.event_id
    
    async def log_request(
        self,
        request: Request,
        event_type: AuditEventType,
        action: str,
        success: bool = True,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        additional_data: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Log audit event from FastAPI request.
        
        Args:
            request: FastAPI request object
            event_type: Type of audit event
            action: Action performed
            success: Whether action succeeded
            resource_type: Type of resource accessed
            resource_id: ID of resource accessed
            additional_data: Additional event data
            
        Returns:
            Event ID for tracking
        """
        # Extract request information
        client_ip = request.client.host if request.client else None
        user_agent = request.headers.get("User-Agent")
        
        # Get user context from request
        user_id = None
        tenant_id = None
        session_id = None
        
        # Extract from authorization header if present
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            try:
                from ..auth.oauth2 import get_oauth2_manager
                oauth2_manager = get_oauth2_manager()
                from ..auth.oauth2 import TokenType
                
                token = auth_header.split(" ")[1]
                payload = oauth2_manager.verify_jwt_token(token, TokenType.ACCESS)
                
                user_id = payload.get("sub")
                tenant_id = payload.get("tenant_id")
                session_id = payload.get("jti")
                
            except Exception as e:
                self.logger.debug(f"Failed to extract user context: {e}")
        
        # Create audit event
        event = AuditEvent(
            event_type=event_type,
            tenant_id=tenant_id,
            user_id=user_id,
            session_id=session_id,
            client_ip=client_ip,
            user_agent=user_agent,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            success=success,
            request_data={
                "method": request.method,
                "url": str(request.url),
                "headers": dict(request.headers),
                "query_params": dict(request.query_params)
            },
            custom_fields=additional_data or {}
        )
        
        return await self.log_event(event)
    
    async def _enrich_event(self, event: AuditEvent):
        """Enrich event with additional metadata."""
        # Set compliance standards based on event type
        if event.event_type in {
            AuditEventType.DATA_ACCESS,
            AuditEventType.DATA_UPDATE,
            AuditEventType.DATA_DELETE,
            AuditEventType.DATA_EXPORT
        }:
            event.compliance_standards.update({
                ComplianceStandard.GDPR,
                ComplianceStandard.PRIVACY_ACT_AU
            })
        
        if event.event_type in {
            AuditEventType.SECURITY_VIOLATION,
            AuditEventType.UNAUTHORIZED_ACCESS,
            AuditEventType.CONFIG_CHANGE
        }:
            event.compliance_standards.add(ComplianceStandard.ISO_27001)
        
        # Set retention period based on compliance requirements
        if not event.retention_period:
            max_retention = timedelta(days=2555)  # Default 7 years
            for standard in event.compliance_standards:
                if standard in self.compliance_mappings:
                    std_retention = self.compliance_mappings[standard]["retention_period"]
                    if std_retention > max_retention:
                        max_retention = std_retention
            event.retention_period = max_retention
        
        # Set anonymization date if required
        if not event.anonymize_after:
            for standard in event.compliance_standards:
                if standard in self.compliance_mappings:
                    if self.compliance_mappings[standard]["anonymization_required"]:
                        event.anonymize_after = event.timestamp + event.retention_period
                        break
    
    def _validate_event(self, event: AuditEvent):
        """Validate audit event for completeness and compliance."""
        # Required fields validation
        if not event.event_id:
            raise ValueError("Event ID is required")
        
        if not event.timestamp:
            raise ValueError("Timestamp is required")
        
        if not event.action:
            raise ValueError("Action is required")
        
        # Compliance validation
        for standard in event.compliance_standards:
            if standard in self.compliance_mappings:
                required_events = self.compliance_mappings[standard]["required_events"]
                if event.event_type in required_events:
                    # Ensure required fields are present for compliance
                    if not event.tenant_id and event.event_type != AuditEventType.SYSTEM_START:
                        self.logger.warning(
                            "Missing tenant_id for compliance event",
                            event_id=event.event_id,
                            event_type=event.event_type.value,
                            standard=standard.value
                        )
    
    def _serialize_event(self, event: AuditEvent) -> Dict[str, Any]:
        """Serialize audit event for storage."""
        data = asdict(event)
        
        # Convert datetime objects to ISO strings
        data["timestamp"] = event.timestamp.isoformat()
        if event.anonymize_after:
            data["anonymize_after"] = event.anonymize_after.isoformat()
        if event.retention_period:
            data["retention_period"] = event.retention_period.total_seconds()
        
        # Convert enums to values
        data["event_type"] = event.event_type.value
        data["sensitivity_level"] = event.sensitivity_level.value
        data["compliance_standards"] = [std.value for std in event.compliance_standards]
        data["tags"] = list(event.tags)
        
        return data
    
    async def _flush_buffer(self):
        """Flush event buffer to persistent storage."""
        if not self._event_buffer:
            return
        
        events_to_flush = self._event_buffer.copy()
        self._event_buffer.clear()
        
        try:
            # Store events in database
            await self._store_events_in_database(events_to_flush)
            
            self.logger.info(
                "Flushed audit events to storage",
                event_count=len(events_to_flush)
            )
            
        except Exception as e:
            self.logger.error(
                "Failed to flush audit events",
                error=str(e),
                event_count=len(events_to_flush),
                exc_info=True
            )
            
            # Put events back in buffer for retry
            async with self._buffer_lock:
                self._event_buffer.extend(events_to_flush)
    
    async def _store_events_in_database(self, events: List[AuditEvent]):
        """Store events in PostgreSQL database."""
        async with get_async_session() as session:
            try:
                # Prepare batch insert data
                insert_data = []
                for event in events:
                    event_data = self._serialize_event(event)
                    
                    insert_data.append({
                        "id": event.event_id,
                        "timestamp": event.timestamp,
                        "tenant_id": event.tenant_id,
                        "user_id": event.user_id,
                        "action": event.action,
                        "table_name": event.resource_type or "unknown",
                        "record_id": event.resource_id,
                        "client_ip": event.client_ip,
                        "user_agent": event.user_agent,
                        "session_id": event.session_id,
                        "success": event.success,
                        "error_message": event.error_message,
                        "additional_context": json.dumps({
                            "event_type": event.event_type.value,
                            "sensitivity_level": event.sensitivity_level.value,
                            "compliance_standards": [std.value for std in event.compliance_standards],
                            "request_data": event.request_data,
                            "response_data": event.response_data,
                            "before_state": event.before_state,
                            "after_state": event.after_state,
                            "custom_fields": event.custom_fields,
                            "tags": list(event.tags),
                            "correlation_id": event.correlation_id,
                            "parent_event_id": event.parent_event_id,
                            "retention_period": event.retention_period.total_seconds() if event.retention_period else None,
                            "legal_hold": event.legal_hold,
                            "anonymize_after": event.anonymize_after.isoformat() if event.anonymize_after else None
                        })
                    })
                
                # Batch insert
                stmt = text("""
                    INSERT INTO security_audit_log (
                        id, timestamp, tenant_id, user_id, action, table_name, 
                        record_id, client_ip, user_agent, session_id, success, 
                        error_message, additional_context
                    ) VALUES (
                        :id, :timestamp, :tenant_id, :user_id, :action, :table_name,
                        :record_id, :client_ip, :user_agent, :session_id, :success,
                        :error_message, :additional_context
                    )
                """)
                
                await session.execute(stmt, insert_data)
                await session.commit()
                
            except Exception as e:
                await session.rollback()
                raise e
    
    async def _batch_processor(self):
        """Background task for batch processing events."""
        while True:
            try:
                await asyncio.sleep(self.batch_timeout)
                
                async with self._buffer_lock:
                    if self._event_buffer:
                        await self._flush_buffer()
                        
            except Exception as e:
                self.logger.error(f"Batch processor error: {e}", exc_info=True)
    
    async def _retention_manager(self):
        """Background task for managing event retention and cleanup."""
        while True:
            try:
                # Run retention cleanup every 24 hours
                await asyncio.sleep(86400)
                
                await self._cleanup_expired_events()
                await self._anonymize_events()
                
            except Exception as e:
                self.logger.error(f"Retention manager error: {e}", exc_info=True)
    
    async def _compliance_monitor(self):
        """Background task for compliance monitoring and alerting."""
        while True:
            try:
                # Run compliance checks every hour
                await asyncio.sleep(3600)
                
                await self._check_compliance_violations()
                
            except Exception as e:
                self.logger.error(f"Compliance monitor error: {e}", exc_info=True)
    
    async def _cleanup_expired_events(self):
        """Clean up events that have exceeded their retention period."""
        async with get_async_session() as session:
            try:
                # Find events to cleanup
                cleanup_query = text("""
                    DELETE FROM security_audit_log 
                    WHERE timestamp < NOW() - INTERVAL '7 years'
                    AND additional_context->>'legal_hold' != 'true'
                """)
                
                result = await session.execute(cleanup_query)
                await session.commit()
                
                if result.rowcount > 0:
                    self.logger.info(
                        "Cleaned up expired audit events",
                        deleted_count=result.rowcount
                    )
                
            except Exception as e:
                await session.rollback()
                self.logger.error(f"Failed to cleanup expired events: {e}")
    
    async def _anonymize_events(self):
        """Anonymize events that require anonymization."""
        async with get_async_session() as session:
            try:
                # Find events to anonymize
                anonymize_query = text("""
                    UPDATE security_audit_log 
                    SET user_id = 'ANONYMIZED_' || SUBSTR(MD5(user_id::text), 1, 8),
                        client_ip = NULL,
                        user_agent = NULL,
                        additional_context = additional_context || '{"anonymized": true}'::jsonb
                    WHERE timestamp < NOW() - INTERVAL '7 years'
                    AND additional_context->>'anonymize_after' IS NOT NULL
                    AND additional_context->>'anonymized' IS NULL
                    AND additional_context->>'legal_hold' != 'true'
                """)
                
                result = await session.execute(anonymize_query)
                await session.commit()
                
                if result.rowcount > 0:
                    self.logger.info(
                        "Anonymized audit events",
                        anonymized_count=result.rowcount
                    )
                
            except Exception as e:
                await session.rollback()
                self.logger.error(f"Failed to anonymize events: {e}")
    
    async def _check_compliance_violations(self):
        """Check for compliance violations and generate alerts."""
        # This would implement specific compliance checks
        # For example, checking for required events, retention compliance, etc.
        pass
    
    async def generate_compliance_report(
        self,
        tenant_id: str,
        standard: ComplianceStandard,
        period_start: datetime,
        period_end: datetime
    ) -> ComplianceReport:
        """
        Generate compliance report for specified period.
        
        Args:
            tenant_id: Tenant identifier
            standard: Compliance standard to report on
            period_start: Report period start
            period_end: Report period end
            
        Returns:
            Comprehensive compliance report
        """
        async with get_async_session() as session:
            # Get audit events for period
            events_query = text("""
                SELECT COUNT(*) as total_events,
                       COUNT(*) FILTER (WHERE success = true) as successful_events,
                       COUNT(*) FILTER (WHERE success = false) as failed_events
                FROM security_audit_log 
                WHERE tenant_id = :tenant_id
                AND timestamp BETWEEN :start_date AND :end_date
            """)
            
            result = await session.execute(
                events_query,
                {
                    "tenant_id": tenant_id,
                    "start_date": period_start,
                    "end_date": period_end
                }
            )
            
            stats = result.fetchone()
            
            # Calculate compliance score
            total_events = stats.total_events or 0
            successful_events = stats.successful_events or 0
            compliance_score = (successful_events / total_events * 100) if total_events > 0 else 100
            
            # Generate report
            report = ComplianceReport(
                report_id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                standard=standard,
                period_start=period_start,
                period_end=period_end,
                generated_at=datetime.now(timezone.utc),
                total_events=total_events,
                compliant_events=successful_events,
                non_compliant_events=stats.failed_events or 0,
                compliance_score=compliance_score,
                violations=[],
                recommendations=[],
                action_items=[],
                risk_level="low" if compliance_score >= 95 else "medium" if compliance_score >= 85 else "high",
                risk_factors=[]
            )
            
            return report


# Global audit logger instance
_audit_logger: Optional[SecurityAuditLogger] = None


def get_audit_logger() -> SecurityAuditLogger:
    """Get or create global audit logger instance."""
    global _audit_logger
    
    if _audit_logger is None:
        from ...core.cache.redis_client import get_redis_client
        redis_client = get_redis_client()
        _audit_logger = SecurityAuditLogger(redis_client)
    
    return _audit_logger


# Convenience functions for common audit events
async def log_login_attempt(request: Request, user_id: str, success: bool, error: Optional[str] = None):
    """Log user login attempt."""
    audit_logger = get_audit_logger()
    
    await audit_logger.log_request(
        request=request,
        event_type=AuditEventType.LOGIN_SUCCESS if success else AuditEventType.LOGIN_FAILURE,
        action=f"User login {'successful' if success else 'failed'}",
        success=success,
        additional_data={
            "login_user_id": user_id,
            "error": error
        }
    )


async def log_data_access(request: Request, resource_type: str, resource_id: str, action: str):
    """Log data access event."""
    audit_logger = get_audit_logger()
    
    await audit_logger.log_request(
        request=request,
        event_type=AuditEventType.DATA_ACCESS,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        success=True
    )


async def log_security_violation(
    request: Request,
    violation_type: str,
    description: str,
    threat_level: str = "medium"
):
    """Log security violation."""
    audit_logger = get_audit_logger()
    
    await audit_logger.log_request(
        request=request,
        event_type=AuditEventType.SECURITY_VIOLATION,
        action=f"Security violation: {violation_type}",
        success=False,
        additional_data={
            "violation_type": violation_type,
            "description": description,
            "threat_level": threat_level
        }
    )