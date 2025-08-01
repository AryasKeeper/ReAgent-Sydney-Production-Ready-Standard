"""
ReAgent Cipher Memory Validation and Consistency Checking
Data integrity, validation rules, and consistency enforcement
"""

import json
import hashlib
from typing import Dict, List, Optional, Any, Tuple, Set
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
from sqlalchemy import and_, or_, func, text
from sqlalchemy.orm import Session

from .schemas import AgentRole, MemoryCollection
from .initialization import (
    MemoryEntryModel, MemoryCollectionModel, CrossAgentHandoffModel, 
    AutoStoreTriggerModel
)
from .templates import MemoryTemplateValidator


class ValidationSeverity(str, Enum):
    """Severity levels for validation issues"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ValidationCategory(str, Enum):
    """Categories of validation checks"""
    TEMPLATE_COMPLIANCE = "template_compliance"
    DATA_INTEGRITY = "data_integrity"
    RELATIONSHIP_CONSISTENCY = "relationship_consistency"
    RETENTION_POLICY = "retention_policy"
    DUPLICATE_DETECTION = "duplicate_detection"
    SCHEMA_VALIDATION = "schema_validation"
    CROSS_REFERENCE = "cross_reference"
    PERFORMANCE = "performance"


@dataclass
class ValidationIssue:
    """Individual validation issue"""
    id: str
    category: ValidationCategory
    severity: ValidationSeverity
    title: str
    description: str
    affected_entity_id: Optional[str] = None
    affected_entity_type: Optional[str] = None
    suggested_fix: Optional[str] = None
    auto_fixable: bool = False
    detected_at: datetime = None
    
    def __post_init__(self):
        if self.detected_at is None:
            self.detected_at = datetime.utcnow()
        if self.id is None:
            self.id = hashlib.md5(f"{self.category}_{self.title}_{self.affected_entity_id}".encode()).hexdigest()


@dataclass
class ValidationReport:
    """Complete validation report"""
    report_id: str
    generated_at: datetime
    total_issues: int
    issues_by_severity: Dict[ValidationSeverity, int]
    issues_by_category: Dict[ValidationCategory, int]
    issues: List[ValidationIssue]
    auto_fixable_count: int
    recommendations: List[str]
    
    def get_critical_issues(self) -> List[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == ValidationSeverity.CRITICAL]
    
    def get_fixable_issues(self) -> List[ValidationIssue]:
        return [issue for issue in self.issues if issue.auto_fixable]
    
    def summary(self) -> Dict[str, Any]:
        return {
            "report_id": self.report_id,
            "generated_at": self.generated_at,
            "total_issues": self.total_issues,
            "critical_count": self.issues_by_severity.get(ValidationSeverity.CRITICAL, 0),
            "error_count": self.issues_by_severity.get(ValidationSeverity.ERROR, 0),
            "warning_count": self.issues_by_severity.get(ValidationSeverity.WARNING, 0),
            "auto_fixable_count": self.auto_fixable_count,
            "health_score": self._calculate_health_score()
        }
    
    def _calculate_health_score(self) -> float:
        """Calculate overall health score (0-100)"""
        if self.total_issues == 0:
            return 100.0
        
        # Weight by severity
        severity_weights = {
            ValidationSeverity.CRITICAL: 10,
            ValidationSeverity.ERROR: 5,
            ValidationSeverity.WARNING: 2,
            ValidationSeverity.INFO: 1
        }
        
        weighted_issues = sum(
            self.issues_by_severity.get(severity, 0) * weight
            for severity, weight in severity_weights.items()
        )
        
        # Normalize to 0-100 scale (arbitrary max of 50 weighted issues = 0 score)
        max_weighted_issues = 50
        health_score = max(0, 100 - (weighted_issues / max_weighted_issues) * 100)
        
        return round(health_score, 1)


class MemoryValidator:
    """Core validation engine for memory system"""
    
    def __init__(self, session: Session):
        self.session = session
        self.template_validator = MemoryTemplateValidator()
        self.validation_rules = self._load_validation_rules()
    
    def validate_memory_entry(self, memory_entry: MemoryEntryModel) -> List[ValidationIssue]:
        """Validate a single memory entry"""
        issues = []
        
        # Template compliance validation
        if memory_entry.structured_data:
            try:
                collection = memory_entry.collection_ref.name if memory_entry.collection_ref else None
                if collection:
                    self.template_validator.validate_template(collection, memory_entry.structured_data)
            except Exception as e:
                issues.append(ValidationIssue(
                    id=f"template_{memory_entry.id}",
                    category=ValidationCategory.TEMPLATE_COMPLIANCE,
                    severity=ValidationSeverity.ERROR,
                    title="Template validation failed",
                    description=f"Structured data doesn't match template: {str(e)}",
                    affected_entity_id=str(memory_entry.id),
                    affected_entity_type="memory_entry",
                    suggested_fix="Fix structured data to match template schema",
                    auto_fixable=False
                ))
        
        # Data integrity checks
        if not memory_entry.title or len(memory_entry.title.strip()) == 0:
            issues.append(ValidationIssue(
                id=f"title_{memory_entry.id}",
                category=ValidationCategory.DATA_INTEGRITY,
                severity=ValidationSeverity.ERROR,
                title="Missing title",
                description="Memory entry must have a non-empty title",
                affected_entity_id=str(memory_entry.id),
                affected_entity_type="memory_entry",
                suggested_fix="Add descriptive title",
                auto_fixable=False
            ))
        
        if not memory_entry.content or len(memory_entry.content.strip()) == 0:
            issues.append(ValidationIssue(
                id=f"content_{memory_entry.id}",
                category=ValidationCategory.DATA_INTEGRITY,
                severity=ValidationSeverity.WARNING,
                title="Missing content",
                description="Memory entry has no content",
                affected_entity_id=str(memory_entry.id),
                affected_entity_type="memory_entry",
                suggested_fix="Add content or remove entry",
                auto_fixable=False
            ))
        
        # Retention policy validation
        if memory_entry.expires_at and memory_entry.expires_at <= datetime.utcnow():
            issues.append(ValidationIssue(
                id=f"expired_{memory_entry.id}",
                category=ValidationCategory.RETENTION_POLICY,
                severity=ValidationSeverity.INFO,
                title="Entry expired",
                description="Memory entry has passed its expiration date",
                affected_entity_id=str(memory_entry.id),
                affected_entity_type="memory_entry",
                suggested_fix="Remove expired entry",
                auto_fixable=True
            ))
        
        # Cross-reference validation
        if memory_entry.related_memory_ids:
            for related_id in memory_entry.related_memory_ids:
                related_entry = self.session.query(MemoryEntryModel).filter_by(id=related_id).first()
                if not related_entry:
                    issues.append(ValidationIssue(
                        id=f"broken_ref_{memory_entry.id}_{related_id}",
                        category=ValidationCategory.CROSS_REFERENCE,
                        severity=ValidationSeverity.WARNING,
                        title="Broken cross-reference",
                        description=f"Referenced memory {related_id} does not exist",
                        affected_entity_id=str(memory_entry.id),
                        affected_entity_type="memory_entry",
                        suggested_fix="Remove invalid reference",
                        auto_fixable=True
                    ))
        
        return issues
    
    def validate_collection(self, collection: MemoryCollectionModel) -> List[ValidationIssue]:
        """Validate a memory collection"""
        issues = []
        
        # Check for entries without expiration when retention policy exists
        if collection.retention_days:
            entries_without_expiration = self.session.query(MemoryEntryModel).filter(
                and_(
                    MemoryEntryModel.collection_id == collection.id,
                    MemoryEntryModel.expires_at.is_(None)
                )
            ).count()
            
            if entries_without_expiration > 0:
                issues.append(ValidationIssue(
                    id=f"retention_{collection.id}",
                    category=ValidationCategory.RETENTION_POLICY,
                    severity=ValidationSeverity.WARNING,
                    title="Entries missing expiration dates",
                    description=f"{entries_without_expiration} entries don't have expiration dates",
                    affected_entity_id=str(collection.id),
                    affected_entity_type="collection",
                    suggested_fix="Set expiration dates based on retention policy",
                    auto_fixable=True
                ))
        
        # Check for duplicate entries
        duplicates = self._find_duplicate_entries(collection.id)
        for duplicate_group in duplicates:
            if len(duplicate_group) > 1:
                issues.append(ValidationIssue(
                    id=f"duplicates_{collection.id}_{len(duplicate_group)}",
                    category=ValidationCategory.DUPLICATE_DETECTION,
                    severity=ValidationSeverity.WARNING,
                    title="Duplicate entries detected",
                    description=f"Found {len(duplicate_group)} similar entries",
                    affected_entity_id=str(collection.id),
                    affected_entity_type="collection",
                    suggested_fix="Merge or remove duplicate entries",
                    auto_fixable=False
                ))
        
        return issues
    
    def validate_handoffs(self) -> List[ValidationIssue]:
        """Validate handoff integrity"""
        issues = []
        
        # Find expired pending handoffs
        expired_handoffs = self.session.query(CrossAgentHandoffModel).filter(
            and_(
                CrossAgentHandoffModel.status == "pending",
                CrossAgentHandoffModel.created_at < datetime.utcnow() - timedelta(hours=24)
            )
        ).all()
        
        for handoff in expired_handoffs:
            issues.append(ValidationIssue(
                id=f"expired_handoff_{handoff.id}",
                category=ValidationCategory.DATA_INTEGRITY,
                severity=ValidationSeverity.WARNING,
                title="Expired pending handoff",
                description=f"Handoff from {handoff.from_agent.value} to {handoff.to_agent.value} pending for >24h",
                affected_entity_id=str(handoff.id),
                affected_entity_type="handoff",
                suggested_fix="Mark as expired or follow up",
                auto_fixable=True
            ))
        
        # Find handoffs with broken memory references
        broken_handoffs = self.session.query(CrossAgentHandoffModel).filter(
            and_(
                CrossAgentHandoffModel.memory_entry_id.isnot(None),
                ~CrossAgentHandoffModel.memory_entry_id.in_(
                    self.session.query(MemoryEntryModel.id)
                )
            )
        ).all()
        
        for handoff in broken_handoffs:
            issues.append(ValidationIssue(
                id=f"broken_handoff_ref_{handoff.id}",
                category=ValidationCategory.CROSS_REFERENCE,
                severity=ValidationSeverity.ERROR,
                title="Broken handoff memory reference",
                description=f"Handoff references non-existent memory entry {handoff.memory_entry_id}",
                affected_entity_id=str(handoff.id),
                affected_entity_type="handoff",
                suggested_fix="Fix or remove memory reference",
                auto_fixable=True
            ))
        
        return issues
    
    def validate_triggers(self) -> List[ValidationIssue]:
        """Validate auto-store triggers"""
        issues = []
        
        # Find inactive triggers that should be active
        inactive_triggers = self.session.query(AutoStoreTriggerModel).filter_by(
            is_active=False
        ).all()
        
        for trigger in inactive_triggers:
            # Check if trigger has been inactive for long time but might be needed
            if trigger.last_triggered_at and (
                datetime.utcnow() - trigger.last_triggered_at
            ).days > 30:
                issues.append(ValidationIssue(
                    id=f"inactive_trigger_{trigger.id}",
                    category=ValidationCategory.PERFORMANCE,
                    severity=ValidationSeverity.INFO,
                    title="Long inactive trigger",
                    description=f"Trigger '{trigger.name}' inactive for >30 days",
                    affected_entity_id=str(trigger.id),
                    affected_entity_type="trigger",
                    suggested_fix="Review if trigger is still needed",
                    auto_fixable=False
                ))
        
        # Find triggers with broken collection references
        broken_triggers = self.session.query(AutoStoreTriggerModel).filter(
            ~AutoStoreTriggerModel.collection_id.in_(
                self.session.query(MemoryCollectionModel.id)
            )
        ).all()
        
        for trigger in broken_triggers:
            issues.append(ValidationIssue(
                id=f"broken_trigger_ref_{trigger.id}",
                category=ValidationCategory.CROSS_REFERENCE,
                severity=ValidationSeverity.ERROR,
                title="Broken trigger collection reference",
                description=f"Trigger references non-existent collection {trigger.collection_id}",
                affected_entity_id=str(trigger.id),
                affected_entity_type="trigger",
                suggested_fix="Fix collection reference or remove trigger",
                auto_fixable=False
            ))
        
        return issues
    
    def run_full_validation(self) -> ValidationReport:
        """Run complete validation of memory system"""
        report_id = f"validation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        all_issues = []
        
        # Validate all memory entries
        memory_entries = self.session.query(MemoryEntryModel).all()
        for entry in memory_entries:
            all_issues.extend(self.validate_memory_entry(entry))
        
        # Validate all collections
        collections = self.session.query(MemoryCollectionModel).all()
        for collection in collections:
            all_issues.extend(self.validate_collection(collection))
        
        # Validate handoffs
        all_issues.extend(self.validate_handoffs())
        
        # Validate triggers
        all_issues.extend(self.validate_triggers())
        
        # Generate statistics
        issues_by_severity = {}
        issues_by_category = {}
        
        for issue in all_issues:
            issues_by_severity[issue.severity] = issues_by_severity.get(issue.severity, 0) + 1
            issues_by_category[issue.category] = issues_by_category.get(issue.category, 0) + 1
        
        auto_fixable_count = sum(1 for issue in all_issues if issue.auto_fixable)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(all_issues)
        
        return ValidationReport(
            report_id=report_id,
            generated_at=datetime.utcnow(),
            total_issues=len(all_issues),
            issues_by_severity=issues_by_severity,
            issues_by_category=issues_by_category,
            issues=all_issues,
            auto_fixable_count=auto_fixable_count,
            recommendations=recommendations
        )
    
    def auto_fix_issues(self, issues: List[ValidationIssue]) -> Dict[str, Any]:
        """Automatically fix issues that can be auto-fixed"""
        fixed_count = 0
        failed_fixes = []
        
        for issue in issues:
            if not issue.auto_fixable:
                continue
            
            try:
                if issue.category == ValidationCategory.RETENTION_POLICY and "expired" in issue.title.lower():
                    # Remove expired entries
                    entry = self.session.query(MemoryEntryModel).filter_by(id=issue.affected_entity_id).first()
                    if entry:
                        self.session.delete(entry)
                        fixed_count += 1
                
                elif issue.category == ValidationCategory.CROSS_REFERENCE and "broken" in issue.title.lower():
                    # Fix broken references
                    if issue.affected_entity_type == "memory_entry":
                        entry = self.session.query(MemoryEntryModel).filter_by(id=issue.affected_entity_id).first()
                        if entry and entry.related_memory_ids:
                            # Remove invalid references
                            valid_refs = []
                            for ref_id in entry.related_memory_ids:
                                ref_exists = self.session.query(MemoryEntryModel).filter_by(id=ref_id).first()
                                if ref_exists:
                                    valid_refs.append(ref_id)
                            entry.related_memory_ids = valid_refs if valid_refs else None
                            fixed_count += 1
                    
                    elif issue.affected_entity_type == "handoff":
                        handoff = self.session.query(CrossAgentHandoffModel).filter_by(id=issue.affected_entity_id).first()
                        if handoff:
                            handoff.memory_entry_id = None
                            fixed_count += 1
                
                elif "expired_handoff" in issue.id:
                    # Mark expired handoffs
                    handoff = self.session.query(CrossAgentHandoffModel).filter_by(id=issue.affected_entity_id).first()
                    if handoff:
                        handoff.status = "expired"
                        fixed_count += 1
                
            except Exception as e:
                failed_fixes.append({
                    "issue_id": issue.id,
                    "error": str(e)
                })
        
        # Commit changes
        try:
            self.session.commit()
        except Exception as e:
            self.session.rollback()
            return {
                "fixed_count": 0,
                "failed_fixes": [{"error": f"Commit failed: {str(e)}"}],
                "success": False
            }
        
        return {
            "fixed_count": fixed_count,
            "failed_fixes": failed_fixes,
            "success": True
        }
    
    def _find_duplicate_entries(self, collection_id: str) -> List[List[str]]:
        """Find potential duplicate entries in a collection"""
        entries = self.session.query(MemoryEntryModel).filter_by(collection_id=collection_id).all()
        
        # Group by similar titles and content
        similarity_groups = {}
        
        for entry in entries:
            # Create similarity key based on normalized title and content snippet
            title_normalized = entry.title.lower().strip() if entry.title else ""
            content_snippet = (entry.content[:100].lower().strip() if entry.content else "")
            
            similarity_key = f"{title_normalized}_{content_snippet}"
            similarity_hash = hashlib.md5(similarity_key.encode()).hexdigest()[:8]
            
            if similarity_hash not in similarity_groups:
                similarity_groups[similarity_hash] = []
            
            similarity_groups[similarity_hash].append(str(entry.id))
        
        # Return groups with more than one entry
        return [group for group in similarity_groups.values() if len(group) > 1]
    
    def _generate_recommendations(self, issues: List[ValidationIssue]) -> List[str]:
        """Generate recommendations based on validation issues"""
        recommendations = []
        
        # Count issues by category
        category_counts = {}
        for issue in issues:
            category_counts[issue.category] = category_counts.get(issue.category, 0) + 1
        
        # Generate category-based recommendations
        if category_counts.get(ValidationCategory.TEMPLATE_COMPLIANCE, 0) > 5:
            recommendations.append(
                "High number of template compliance issues detected. "
                "Consider updating memory creation processes to ensure template adherence."
            )
        
        if category_counts.get(ValidationCategory.CROSS_REFERENCE, 0) > 3:
            recommendations.append(
                "Multiple broken cross-references found. "
                "Implement cascade deletion or reference validation in memory operations."
            )
        
        if category_counts.get(ValidationCategory.RETENTION_POLICY, 0) > 10:
            recommendations.append(
                "Many retention policy violations found. "
                "Set up automated cleanup jobs to enforce retention policies."
            )
        
        if category_counts.get(ValidationCategory.DUPLICATE_DETECTION, 0) > 2:
            recommendations.append(
                "Duplicate entries detected. "
                "Implement deduplication logic in memory storage processes."
            )
        
        # Auto-fix recommendations
        auto_fixable = sum(1 for issue in issues if issue.auto_fixable)
        if auto_fixable > 0:
            recommendations.append(
                f"{auto_fixable} issues can be automatically fixed. "
                "Run auto-fix to resolve these issues."
            )
        
        # Health-based recommendations
        critical_count = sum(1 for issue in issues if issue.severity == ValidationSeverity.CRITICAL)
        if critical_count > 0:
            recommendations.append(
                f"{critical_count} critical issues require immediate attention. "
                "Address these issues before continuing operations."
            )
        
        return recommendations
    
    def _load_validation_rules(self) -> Dict[str, Any]:
        """Load validation rules configuration"""
        return {
            "max_title_length": 200,
            "max_content_length": 50000,
            "max_tags_per_entry": 20,
            "max_related_memories": 10,
            "retention_grace_period_days": 7,
            "duplicate_similarity_threshold": 0.8,
            "handoff_timeout_hours": 24,
            "trigger_inactive_threshold_days": 30
        }


class MemoryHealthMonitor:
    """Continuous health monitoring for memory system"""
    
    def __init__(self, session: Session):
        self.session = session
        self.validator = MemoryValidator(session)
        self.health_history = []
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get current system health metrics"""
        
        # Basic counts
        total_memories = self.session.query(MemoryEntryModel).count()
        total_collections = self.session.query(MemoryCollectionModel).count()
        total_handoffs = self.session.query(CrossAgentHandoffModel).count()
        
        # Recent activity (last 24 hours)
        recent_cutoff = datetime.utcnow() - timedelta(hours=24)
        recent_memories = self.session.query(MemoryEntryModel).filter(
            MemoryEntryModel.created_at >= recent_cutoff
        ).count()
        
        recent_handoffs = self.session.query(CrossAgentHandoffModel).filter(
            CrossAgentHandoffModel.created_at >= recent_cutoff
        ).count()
        
        # Collection distribution
        collection_stats = self.session.query(
            MemoryCollectionModel.name,
            func.count(MemoryEntryModel.id).label('entry_count')
        ).outerjoin(MemoryEntryModel).group_by(MemoryCollectionModel.name).all()
        
        # Agent activity
        agent_stats = self.session.query(
            MemoryEntryModel.agent_role,
            func.count(MemoryEntryModel.id).label('entry_count')
        ).group_by(MemoryEntryModel.agent_role).all()
        
        # Quick validation check (critical issues only)
        critical_issues = []
        try:
            # Sample validation on recent entries
            recent_entries = self.session.query(MemoryEntryModel).filter(
                MemoryEntryModel.created_at >= recent_cutoff
            ).limit(100).all()
            
            for entry in recent_entries:
                issues = self.validator.validate_memory_entry(entry)
                critical_issues.extend([i for i in issues if i.severity == ValidationSeverity.CRITICAL])
        except Exception as e:
            critical_issues.append(ValidationIssue(
                id="validation_error",
                category=ValidationCategory.PERFORMANCE,
                severity=ValidationSeverity.ERROR,
                title="Validation check failed",
                description=str(e)
            ))
        
        health_score = self._calculate_health_score(
            total_memories, recent_memories, len(critical_issues)
        )
        
        return {
            "timestamp": datetime.utcnow(),
            "health_score": health_score,
            "system_stats": {
                "total_memories": total_memories,
                "total_collections": total_collections,
                "total_handoffs": total_handoffs,
                "recent_memories_24h": recent_memories,
                "recent_handoffs_24h": recent_handoffs
            },
            "collection_distribution": {
                stat.name.value: stat.entry_count for stat in collection_stats
            },
            "agent_activity": {
                stat.agent_role.value: stat.entry_count for stat in agent_stats
            },
            "issues": {
                "critical_count": len(critical_issues),
                "critical_issues": [
                    {
                        "title": issue.title,
                        "description": issue.description,
                        "affected_entity": issue.affected_entity_id
                    } for issue in critical_issues[:5]  # Limit to 5 for overview
                ]
            },
            "recommendations": self._get_health_recommendations(health_score, critical_issues)
        }
    
    def _calculate_health_score(self, total_memories: int, recent_activity: int, 
                              critical_issues: int) -> float:
        """Calculate system health score"""
        base_score = 100.0
        
        # Deduct for critical issues
        base_score -= critical_issues * 20
        
        # Deduct for low activity (if system should be active)
        if total_memories > 0 and recent_activity == 0:
            base_score -= 10  # Possible system inactivity
        
        # Deduct for excessive memory count without recent activity
        if total_memories > 1000 and recent_activity < 5:
            base_score -= 5  # Possible maintenance needed
        
        return max(0.0, min(100.0, base_score))
    
    def _get_health_recommendations(self, health_score: float, 
                                  critical_issues: List[ValidationIssue]) -> List[str]:
        """Get health-based recommendations"""
        recommendations = []
        
        if health_score < 50:
            recommendations.append("System health is critical. Run full validation immediately.")
        elif health_score < 75:
            recommendations.append("System health needs attention. Consider running validation.")
        
        if critical_issues:
            recommendations.append(f"{len(critical_issues)} critical issues detected. Address immediately.")
        
        if health_score > 90:
            recommendations.append("System health is excellent. Continue monitoring.")
        
        return recommendations


# Convenience functions
def create_validation_system(session: Session) -> Tuple[MemoryValidator, MemoryHealthMonitor]:
    """Create validation system components"""
    validator = MemoryValidator(session)
    health_monitor = MemoryHealthMonitor(session)
    return validator, health_monitor


def run_system_check(session: Session) -> Dict[str, Any]:
    """Run quick system health check"""
    health_monitor = MemoryHealthMonitor(session)
    return health_monitor.get_system_health()


def run_full_validation(session: Session) -> ValidationReport:
    """Run complete system validation"""
    validator = MemoryValidator(session)
    return validator.run_full_validation()