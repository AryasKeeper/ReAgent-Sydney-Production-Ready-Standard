"""
ReAgent Cipher Memory Auto-Store Trigger System
Intelligent event detection and automatic memory storage for agent activities
"""

import re
import json
from typing import Dict, List, Optional, Any, Set, Callable, Pattern
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path
from enum import Enum

from .schemas import AgentRole, MemoryCollection
from .templates import (
    create_architecture_memory, create_bug_fix_memory, create_api_integration_memory,
    create_feature_development_memory, create_coordination_memory
)


class TriggerEventType(str, Enum):
    """Types of events that can trigger memory storage"""
    FILE_CHANGE = "file_change"
    CODE_COMMIT = "code_commit"
    ERROR_DETECTED = "error_detected"
    SOLUTION_IMPLEMENTED = "solution_implemented"
    INTEGRATION_COMPLETED = "integration_completed"
    MILESTONE_ACHIEVED = "milestone_achieved"
    AGENT_HANDOFF = "agent_handoff"
    PERFORMANCE_ISSUE = "performance_issue"
    SECURITY_EVENT = "security_event"
    CONFIG_CHANGE = "config_change"


@dataclass
class TriggerEvent:
    """Event data for trigger evaluation"""
    event_type: TriggerEventType
    agent_role: AgentRole
    session_id: str
    timestamp: datetime
    
    # Event context
    file_paths: List[str] = None
    content: str = ""
    metadata: Dict[str, Any] = None
    
    # Extracted information
    keywords: Set[str] = None
    severity: str = "medium"
    category: str = "general"
    
    def __post_init__(self):
        if self.file_paths is None:
            self.file_paths = []
        if self.metadata is None:
            self.metadata = {}
        if self.keywords is None:
            self.keywords = set()


class TriggerPattern:
    """Pattern matching for auto-store triggers"""
    
    def __init__(self, name: str, collection: MemoryCollection, 
                 agent_roles: List[AgentRole], priority: int = 100):
        self.name = name
        self.collection = collection
        self.agent_roles = agent_roles
        self.priority = priority
        self.is_active = True
        
        # Pattern matching rules
        self.event_types: Set[TriggerEventType] = set()
        self.file_patterns: List[Pattern] = []
        self.keyword_patterns: List[Pattern] = []
        self.content_patterns: List[Pattern] = []
        self.metadata_conditions: List[Callable] = []
        
        # Template generation
        self.template_generator: Optional[Callable] = None
        self.auto_tags: List[str] = []
        
        # Statistics
        self.trigger_count = 0
        self.last_triggered_at: Optional[datetime] = None
    
    def add_event_type(self, event_type: TriggerEventType):
        """Add event type to trigger on"""
        self.event_types.add(event_type)
        return self
    
    def add_file_pattern(self, pattern: str):
        """Add file path pattern (regex)"""
        self.file_patterns.append(re.compile(pattern, re.IGNORECASE))
        return self
    
    def add_keyword_pattern(self, pattern: str):
        """Add keyword pattern (regex)"""
        self.keyword_patterns.append(re.compile(pattern, re.IGNORECASE))
        return self
    
    def add_content_pattern(self, pattern: str):
        """Add content pattern (regex)"""
        self.content_patterns.append(re.compile(pattern, re.IGNORECASE | re.MULTILINE))
        return self
    
    def add_metadata_condition(self, condition: Callable[[Dict[str, Any]], bool]):
        """Add metadata condition check"""
        self.metadata_conditions.append(condition)
        return self
    
    def set_template_generator(self, generator: Callable[[TriggerEvent], Dict[str, Any]]):
        """Set template generator function"""
        self.template_generator = generator
        return self
    
    def matches_event(self, event: TriggerEvent) -> bool:
        """Check if event matches this trigger pattern"""
        if not self.is_active:
            return False
        
        # Check agent role
        if event.agent_role not in self.agent_roles:
            return False
        
        # Check event type
        if self.event_types and event.event_type not in self.event_types:
            return False
        
        # Check file patterns
        if self.file_patterns:
            file_match = any(
                pattern.search(file_path) 
                for pattern in self.file_patterns 
                for file_path in event.file_paths
            )
            if not file_match:
                return False
        
        # Check keyword patterns
        if self.keyword_patterns:
            keyword_text = " ".join(event.keywords) + " " + event.content
            keyword_match = any(
                pattern.search(keyword_text)
                for pattern in self.keyword_patterns
            )
            if not keyword_match:
                return False
        
        # Check content patterns
        if self.content_patterns:
            content_match = any(
                pattern.search(event.content)
                for pattern in self.content_patterns
            )
            if not content_match:
                return False
        
        # Check metadata conditions
        if self.metadata_conditions:
            metadata_match = all(
                condition(event.metadata)
                for condition in self.metadata_conditions
            )
            if not metadata_match:
                return False
        
        return True
    
    def generate_memory_template(self, event: TriggerEvent) -> Optional[Dict[str, Any]]:
        """Generate memory template from event"""
        if not self.template_generator:
            return None
        
        try:
            template = self.template_generator(event)
            
            # Add auto-tags
            if 'metadata' not in template:
                template['metadata'] = {}
            if 'auto_tags' not in template['metadata']:
                template['metadata']['auto_tags'] = []
            
            template['metadata']['auto_tags'].extend(self.auto_tags)
            template['metadata']['trigger_name'] = self.name
            template['metadata']['triggered_at'] = event.timestamp.isoformat()
            
            # Update statistics
            self.trigger_count += 1
            self.last_triggered_at = event.timestamp
            
            return template
        except Exception as e:
            print(f"Error generating template for {self.name}: {e}")
            return None


