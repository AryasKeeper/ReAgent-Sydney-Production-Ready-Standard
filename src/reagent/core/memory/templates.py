"""
ReAgent Cipher Memory Templates
Structured data templates with validation for each memory collection type
"""

from typing import Dict, List, Optional, Any, Union, Literal
from datetime import datetime
from pydantic import BaseModel, Field, validator, root_validator
from enum import Enum

from .schemas import AgentRole, MemoryCollection


class Priority(str, Enum):
    """Priority levels for memory entries"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Status(str, Enum):
    """Status levels for various memory entry types"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"


# Base template class
class MemoryTemplate(BaseModel):
    """Base template for all memory entries"""
    type: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent: AgentRole
    project: str = "ReAgent Sydney"
    version: str = "1.0"
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        extra = "forbid"  # Prevent unexpected fields


# Architecture Decision Template
class ArchitecturalDecisionTemplate(MemoryTemplate):
    """Template for architectural decisions and design patterns"""
    type: Literal["architectural_decision"] = "architectural_decision"
    
    decision: Dict[str, Any] = Field(..., description="Decision details")
    rationale: Dict[str, Any] = Field(..., description="Decision rationale")
    impact: Dict[str, Any] = Field(..., description="Expected impact")
    implementation: Dict[str, Any] = Field(..., description="Implementation details")
    validation: Dict[str, Any] = Field(..., description="Validation approach")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @validator('decision')
    def validate_decision(cls, v):
        required_fields = ['title', 'category', 'priority']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Decision must include '{field}'")
        
        valid_categories = [
            'import_structure', 'database', 'api_integration', 
            'security', 'performance', 'architecture', 'infrastructure'
        ]
        if v.get('category') not in valid_categories:
            raise ValueError(f"Category must be one of: {valid_categories}")
        
        if v.get('priority') not in [p.value for p in Priority]:
            raise ValueError(f"Priority must be one of: {[p.value for p in Priority]}")
        
        return v
    
    @validator('rationale')
    def validate_rationale(cls, v):
        required_fields = ['problem', 'reasoning']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Rationale must include '{field}'")
        return v
    
    @validator('impact')
    def validate_impact(cls, v):
        required_fields = ['scope', 'breaking_changes', 'migration_required']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Impact must include '{field}'")
        return v


# Bug Fix Template
class BugFixTemplate(MemoryTemplate):
    """Template for bug reports and fixes"""
    type: Literal["bug_fix"] = "bug_fix"
    
    bug_identification: Dict[str, Any] = Field(..., description="Bug identification")
    symptoms: Dict[str, Any] = Field(..., description="Bug symptoms")
    root_cause: Dict[str, Any] = Field(..., description="Root cause analysis")
    solution: Dict[str, Any] = Field(..., description="Solution implemented")
    validation: Dict[str, Any] = Field(..., description="Testing and validation")
    prevention: Dict[str, Any] = Field(default_factory=dict, description="Prevention measures")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @validator('bug_identification')
    def validate_bug_identification(cls, v):
        required_fields = ['title', 'severity', 'category', 'affected_components']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Bug identification must include '{field}'")
        
        valid_severities = [p.value for p in Priority]
        if v.get('severity') not in valid_severities:
            raise ValueError(f"Severity must be one of: {valid_severities}")
        
        valid_categories = [
            'import_error', 'session_leak', 'api_timeout', 'ui_issue',
            'performance', 'security', 'data_integrity', 'integration'
        ]
        if v.get('category') not in valid_categories:
            raise ValueError(f"Category must be one of: {valid_categories}")
        
        return v
    
    @validator('symptoms')
    def validate_symptoms(cls, v):
        required_fields = ['description', 'frequency']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Symptoms must include '{field}'")
        
        valid_frequencies = ['always', 'intermittent', 'rare', 'once']
        if v.get('frequency') not in valid_frequencies:
            raise ValueError(f"Frequency must be one of: {valid_frequencies}")
        
        return v


