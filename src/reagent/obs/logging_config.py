"""
ReAgent Sydney - Advanced Logging Configuration

Production-ready logging configuration with correlation tracking,
structured JSON output, and integration with observability stack.
"""

import os
import logging
import logging.config
from typing import Dict, Any, Optional
from pythonjsonlogger import jsonlogger

from reagent.utils.logging.structured_logger import (
    configure_structured_logging,
    setup_logging_for_production,
    setup_logging_for_development
)

class ReAgentJsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter for ReAgent Sydney with enhanced fields."""
    
    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]):
        """Add ReAgent-specific fields to log records."""
        super().add_fields(log_record, record, message_dict)
        
        # Add ReAgent service information
        log_record['service'] = 'reagent-sydney'
        log_record['version'] = '2.0.0'
        log_record['environment'] = os.getenv('ENVIRONMENT', 'production')
        
        # Add Sydney market context
        log_record['market'] = 'sydney'
        log_record['timezone'] = 'Australia/Sydney'
        
        # Add observability correlation
        if hasattr(record, 'correlation_id'):
            log_record['correlation_id'] = record.correlation_id
        if hasattr(record, 'trace_id'):
            log_record['trace_id'] = record.trace_id
        if hasattr(record, 'span_id'):
            log_record['span_id'] = record.span_id
            
        # Add business context
        if hasattr(record, 'agent_name'):
            log_record['agent'] = record.agent_name
        if hasattr(record, 'workflow_name'):
            log_record['workflow'] = record.workflow_name
        if hasattr(record, 'suburb'):
            log_record['suburb'] = record.suburb
        if hasattr(record, 'property_id'):
            log_record['property_id'] = record.property_id
        if hasattr(record, 'buyer_id'):
            log_record['buyer_id'] = record.buyer_id
            
        # Add performance metrics
        if hasattr(record, 'duration_ms'):
            log_record['duration_ms'] = record.duration_ms
        if hasattr(record, 'memory_usage_mb'):
            log_record['memory_usage_mb'] = record.memory_usage_mb
            
        # Add error context
        if hasattr(record, 'error_category'):
            log_record['error_category'] = record.error_category
        if hasattr(record, 'error_severity'):
            log_record['error_severity'] = record.error_severity

LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {
            '()': ReAgentJsonFormatter,
            'format': '%(asctime)s %(name)s %(levelname)s %(message)s'
        },
        'console': {
            'format': '[%(asctime)s] %(name)s %(levelname)s: %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S'
        },
        'detailed': {
            'format': '[%(asctime)s] %(name)s %(levelname)s [%(filename)s:%(lineno)d] %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S'
        }
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': 'INFO',
            'formatter': 'console',
            'stream': 'ext://sys.stdout'
        },
        'json_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': 'json',
            'filename': '/var/log/reagent/application.json',
            'maxBytes': 100 * 1024 * 1024,  # 100MB
            'backupCount': 10,
            'encoding': 'utf8'
        },
        'error_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'ERROR',
            'formatter': 'json',
            'filename': '/var/log/reagent/errors.json',
            'maxBytes': 50 * 1024 * 1024,  # 50MB
            'backupCount': 5,
            'encoding': 'utf8'
        },
        'agent_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': 'json',
            'filename': '/var/log/reagent/agents.json',
            'maxBytes': 100 * 1024 * 1024,  # 100MB
            'backupCount': 10,
            'encoding': 'utf8'
        },
        'property_intelligence_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': 'json',
            'filename': '/var/log/reagent/property-intelligence.json',
            'maxBytes': 100 * 1024 * 1024,  # 100MB
            'backupCount': 10,
            'encoding': 'utf8'
        },
        'audit_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': 'json',
            'filename': '/var/log/reagent/audit.json',
            'maxBytes': 200 * 1024 * 1024,  # 200MB
            'backupCount': 20,
            'encoding': 'utf8'
        },
        'syslog': {
            'class': 'logging.handlers.SysLogHandler',
            'level': 'WARNING',
            'formatter': 'json',
            'address': ('localhost', 514),
            'facility': 'local0'
        }
    },
    'loggers': {
        'reagent': {
            'level': 'INFO',
            'handlers': ['console', 'json_file', 'error_file'],
            'propagate': False
        },
        'reagent.agents': {
            'level': 'INFO',
            'handlers': ['agent_file'],
            'propagate': True
        },
        'reagent.property_intelligence': {
            'level': 'INFO',
            'handlers': ['property_intelligence_file'],
            'propagate': True
        },
        'reagent.audit': {
            'level': 'INFO',
            'handlers': ['audit_file', 'syslog'],
            'propagate': False
        },
        'reagent.obs': {
            'level': 'DEBUG',
            'handlers': ['json_file'],
            'propagate': True
        },
        'uvicorn': {
            'level': 'INFO',
            'handlers': ['json_file'],
            'propagate': False
        },
        'uvicorn.access': {
            'level': 'INFO',
            'handlers': ['json_file'],
            'propagate': False
        },
        'sqlalchemy.engine': {
            'level': 'WARNING',
            'handlers': ['json_file'],
            'propagate': False
        },
        'redis': {
            'level': 'WARNING',
            'handlers': ['json_file'],
            'propagate': False
        },
        'weaviate': {
            'level': 'WARNING',
            'handlers': ['json_file'],
            'propagate': False
        }
    },
    'root': {
        'level': 'WARNING',
        'handlers': ['console', 'json_file']
    }
}

# Development logging configuration
DEV_LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'detailed': {
            'format': '[%(asctime)s] %(name)s %(levelname)s [%(filename)s:%(lineno)d] %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S'
        },
        'simple': {
            'format': '%(levelname)s: %(message)s'
        }
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': 'DEBUG',
            'formatter': 'detailed',
            'stream': 'ext://sys.stdout'
        },
        'file': {
            'class': 'logging.FileHandler',
            'level': 'DEBUG',
            'formatter': 'detailed',
            'filename': 'reagent-dev.log',
            'encoding': 'utf8'
        }
    },
    'loggers': {
        'reagent': {
            'level': 'DEBUG',
            'handlers': ['console', 'file'],
            'propagate': False
        }
    },
    'root': {
        'level': 'DEBUG',
        'handlers': ['console']
    }
}

def setup_logging(environment: str = None) -> None:
    """Setup logging configuration based on environment."""
    if environment is None:
        environment = os.getenv('ENVIRONMENT', 'production')
    
    if environment == 'development':
        logging.config.dictConfig(DEV_LOGGING_CONFIG)
        setup_logging_for_development()
    else:
        # Ensure log directories exist
        log_dirs = [
            '/var/log/reagent',
            os.path.dirname(os.path.abspath('reagent-dev.log'))
        ]
        
        for log_dir in log_dirs:
            if not os.path.exists(log_dir):
                try:
                    os.makedirs(log_dir, exist_ok=True)
                except OSError:
                    # Fall back to current directory if can't create /var/log
                    if log_dir == '/var/log/reagent':
                        # Update file paths to current directory
                        for handler in LOGGING_CONFIG['handlers'].values():
                            if 'filename' in handler and handler['filename'].startswith('/var/log/reagent/'):
                                handler['filename'] = handler['filename'].replace('/var/log/reagent/', './')
        
        logging.config.dictConfig(LOGGING_CONFIG)
        setup_logging_for_production()

def get_logger_with_context(
    name: str,
    correlation_id: str = None,
    trace_id: str = None,
    span_id: str = None,
    **context
) -> logging.Logger:
    """Get logger with correlation context pre-configured."""
    logger = logging.getLogger(name)
    
    # Create custom LoggerAdapter that adds context to all log records
    class ContextLogger(logging.LoggerAdapter):
        def process(self, msg, kwargs):
            extra = kwargs.get('extra', {})
            if correlation_id:
                extra['correlation_id'] = correlation_id
            if trace_id:
                extra['trace_id'] = trace_id
            if span_id:
                extra['span_id'] = span_id
            
            for key, value in context.items():
                extra[key] = value
                
            kwargs['extra'] = extra
            return msg, kwargs
    
    return ContextLogger(logger, {})

def setup_audit_logging() -> logging.Logger:
    """Setup dedicated audit logging for compliance and security."""
    audit_logger = logging.getLogger('reagent.audit')
    
    # Ensure audit logs are always written
    audit_logger.setLevel(logging.INFO)
    
    return audit_logger

def log_business_event(
    event_type: str,
    event_data: Dict[str, Any],
    correlation_id: str = None,
    severity: str = 'INFO',
    **context
) -> None:
    """Log business events for analytics and compliance."""
    logger = get_logger_with_context(
        'reagent.business_events',
        correlation_id=correlation_id,
        **context
    )
    
    event_record = {
        'event_type': event_type,
        'event_data': event_data,
        'business_context': True,
        'sydney_market': True
    }
    
    level = getattr(logging, severity.upper(), logging.INFO)
    logger.log(level, f"Business event: {event_type}", extra=event_record)

def log_property_intelligence_event(
    analysis_type: str,
    suburb: str,
    property_type: str,
    accuracy_score: float,
    duration_ms: float,
    correlation_id: str = None,
    **metadata
) -> None:
    """Log property intelligence analysis events."""
    logger = get_logger_with_context(
        'reagent.property_intelligence',
        correlation_id=correlation_id,
        suburb=suburb,
        property_type=property_type
    )
    
    intelligence_record = {
        'analysis_type': analysis_type,
        'suburb': suburb,
        'property_type': property_type,
        'accuracy_score': accuracy_score,
        'duration_ms': duration_ms,
        'intelligence_context': True,
        **metadata
    }
    
    logger.info(
        f"Property intelligence analysis completed: {analysis_type}",
        extra=intelligence_record
    )

def log_agent_coordination_event(
    workflow_name: str,
    participating_agents: list,
    coordination_type: str,
    duration_ms: float,
    success: bool,
    correlation_id: str = None,
    **metadata
) -> None:
    """Log agent coordination events for workflow analysis."""
    logger = get_logger_with_context(
        'reagent.agents',
        correlation_id=correlation_id,
        workflow_name=workflow_name
    )
    
    coordination_record = {
        'workflow_name': workflow_name,
        'participating_agents': participating_agents,
        'coordination_type': coordination_type,
        'duration_ms': duration_ms,
        'success': success,
        'agent_count': len(participating_agents),
        'coordination_context': True,
        **metadata  
    }
    
    level = logging.INFO if success else logging.WARNING
    logger.log(
        level,
        f"Agent coordination {'completed' if success else 'failed'}: {coordination_type}",
        extra=coordination_record
    )

def log_security_event(
    event_type: str,
    severity: str,
    user_id: str = None,
    ip_address: str = None,
    user_agent: str = None,
    correlation_id: str = None,
    **details
) -> None:
    """Log security events for audit and monitoring."""
    audit_logger = setup_audit_logging()
    
    security_record = {
        'event_type': event_type,
        'severity': severity,
        'user_id': user_id,
        'ip_address': ip_address,
        'user_agent': user_agent,
        'correlation_id': correlation_id,
        'security_context': True,
        'audit_event': True,
        **details
    }
    
    level = getattr(logging, severity.upper(), logging.WARNING)
    audit_logger.log(
        level,
        f"Security event: {event_type}",
        extra=security_record
    )

# Initialize logging on module import
if __name__ != '__main__':
    setup_logging()