class AutoStoreTriggerEngine:
    """Main engine for managing auto-store triggers"""
    
    def __init__(self):
        self.triggers: List[TriggerPattern] = []
        self.register_default_triggers()
    
    def register_trigger(self, trigger: TriggerPattern):
        """Register a new trigger pattern"""
        self.triggers.append(trigger)
        # Sort by priority (lower number = higher priority)
        self.triggers.sort(key=lambda t: t.priority)
    
    def evaluate_event(self, event: TriggerEvent) -> List[Dict[str, Any]]:
        """Evaluate event against all triggers and generate memory templates"""
        templates = []
        
        for trigger in self.triggers:
            if trigger.matches_event(event):
                template = trigger.generate_memory_template(event)
                if template:
                    templates.append({
                        'collection': trigger.collection,
                        'template': template,
                        'trigger_name': trigger.name,
                        'priority': trigger.priority
                    })
        
        return templates
    
    def register_default_triggers(self):
        """Register default trigger patterns for ReAgent system"""
        
        # Architecture Decision Triggers
        arch_trigger = TriggerPattern(
            "architecture_import_refactoring",
            MemoryCollection.ARCHITECTURE,
            [AgentRole.GEMINI, AgentRole.CASCADE],
            priority=50
        )
        arch_trigger.add_event_type(TriggerEventType.FILE_CHANGE)
        arch_trigger.add_file_pattern(r"__init__\.py$")
        arch_trigger.add_keyword_pattern(r"import.*refactor|module.*reorgan")
        arch_trigger.add_content_pattern(r"from\s+\w+\s+import|import\s+\w+")
        arch_trigger.set_template_generator(self._generate_architecture_template)
        arch_trigger.auto_tags = ["import_refactoring", "module_structure"]
        self.register_trigger(arch_trigger)
        
        # Directory structure changes
        arch_structure = TriggerPattern(
            "architecture_directory_changes",
            MemoryCollection.ARCHITECTURE,
            [AgentRole.GEMINI, AgentRole.CASCADE],
            priority=60
        )
        arch_structure.add_event_type(TriggerEventType.FILE_CHANGE)
        arch_structure.add_keyword_pattern(r"directory.*structure|folder.*reorgan")
        arch_structure.add_metadata_condition(lambda m: m.get('new_directories', 0) > 0)
        arch_structure.set_template_generator(self._generate_architecture_template)
        arch_structure.auto_tags = ["directory_structure", "organization"]
        self.register_trigger(arch_structure)
        
        # Bug Fix Triggers
        bug_discovery = TriggerPattern(
            "bug_error_discovery",
            MemoryCollection.BUGS_AND_FIXES,
            [AgentRole.CLAUDE, AgentRole.GEMINI, AgentRole.CASCADE],
            priority=10  # High priority
        )
        bug_discovery.add_event_type(TriggerEventType.ERROR_DETECTED)
        bug_discovery.add_keyword_pattern(r"error|exception|fail|bug|issue")
        bug_discovery.add_content_pattern(r"traceback|exception|error:|failed")
        bug_discovery.set_template_generator(self._generate_bug_fix_template)
        bug_discovery.auto_tags = ["error_discovery", "debugging"]
        self.register_trigger(bug_discovery)
        
        # Solution implementation
        bug_solution = TriggerPattern(
            "bug_solution_implementation",
            MemoryCollection.BUGS_AND_FIXES,
            [AgentRole.CLAUDE, AgentRole.GEMINI],
            priority=20
        )
        bug_solution.add_event_type(TriggerEventType.SOLUTION_IMPLEMENTED)
        bug_solution.add_keyword_pattern(r"fix|resolve|solution|debug")
        bug_solution.add_content_pattern(r"fixed|resolved|solution|patch")
        bug_solution.set_template_generator(self._generate_bug_fix_template)
        bug_solution.auto_tags = ["solution", "fix_implemented"]
        self.register_trigger(bug_solution)
        
        # API Integration Triggers
        api_completion = TriggerPattern(
            "api_integration_completion",
            MemoryCollection.API_INTEGRATION,
            [AgentRole.CLAUDE, AgentRole.CASCADE],
            priority=30
        )
        api_completion.add_event_type(TriggerEventType.INTEGRATION_COMPLETED)
        api_completion.add_keyword_pattern(r"API|integration|service.*config")
        api_completion.add_file_pattern(r"client\.py$|config.*\.py$|\.env")
        api_completion.set_template_generator(self._generate_api_integration_template)
        api_completion.auto_tags = ["api_integration", "service_config"]
        self.register_trigger(api_completion)
        
        # Config changes
        api_config = TriggerPattern(
            "api_configuration_change",
            MemoryCollection.API_INTEGRATION,
            [AgentRole.CLAUDE, AgentRole.CASCADE],
            priority=40
        )
        api_config.add_event_type(TriggerEventType.CONFIG_CHANGE)
        api_config.add_file_pattern(r"\.env|config.*\.py$|docker-compose.*\.yml$")
        api_config.add_keyword_pattern(r"API.*key|endpoint|rate.*limit")
        api_config.set_template_generator(self._generate_api_integration_template)
        api_config.auto_tags = ["configuration", "api_setup"]
        self.register_trigger(api_config)
        
        # Development Progress Triggers
        milestone_trigger = TriggerPattern(
            "development_milestone_achievement",
            MemoryCollection.DEVELOPMENT_PROGRESS,
            [AgentRole.CLAUDE, AgentRole.GEMINI, AgentRole.CASCADE],
            priority=50
        )
        milestone_trigger.add_event_type(TriggerEventType.MILESTONE_ACHIEVED)
        milestone_trigger.add_keyword_pattern(r"milestone|complete|deploy|release")
        milestone_trigger.set_template_generator(self._generate_feature_development_template)
        milestone_trigger.auto_tags = ["milestone", "progress"]
        self.register_trigger(milestone_trigger)
        
        # Feature completion
        feature_completion = TriggerPattern(
            "feature_development_completion",
            MemoryCollection.DEVELOPMENT_PROGRESS,
            [AgentRole.CLAUDE, AgentRole.GEMINI],
            priority=60
        )
        feature_completion.add_event_type(TriggerEventType.CODE_COMMIT)
        feature_completion.add_keyword_pattern(r"feature.*complete|implement.*finish")
        feature_completion.add_content_pattern(r"feat:|feature:|implement")
        feature_completion.set_template_generator(self._generate_feature_development_template)
        feature_completion.auto_tags = ["feature_completion", "development"]
        self.register_trigger(feature_completion)
        
        # Agent Coordination Triggers
        handoff_trigger = TriggerPattern(
            "agent_coordination_handoff",
            MemoryCollection.AGENT_COORDINATION,
            [AgentRole.CASCADE],  # Usually initiated by cascade
            priority=20
        )
        handoff_trigger.add_event_type(TriggerEventType.AGENT_HANDOFF)
        handoff_trigger.add_keyword_pattern(r"handoff|transition|coordinate")
        handoff_trigger.set_template_generator(self._generate_coordination_template)
        handoff_trigger.auto_tags = ["handoff", "coordination"]
        self.register_trigger(handoff_trigger)
    
    def _extract_severity(self, event: TriggerEvent) -> str:
        """Extract severity from event content"""
        content_lower = event.content.lower()
        
        if any(word in content_lower for word in ['critical', 'fatal', 'emergency']):
            return "critical"
        elif any(word in content_lower for word in ['error', 'fail', 'broken']):
            return "high"
        elif any(word in content_lower for word in ['warning', 'issue', 'problem']):
            return "medium"
        else:
            return "low"
    
    def _extract_category(self, event: TriggerEvent) -> str:
        """Extract category from event content and file paths"""
        content_lower = event.content.lower()
        file_paths_str = " ".join(event.file_paths).lower()
        
        # Architecture categories
        if any(word in content_lower for word in ['import', 'module', 'structure']):
            return "import_structure"
        elif any(word in content_lower for word in ['database', 'schema', 'migration']):
            return "database"
        elif any(word in content_lower for word in ['api', 'endpoint', 'service']):
            return "api_integration"
        elif any(word in content_lower for word in ['security', 'auth', 'permission']):
            return "security"
        elif any(word in content_lower for word in ['performance', 'optimize', 'cache']):
            return "performance"
        
        # Bug categories
        elif any(word in content_lower for word in ['session', 'leak', 'memory']):
            return "session_leak"
        elif any(word in content_lower for word in ['timeout', 'slow', 'hang']):
            return "api_timeout"
        elif any(word in content_lower for word in ['ui', 'frontend', 'display']):
            return "ui_issue"
        
        return "general"
    
    def _extract_affected_services(self, event: TriggerEvent) -> List[str]:
        """Extract affected services from event"""
        services = []
        content_lower = event.content.lower()
        file_paths_str = " ".join(event.file_paths).lower()
        
        service_patterns = {
            'OpenAI': ['openai', 'gpt', 'embedding'],
            'Weaviate': ['weaviate', 'vector', 'search'],
            'CoreLogic': ['corelogic', 'property', 'valuation'],
            'Domain': ['domain', 'listing', 'property'],
            'PostgreSQL': ['postgres', 'database', 'sql'],
            'Redis': ['redis', 'cache', 'session'],
            'TimescaleDB': ['timescale', 'timeseries', 'metrics']
        }
        
        for service, patterns in service_patterns.items():
            if any(pattern in content_lower or pattern in file_paths_str 
                   for pattern in patterns):
                services.append(service)
        
        return services
    
    def _generate_architecture_template(self, event: TriggerEvent) -> Dict[str, Any]:
        """Generate architecture decision template"""
        category = self._extract_category(event)
        severity = self._extract_severity(event)
        
        return create_architecture_memory(
            agent=event.agent_role,
            decision_title=f"Architecture change detected in {', '.join(event.file_paths[:3])}",
            category=category,
            priority=severity,
            rationale={
                "problem": f"Automatic detection of {category} changes",
                "reasoning": "Changes detected through file monitoring and pattern analysis"
            },
            impact={
                "scope": f"Files: {', '.join(event.file_paths)}",
                "breaking_changes": "To be determined",
                "migration_required": "false"
            },
            implementation={
                "files_affected": event.file_paths,
                "code_patterns": "Auto-detected patterns",
                "dependencies": "To be analyzed"
            },
            validation={
                "testing_strategy": "Automated validation pending",
                "success_criteria": "System stability maintained",
                "rollback_plan": "Version control rollback available"
            },
            metadata={
                "auto_detected": True,
                "event_type": event.event_type.value,
                "session_id": event.session_id,
                "detection_keywords": list(event.keywords)
            }
        )
    
    def _generate_bug_fix_template(self, event: TriggerEvent) -> Dict[str, Any]:
        """Generate bug fix template"""
        severity = self._extract_severity(event)
        category = self._extract_category(event)
        
        return create_bug_fix_memory(
            agent=event.agent_role,
            bug_title=f"Issue detected: {category}",
            severity=severity,
            category=category,
            affected_components=self._extract_affected_services(event),
            symptoms={
                "description": event.content[:500],  # First 500 chars
                "frequency": "detected",
                "error_messages": event.content if "error" in event.content.lower() else ""
            },
            root_cause={
                "analysis": "Auto-detected issue requiring investigation",
                "code_location": event.file_paths[0] if event.file_paths else "Unknown"
            },
            solution={
                "approach": "Investigation and resolution pending",
                "files_modified": event.file_paths if event.event_type == TriggerEventType.SOLUTION_IMPLEMENTED else []
            },
            validation={
                "testing_performed": "Automated detection",
                "verification_criteria": "System stability and error resolution"
            },
            metadata={
                "auto_detected": True,
                "event_type": event.event_type.value,
                "session_id": event.session_id,
                "detection_keywords": list(event.keywords)
            }
        )
    
    def _generate_api_integration_template(self, event: TriggerEvent) -> Dict[str, Any]:
        """Generate API integration template"""
        services = self._extract_affected_services(event)
        service = services[0] if services else "Unknown"
        
        status = "configured" if event.event_type == TriggerEventType.INTEGRATION_COMPLETED else "pending"
        
        return create_api_integration_memory(
            agent=event.agent_role,
            service=service,
            status=status,
            configuration={
                "auto_detected": True,
                "files_involved": event.file_paths,
                "detection_method": "Pattern matching"
            },
            endpoints=[] if event.event_type == TriggerEventType.CONFIG_CHANGE else [],
            issues=[] if status == "configured" else ["Configuration pending validation"],
            next_steps=["Validate configuration", "Test integration", "Monitor performance"],
            metadata={
                "auto_detected": True,
                "event_type": event.event_type.value,
                "session_id": event.session_id,
                "detection_keywords": list(event.keywords),
                "affected_services": services
            }
        )
    
    def _generate_feature_development_template(self, event: TriggerEvent) -> Dict[str, Any]:
        """Generate feature development template"""
        category = self._extract_category(event)
        severity = self._extract_severity(event)
        
        return create_feature_development_memory(
            agent=event.agent_role,
            feature_title=f"Development progress: {category}",
            category=category,
            priority=severity,
            requirements={
                "functional": "Auto-detected development activity",
                "acceptance_criteria": "Code changes successfully implemented"
            },
            implementation={
                "files_created": [],
                "files_modified": event.file_paths,
                "code_patterns": "To be analyzed"
            },
            progress_tracking={
                "current_status": "in_progress" if event.event_type != TriggerEventType.MILESTONE_ACHIEVED else "completed",
                "completion_percentage": 100 if event.event_type == TriggerEventType.MILESTONE_ACHIEVED else 50
            },
            metadata={
                "auto_detected": True,
                "event_type": event.event_type.value,
                "session_id": event.session_id,
                "detection_keywords": list(event.keywords)
            }
        )
    
    def _generate_coordination_template(self, event: TriggerEvent) -> Dict[str, Any]:
        """Generate agent coordination template"""
        return create_coordination_memory(
            agent=event.agent_role,
            event_title="Agent coordination detected",
            event_type="handoff",
            initiating_agent=event.agent_role.value,
            target_agents=["claude", "gemini"],  # Default targets
            context={
                "current_task": "Auto-detected coordination event",
                "status": "detected",
                "context_preserved": event.content[:200]
            },
            handoff_details={
                "work_completed": "Activity detected through monitoring",
                "next_steps": ["Validate handoff", "Continue work", "Update status"]
            },
            outcomes={
                "results_achieved": "Coordination event captured",
                "next_coordination": "As needed"
            },
            metadata={
                "auto_detected": True,
                "event_type": event.event_type.value,
                "session_id": event.session_id,
                "detection_keywords": list(event.keywords)
            }
        )