# API Integration Template
class APIIntegrationTemplate(MemoryTemplate):
    """Template for API integration status and configuration"""
    type: Literal["api_integration"] = "api_integration"
    
    service: str = Field(..., description="Service name")
    status: Status = Field(..., description="Integration status")
    configuration: Dict[str, Any] = Field(..., description="Configuration details")
    authentication: Dict[str, Any] = Field(default_factory=dict, description="Auth details")
    endpoints: List[Dict[str, Any]] = Field(default_factory=list, description="API endpoints")
    rate_limiting: Dict[str, Any] = Field(default_factory=dict, description="Rate limit info")
    issues: List[str] = Field(default_factory=list, description="Known issues")
    next_steps: List[str] = Field(default_factory=list, description="Next steps")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @validator('service')
    def validate_service(cls, v):
        valid_services = [
            'OpenAI', 'Weaviate', 'CoreLogic', 'Domain', 'REA', 
            'NSW_LPI', 'Redis', 'PostgreSQL', 'TimescaleDB'
        ]
        if v not in valid_services:
            raise ValueError(f"Service must be one of: {valid_services}")
        return v
    
    @validator('status')
    def validate_status(cls, v):
        valid_statuses = ['configured', 'testing', 'operational', 'pending', 'failed']
        if v not in valid_statuses:
            raise ValueError(f"Status must be one of: {valid_statuses}")
        return v


# Feature Development Template
class FeatureDevelopmentTemplate(MemoryTemplate):
    """Template for feature development progress"""
    type: Literal["feature_development"] = "feature_development"
    
    feature_specification: Dict[str, Any] = Field(..., description="Feature spec")
    requirements: Dict[str, Any] = Field(..., description="Requirements")
    design: Dict[str, Any] = Field(default_factory=dict, description="Design approach")
    implementation: Dict[str, Any] = Field(default_factory=dict, description="Implementation")
    testing: Dict[str, Any] = Field(default_factory=dict, description="Testing approach")
    deployment: Dict[str, Any] = Field(default_factory=dict, description="Deployment strategy")
    progress_tracking: Dict[str, Any] = Field(default_factory=dict, description="Progress")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @validator('feature_specification')
    def validate_feature_specification(cls, v):
        required_fields = ['title', 'category', 'priority']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Feature specification must include '{field}'")
        
        valid_categories = [
            'api_integration', 'ui_enhancement', 'performance', 
            'security', 'infrastructure', 'agent_enhancement'
        ]
        if v.get('category') not in valid_categories:
            raise ValueError(f"Category must be one of: {valid_categories}")
        
        return v
    
    @validator('requirements')
    def validate_requirements(cls, v):
        required_fields = ['functional', 'acceptance_criteria']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Requirements must include '{field}'")
        return v
    
    @validator('progress_tracking')
    def validate_progress_tracking(cls, v):
        if not v:  # Allow empty dict for new features
            return v
        
        if 'current_status' in v:
            valid_statuses = [
                'planning', 'development', 'testing', 'review', 'deployed'
            ]
            if v['current_status'] not in valid_statuses:
                raise ValueError(f"Status must be one of: {valid_statuses}")
        
        if 'completion_percentage' in v:
            percentage = v['completion_percentage']
            if not isinstance(percentage, (int, float)) or not 0 <= percentage <= 100:
                raise ValueError("Completion percentage must be between 0 and 100")
        
        return v


