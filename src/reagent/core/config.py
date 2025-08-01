"""Configuration settings for ReAgent Sydney."""

from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()


class DatabaseSettings(BaseSettings):
    """Database configuration."""
    
    url: str = Field(default="postgresql+asyncpg://reagent:password@localhost:5432/reagent")
    # Optimized for 50+ concurrent users
    pool_size: int = Field(default=20)  # Increased from 5
    max_overflow: int = Field(default=30)  # Increased from 10
    pool_timeout: int = Field(default=30)
    pool_recycle: int = Field(default=3600)  # 1 hour
    pool_pre_ping: bool = Field(default=True)
    echo: bool = Field(default=False)
    
    # Read replica configurations for load balancing
    read_replicas: List[str] = Field(default=[])
    analytics_replica_url: Optional[str] = Field(default=None)
    
    # Query optimization settings
    statement_timeout: int = Field(default=300)  # 5 minutes
    lock_timeout: int = Field(default=30)  # 30 seconds


class RedisSettings(BaseSettings):
    """Redis configuration."""
    
    url: str = Field(default="redis://localhost:6379/0")
    # Optimized for 50+ concurrent users
    max_connections: int = Field(default=50)  # Increased from 10
    retry_on_timeout: bool = Field(default=True)
    ttl: int = Field(default=3600)  # Default TTL in seconds
    
    # Connection pool settings
    socket_connect_timeout: int = Field(default=5)
    socket_timeout: int = Field(default=5)
    health_check_interval: int = Field(default=30)
    
    # Memory optimization
    max_memory_policy: str = Field(default="allkeys-lru")
    max_memory: str = Field(default="512mb")


class WeaviateSettings(BaseSettings):
    """Weaviate vector database configuration."""
    
    url: str = Field(default="http://localhost:8080")
    api_key: Optional[str] = Field(default=None)
    timeout: int = Field(default=30)
    
    # Performance optimization settings
    query_defaults_limit: int = Field(default=50)
    query_maximum_results: int = Field(default=10000)
    batch_size: int = Field(default=100)
    
    # Connection pool settings
    max_connections: int = Field(default=20)
    connection_timeout: int = Field(default=15)


class APISettings(BaseSettings):
    """External API configuration."""
    
    domain_api_key: Optional[str] = Field(default=None)
    rea_api_key: Optional[str] = Field(default=None)
    corelogic_api_key: Optional[str] = Field(default=None)
    corelogic_secret: Optional[str] = Field(default=None)
    corelogic_base_url: str = Field(default="https://api.corelogic.asia")
    nsw_lpi_api_key: Optional[str] = Field(default=None)
    openai_api_key: Optional[str] = Field(default=None)
    
    # Rate limiting
    domain_rate_limit: int = Field(default=1000)  # calls per day
    rea_rate_limit: int = Field(default=500)      # calls per day
    corelogic_rate_limit: int = Field(default=2000)  # calls per day


class CrewAISettings(BaseSettings):
    """CrewAI configuration (Legacy - being migrated to LangGraph)."""
    
    # Optimized for concurrent agent execution
    max_workers: int = Field(default=8)  # Increased from 4
    task_timeout: int = Field(default=300)  # 5 minutes
    retry_attempts: int = Field(default=3)
    enable_logging: bool = Field(default=True)
    verbose: bool = Field(default=False)
    max_execution_time: int = Field(default=600)  # 10 minutes
    
    # Resource management
    memory_limit_mb: int = Field(default=2048)
    cpu_limit: float = Field(default=1.5)
    queue_maxsize: int = Field(default=100)


class LangGraphSettings(BaseSettings):
    """LangGraph configuration for agent orchestration."""
    
    # Core LangGraph settings
    enable_checkpoints: bool = Field(default=True)
    checkpoint_ttl_hours: int = Field(default=72)  # 3 days
    max_concurrent_workflows: int = Field(default=10)
    workflow_timeout_seconds: int = Field(default=1800)  # 30 minutes
    
    # Node execution settings
    node_timeout_seconds: int = Field(default=300)  # 5 minutes
    max_node_retries: int = Field(default=3)
    retry_delay_seconds: int = Field(default=60)
    enable_node_interrupts: bool = Field(default=True)
    
    # Memory and persistence
    checkpoint_database_url: Optional[str] = Field(default=None)  # Uses main DB if None
    enable_state_compression: bool = Field(default=True)
    max_checkpoint_size_mb: int = Field(default=50)
    
    # Performance optimization
    enable_parallel_execution: bool = Field(default=True)
    max_parallel_nodes: int = Field(default=4)
    batch_size: int = Field(default=10)
    
    # Monitoring and debugging
    enable_tracing: bool = Field(default=True)
    enable_metrics: bool = Field(default=True)
    log_state_transitions: bool = Field(default=False)  # Can be verbose
    
    # Resource limits
    memory_limit_mb: int = Field(default=4096)  # Higher than CrewAI
    cpu_limit: float = Field(default=2.0)
    
    # API integration
    enable_streaming: bool = Field(default=True)
    streaming_buffer_size: int = Field(default=1000)
    
    # Cost management
    enable_cost_tracking: bool = Field(default=True)
    max_cost_per_workflow: float = Field(default=10.0)  # USD
    cost_alert_threshold: float = Field(default=5.0)  # USD


class ByteRoverSettings(BaseSettings):
    """ByteRover memory layer configuration."""
    
    workspace_key: str = Field(default="pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c")
    api_url: str = Field(default="https://mcp.byterover.dev")
    timeout: int = Field(default=30)
    
    # Memory management
    enable_hooks: bool = Field(default=True)
    auto_capture_errors: bool = Field(default=True)
    auto_capture_progress: bool = Field(default=True)
    
    # Performance settings
    max_memory_entries_per_query: int = Field(default=100)
    memory_ttl_hours: int = Field(default=168)  # 1 week
    enable_caching: bool = Field(default=True)


class Settings(BaseSettings):
    """Main application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_nested_delimiter="__",
        extra="ignore"  # Allow extra fields in .env file
    )
    
    # App metadata
    app_name: str = Field(default="ReAgent Sydney")
    version: str = Field(default="0.1.0")
    debug: bool = Field(default=False)
    environment: str = Field(default="development")
    
    # API configuration
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    api_workers: int = Field(default=1)
    
    # Security
    secret_key: str = Field(default="your-secret-key-change-in-production")
    allowed_hosts: List[str] = Field(default=["*"])
    cors_origins: List[str] = Field(default=["http://localhost:3000"])
    
    # Logging
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")
    
    # External services
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    cache: RedisSettings = Field(default_factory=RedisSettings)  # Alias for redis
    weaviate: WeaviateSettings = Field(default_factory=WeaviateSettings)
    apis: APISettings = Field(default_factory=APISettings)
    crewai: CrewAISettings = Field(default_factory=CrewAISettings)  # Legacy
    langgraph: LangGraphSettings = Field(default_factory=LangGraphSettings)
    byterover: ByteRoverSettings = Field(default_factory=ByteRoverSettings)


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get global settings instance."""
    return settings