class AgentActivityMonitor:
    """Monitor agent activities and generate trigger events"""
    
    def __init__(self, trigger_engine: AutoStoreTriggerEngine):
        self.trigger_engine = trigger_engine
        self.session_activities: Dict[str, List[TriggerEvent]] = {}
    
    def monitor_file_changes(self, agent_role: AgentRole, session_id: str, 
                           file_paths: List[str], content: str) -> List[Dict[str, Any]]:
        """Monitor file changes and generate memories"""
        event = TriggerEvent(
            event_type=TriggerEventType.FILE_CHANGE,
            agent_role=agent_role,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            file_paths=file_paths,
            content=content,
            keywords=self._extract_keywords(content)
        )
        
        return self.trigger_engine.evaluate_event(event)
    
    def monitor_error_detection(self, agent_role: AgentRole, session_id: str,
                              error_content: str, file_paths: List[str] = None) -> List[Dict[str, Any]]:
        """Monitor error detection and generate memories"""
        event = TriggerEvent(
            event_type=TriggerEventType.ERROR_DETECTED,
            agent_role=agent_role,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            file_paths=file_paths or [],
            content=error_content,
            keywords=self._extract_keywords(error_content),
            severity=self.trigger_engine._extract_severity(
                type('Event', (), {'content': error_content})()
            )
        )
        
        return self.trigger_engine.evaluate_event(event)
    
    def monitor_solution_implementation(self, agent_role: AgentRole, session_id: str,
                                      solution_content: str, file_paths: List[str]) -> List[Dict[str, Any]]:
        """Monitor solution implementation and generate memories"""
        event = TriggerEvent(
            event_type=TriggerEventType.SOLUTION_IMPLEMENTED,
            agent_role=agent_role,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            file_paths=file_paths,
            content=solution_content,
            keywords=self._extract_keywords(solution_content)
        )
        
        return self.trigger_engine.evaluate_event(event)
    
    def monitor_integration_completion(self, agent_role: AgentRole, session_id: str,
                                     service: str, config_details: str) -> List[Dict[str, Any]]:
        """Monitor API integration completion"""
        event = TriggerEvent(
            event_type=TriggerEventType.INTEGRATION_COMPLETED,
            agent_role=agent_role,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            content=config_details,
            keywords=self._extract_keywords(config_details) | {service.lower()},
            metadata={"service": service}
        )
        
        return self.trigger_engine.evaluate_event(event)
    
    def monitor_milestone_achievement(self, agent_role: AgentRole, session_id: str,
                                    milestone: str, details: str) -> List[Dict[str, Any]]:
        """Monitor milestone achievements"""
        event = TriggerEvent(
            event_type=TriggerEventType.MILESTONE_ACHIEVED,
            agent_role=agent_role,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            content=details,
            keywords=self._extract_keywords(details) | {milestone.lower()},
            metadata={"milestone": milestone}
        )
        
        return self.trigger_engine.evaluate_event(event)
    
    def monitor_agent_handoff(self, from_agent: AgentRole, to_agent: AgentRole,
                            session_id: str, handoff_context: str) -> List[Dict[str, Any]]:
        """Monitor agent handoffs"""
        event = TriggerEvent(
            event_type=TriggerEventType.AGENT_HANDOFF,
            agent_role=from_agent,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            content=handoff_context,
            keywords=self._extract_keywords(handoff_context),
            metadata={"to_agent": to_agent.value, "from_agent": from_agent.value}
        )
        
        return self.trigger_engine.evaluate_event(event)
    
    def _extract_keywords(self, content: str) -> Set[str]:
        """Extract relevant keywords from content"""
        keywords = set()
        content_lower = content.lower()
        
        # Technical keywords
        tech_keywords = [
            'api', 'database', 'schema', 'migration', 'import', 'export',
            'error', 'exception', 'bug', 'fix', 'solution', 'debug',
            'performance', 'optimize', 'cache', 'memory', 'cpu',
            'security', 'auth', 'permission', 'validation',
            'test', 'integration', 'deployment', 'config',
            'feature', 'enhancement', 'refactor', 'cleanup'
        ]
        
        for keyword in tech_keywords:
            if keyword in content_lower:
                keywords.add(keyword)
        
        # Extract service names
        services = ['openai', 'weaviate', 'corelogic', 'domain', 'postgres', 'redis']
        for service in services:
            if service in content_lower:
                keywords.add(service)
        
        return keywords


# Convenience function for easy integration
def create_auto_store_system() -> tuple[AutoStoreTriggerEngine, AgentActivityMonitor]:
    """Create and configure auto-store trigger system"""
    trigger_engine = AutoStoreTriggerEngine()
    monitor = AgentActivityMonitor(trigger_engine)
    return trigger_engine, monitor