# Agent Coordination Template
class AgentCoordinationTemplate(MemoryTemplate):
    """Template for agent coordination and handoffs"""
    type: Literal["agent_coordination"] = "agent_coordination"
    
    coordination_event: Dict[str, Any] = Field(..., description="Coordination event")
    participants: Dict[str, Any] = Field(..., description="Participating agents")
    context: Dict[str, Any] = Field(..., description="Context information")
    handoff_details: Dict[str, Any] = Field(default_factory=dict, description="Handoff details")
    decision_points: Dict[str, Any] = Field(default_factory=dict, description="Decisions made")
    communication: Dict[str, Any] = Field(default_factory=dict, description="Communication")
    outcomes: Dict[str, Any] = Field(default_factory=dict, description="Outcomes")
    workflow_tracking: Dict[str, Any] = Field(default_factory=dict, description="Workflow")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @validator('coordination_event')
    def validate_coordination_event(cls, v):
        required_fields = ['title', 'type', 'priority']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Coordination event must include '{field}'")
        
        valid_types = [
            'handoff', 'collaboration', 'decision', 'status_update', 'escalation'
        ]
        if v.get('type') not in valid_types:
            raise ValueError(f"Type must be one of: {valid_types}")
        
        return v
    
    @validator('participants')
    def validate_participants(cls, v):
        required_fields = ['initiating_agent', 'target_agents']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"Participants must include '{field}'")
        
        # Validate agent roles
        valid_agents = [role.value for role in AgentRole]
        
        if v.get('initiating_agent') not in valid_agents:
            raise ValueError(f"Initiating agent must be one of: {valid_agents}")
        
        target_agents = v.get('target_agents', [])
        if not isinstance(target_agents, list):
            raise ValueError("Target agents must be a list")
        
        for agent in target_agents:
            if agent not in valid_agents:
                raise ValueError(f"Target agent '{agent}' must be one of: {valid_agents}")
        
        return v


class MemoryTemplateValidator:
    """Validator for memory templates with collection-specific rules"""
    
    TEMPLATE_MAPPING = {
        MemoryCollection.ARCHITECTURE: ArchitecturalDecisionTemplate,
        MemoryCollection.BUGS_AND_FIXES: BugFixTemplate,
        MemoryCollection.API_INTEGRATION: APIIntegrationTemplate,
        MemoryCollection.DEVELOPMENT_PROGRESS: FeatureDevelopmentTemplate,
        MemoryCollection.AGENT_COORDINATION: AgentCoordinationTemplate,
    }
    
    @classmethod
    def validate_template(cls, collection: MemoryCollection, data: Dict[str, Any]) -> MemoryTemplate:
        """Validate data against appropriate template"""
        template_class = cls.TEMPLATE_MAPPING.get(collection)
        if not template_class:
            raise ValueError(f"No template found for collection: {collection}")
        
        try:
            return template_class(**data)
        except Exception as e:
            raise ValueError(f"Template validation failed for {collection}: {str(e)}")
    
    @classmethod
    def get_template_schema(cls, collection: MemoryCollection) -> Dict[str, Any]:
        """Get JSON schema for a template"""
        template_class = cls.TEMPLATE_MAPPING.get(collection)
        if not template_class:
            raise ValueError(f"No template found for collection: {collection}")
        
        return template_class.schema()
    
    @classmethod
    def validate_and_extract_metadata(cls, collection: MemoryCollection, 
                                    data: Dict[str, Any]) -> tuple[MemoryTemplate, Dict[str, Any]]:
        """Validate template and extract searchable metadata"""
        template = cls.validate_template(collection, data)
        
        # Extract metadata for search and indexing
        metadata = {
            "type": template.type,
            "agent": template.agent.value,
            "timestamp": template.timestamp,
            "project": template.project,
            "version": template.version
        }
        
        # Collection-specific metadata extraction
        if collection == MemoryCollection.ARCHITECTURE:
            arch_template = template
            metadata.update({
                "decision_category": arch_template.decision.get("category"),
                "decision_priority": arch_template.decision.get("priority"),
                "files_affected": arch_template.implementation.get("files_affected", [])
            })
        
        elif collection == MemoryCollection.BUGS_AND_FIXES:
            bug_template = template
            metadata.update({
                "bug_severity": bug_template.bug_identification.get("severity"),
                "bug_category": bug_template.bug_identification.get("category"),
                "affected_components": bug_template.bug_identification.get("affected_components", [])
            })
        
        elif collection == MemoryCollection.API_INTEGRATION:
            api_template = template
            metadata.update({
                "service_name": api_template.service,
                "integration_status": api_template.status,
                "endpoints": len(api_template.endpoints)
            })
        
        elif collection == MemoryCollection.DEVELOPMENT_PROGRESS:
            dev_template = template
            metadata.update({
                "feature_category": dev_template.feature_specification.get("category"),
                "feature_priority": dev_template.feature_specification.get("priority"),
                "current_status": dev_template.progress_tracking.get("current_status"),
                "completion_percentage": dev_template.progress_tracking.get("completion_percentage", 0)
            })
        
        elif collection == MemoryCollection.AGENT_COORDINATION:
            coord_template = template
            metadata.update({
                "coordination_type": coord_template.coordination_event.get("type"),
                "initiating_agent": coord_template.participants.get("initiating_agent"),
                "target_agents": coord_template.participants.get("target_agents", [])
            })
        
        return template, metadata


# Template factory functions
def create_architecture_memory(agent: AgentRole, decision_title: str, 
                             category: str, priority: str, **kwargs) -> Dict[str, Any]:
    """Create architectural decision memory template"""
    base_template = {
        "type": "architectural_decision",
        "agent": agent,
        "decision": {
            "title": decision_title,
            "category": category,
            "priority": priority
        },
        "rationale": kwargs.get("rationale", {}),
        "impact": kwargs.get("impact", {}),
        "implementation": kwargs.get("implementation", {}),
        "validation": kwargs.get("validation", {}),
        "metadata": kwargs.get("metadata", {})
    }
    return base_template


def create_bug_fix_memory(agent: AgentRole, bug_title: str, severity: str, 
                         category: str, **kwargs) -> Dict[str, Any]:
    """Create bug fix memory template"""
    base_template = {
        "type": "bug_fix",
        "agent": agent,
        "bug_identification": {
            "title": bug_title,
            "severity": severity,
            "category": category,
            "affected_components": kwargs.get("affected_components", [])
        },
        "symptoms": kwargs.get("symptoms", {}),
        "root_cause": kwargs.get("root_cause", {}),
        "solution": kwargs.get("solution", {}),
        "validation": kwargs.get("validation", {}),
        "prevention": kwargs.get("prevention", {}),
        "metadata": kwargs.get("metadata", {})
    }
    return base_template


def create_api_integration_memory(agent: AgentRole, service: str, status: str, 
                                **kwargs) -> Dict[str, Any]:
    """Create API integration memory template"""
    base_template = {
        "type": "api_integration",
        "agent": agent,
        "service": service,
        "status": status,
        "configuration": kwargs.get("configuration", {}),
        "authentication": kwargs.get("authentication", {}),
        "endpoints": kwargs.get("endpoints", []),
        "rate_limiting": kwargs.get("rate_limiting", {}),
        "issues": kwargs.get("issues", []),
        "next_steps": kwargs.get("next_steps", []),
        "metadata": kwargs.get("metadata", {})
    }
    return base_template


def create_feature_development_memory(agent: AgentRole, feature_title: str, 
                                    category: str, priority: str, **kwargs) -> Dict[str, Any]:
    """Create feature development memory template"""
    base_template = {
        "type": "feature_development",
        "agent": agent,
        "feature_specification": {
            "title": feature_title,
            "category": category,
            "priority": priority
        },
        "requirements": kwargs.get("requirements", {}),
        "design": kwargs.get("design", {}),
        "implementation": kwargs.get("implementation", {}),
        "testing": kwargs.get("testing", {}),
        "deployment": kwargs.get("deployment", {}),
        "progress_tracking": kwargs.get("progress_tracking", {}),
        "metadata": kwargs.get("metadata", {})
    }
    return base_template


def create_coordination_memory(agent: AgentRole, event_title: str, event_type: str, 
                             initiating_agent: str, target_agents: List[str], 
                             **kwargs) -> Dict[str, Any]:
    """Create agent coordination memory template"""
    base_template = {
        "type": "agent_coordination",
        "agent": agent,
        "coordination_event": {
            "title": event_title,
            "type": event_type,
            "priority": kwargs.get("priority", "medium")
        },
        "participants": {
            "initiating_agent": initiating_agent,
            "target_agents": target_agents,
            "coordination_type": kwargs.get("coordination_type", "sequential")
        },
        "context": kwargs.get("context", {}),
        "handoff_details": kwargs.get("handoff_details", {}),
        "decision_points": kwargs.get("decision_points", {}),
        "communication": kwargs.get("communication", {}),
        "outcomes": kwargs.get("outcomes", {}),
        "workflow_tracking": kwargs.get("workflow_tracking", {}),
        "metadata": kwargs.get("metadata", {})
    }
    return base_template