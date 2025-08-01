-- ReAgent Sydney - LangGraph Infrastructure Tables
-- Adds necessary tables for LangGraph agent migration and state management

-- =============================================================================
-- LANGGRAPH CHECKPOINTS TABLE
-- =============================================================================

-- LangGraph checkpoints for state persistence
CREATE TABLE IF NOT EXISTS langgraph_checkpoints (
    thread_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    parent_checkpoint_id TEXT,
    type TEXT,
    checkpoint JSONB NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    PRIMARY KEY (thread_id, checkpoint_id)
);

-- Index for efficient checkpoint retrieval
CREATE INDEX IF NOT EXISTS idx_langgraph_checkpoints_thread_id ON langgraph_checkpoints (thread_id);
CREATE INDEX IF NOT EXISTS idx_langgraph_checkpoints_parent ON langgraph_checkpoints (parent_checkpoint_id);
CREATE INDEX IF NOT EXISTS idx_langgraph_checkpoints_created ON langgraph_checkpoints (created_at);

-- =============================================================================
-- LANGGRAPH WRITES TABLE
-- =============================================================================

-- LangGraph writes for tracking state transitions
CREATE TABLE IF NOT EXISTS langgraph_writes (
    thread_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    channel TEXT NOT NULL,
    type TEXT,
    value JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    PRIMARY KEY (thread_id, checkpoint_id, task_id, idx)
);

-- Index for efficient write retrieval
CREATE INDEX IF NOT EXISTS idx_langgraph_writes_thread_checkpoint ON langgraph_writes (thread_id, checkpoint_id);
CREATE INDEX IF NOT EXISTS idx_langgraph_writes_task ON langgraph_writes (task_id);
CREATE INDEX IF NOT EXISTS idx_langgraph_writes_channel ON langgraph_writes (channel);

-- =============================================================================
-- AGENT NODE STATES TABLE (Enhanced for LangGraph)
-- =============================================================================

-- Agent node state tracking for LangGraph workflows
CREATE TABLE IF NOT EXISTS agent_node_states (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- LangGraph integration
    thread_id TEXT NOT NULL,
    checkpoint_id TEXT,
    node_name VARCHAR(100) NOT NULL,
    
    -- Node execution details
    execution_id UUID,
    status VARCHAR(50) NOT NULL DEFAULT 'pending', -- 'pending', 'running', 'completed', 'failed', 'interrupted'
    
    -- State data
    input_state JSONB,
    output_state JSONB,
    error_data JSONB,
    
    -- Timing
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    duration_seconds INTEGER,
    
    -- Agent context
    agent_type VARCHAR(50), -- 'listing_watcher', 'buyer_matchmaker', etc.
    parent_node_id UUID,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    
    -- Metadata
    node_metadata JSONB DEFAULT '{}',
    
    -- Audit
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT fk_node_execution 
        FOREIGN KEY (execution_id) REFERENCES agent_executions(id) 
        ON DELETE CASCADE,
    CONSTRAINT fk_parent_node 
        FOREIGN KEY (parent_node_id) REFERENCES agent_node_states(id) 
        ON DELETE SET NULL,
    CONSTRAINT chk_duration_positive CHECK (duration_seconds >= 0),
    CONSTRAINT chk_retry_count CHECK (retry_count >= 0)
);

-- Indexes for efficient node state queries
CREATE INDEX IF NOT EXISTS idx_agent_node_states_thread ON agent_node_states (thread_id);
CREATE INDEX IF NOT EXISTS idx_agent_node_states_checkpoint ON agent_node_states (checkpoint_id);
CREATE INDEX IF NOT EXISTS idx_agent_node_states_execution ON agent_node_states (execution_id);
CREATE INDEX IF NOT EXISTS idx_agent_node_states_agent_type ON agent_node_states (agent_type);
CREATE INDEX IF NOT EXISTS idx_agent_node_states_status ON agent_node_states (status);
CREATE INDEX IF NOT EXISTS idx_agent_node_states_created ON agent_node_states (created_at);

-- =============================================================================
-- WORKFLOW ORCHESTRATION TABLE
-- =============================================================================

-- Workflow orchestration for LangGraph execution tracking
CREATE TABLE IF NOT EXISTS workflow_orchestrations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- Workflow identification
    workflow_name VARCHAR(100) NOT NULL,
    workflow_version VARCHAR(20) DEFAULT '1.0',
    thread_id TEXT NOT NULL,
    
    -- Execution lifecycle
    status VARCHAR(50) NOT NULL DEFAULT 'initialized', -- 'initialized', 'running', 'paused', 'completed', 'failed', 'cancelled'
    started_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,
    duration_seconds INTEGER,
    
    -- Input and output
    input_data JSONB NOT NULL DEFAULT '{}',
    output_data JSONB DEFAULT '{}',
    
    -- Configuration
    workflow_config JSONB DEFAULT '{}',
    interrupt_before TEXT[], -- Nodes to interrupt before
    interrupt_after TEXT[], -- Nodes to interrupt after
    
    -- Progress tracking
    current_node VARCHAR(100),
    nodes_completed TEXT[],
    nodes_failed TEXT[],
    total_nodes INTEGER,
    progress_percentage DECIMAL(5,2) DEFAULT 0.0,
    
    -- Resource tracking
    memory_usage_mb DECIMAL(8,2),
    cpu_usage_percent DECIMAL(5,2),
    api_calls_made INTEGER DEFAULT 0,
    cost_estimate DECIMAL(8,4) DEFAULT 0.0,
    
    -- Error handling
    error_details JSONB,
    last_error_node VARCHAR(100),
    retry_policy JSONB DEFAULT '{"max_retries": 3, "backoff_multiplier": 2}',
    
    -- Metadata
    orchestration_metadata JSONB DEFAULT '{}',
    tags TEXT[],
    
    -- Audit
    created_by VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_progress_percentage CHECK (progress_percentage BETWEEN 0 AND 100),
    CONSTRAINT chk_duration_positive CHECK (duration_seconds >= 0),
    CONSTRAINT chk_total_nodes CHECK (total_nodes >= 0)
);

-- Indexes for workflow orchestration
CREATE INDEX IF NOT EXISTS idx_workflow_orchestrations_thread ON workflow_orchestrations (thread_id);
CREATE INDEX IF NOT EXISTS idx_workflow_orchestrations_status ON workflow_orchestrations (status);
CREATE INDEX IF NOT EXISTS idx_workflow_orchestrations_workflow ON workflow_orchestrations (workflow_name);
CREATE INDEX IF NOT EXISTS idx_workflow_orchestrations_created ON workflow_orchestrations (created_at);
CREATE INDEX IF NOT EXISTS idx_workflow_orchestrations_current_node ON workflow_orchestrations (current_node);

-- =============================================================================
-- PERFORMANCE OPTIMIZATION VIEWS
-- =============================================================================

-- View for active workflow monitoring
CREATE OR REPLACE VIEW active_workflows AS
SELECT 
    id,
    workflow_name,
    thread_id,
    status,
    current_node,
    progress_percentage,
    started_at,
    EXTRACT(EPOCH FROM (NOW() - started_at))::INTEGER as runtime_seconds,
    nodes_completed,
    nodes_failed,
    api_calls_made,
    cost_estimate
FROM workflow_orchestrations 
WHERE status IN ('initialized', 'running', 'paused')
ORDER BY started_at DESC;

-- View for checkpoint health monitoring
CREATE OR REPLACE VIEW checkpoint_health AS
SELECT 
    thread_id,
    COUNT(*) as checkpoint_count,
    MAX(created_at) as latest_checkpoint,
    MIN(created_at) as first_checkpoint,
    EXTRACT(EPOCH FROM (MAX(created_at) - MIN(created_at)))::INTEGER as thread_duration_seconds,
    array_agg(DISTINCT type) as checkpoint_types
FROM langgraph_checkpoints 
GROUP BY thread_id
ORDER BY latest_checkpoint DESC;

-- =============================================================================
-- UPDATE SCHEMA COMMENTS
-- =============================================================================

INSERT INTO schema_comments (table_name, description) VALUES
('langgraph_checkpoints', 'LangGraph checkpoint storage for agent state persistence and recovery'),
('langgraph_writes', 'LangGraph write operations tracking for state transitions and debugging'),
('agent_node_states', 'Enhanced agent node execution states for LangGraph workflow integration'),
('workflow_orchestrations', 'Workflow orchestration tracking for complex multi-agent LangGraph executions')
ON CONFLICT (table_name) DO UPDATE SET 
    description = EXCLUDED.description,
    updated_at = NOW();

-- Add helpful comments for the migration team
COMMENT ON TABLE langgraph_checkpoints IS 'Core LangGraph checkpoint table - stores workflow state for persistence and recovery';
COMMENT ON TABLE langgraph_writes IS 'LangGraph writes table - tracks individual state transitions within workflows';
COMMENT ON TABLE agent_node_states IS 'Enhanced for LangGraph - tracks individual node execution within workflows';
COMMENT ON TABLE workflow_orchestrations IS 'High-level workflow tracking - monitors entire LangGraph workflow execution lifecycle';

-- =============================================================================
-- MONITORING METRICS PREPARATION
-- =============================================================================

-- Function to get workflow performance metrics
CREATE OR REPLACE FUNCTION get_workflow_metrics(
    p_time_range INTERVAL DEFAULT INTERVAL '24 hours'
) RETURNS TABLE(
    metric_name TEXT,
    metric_value NUMERIC,
    metric_unit TEXT,
    time_period TEXT
) AS $$
BEGIN
    RETURN QUERY
    WITH metrics AS (
        SELECT 
            'total_workflows' as name,
            COUNT(*)::NUMERIC as value,
            'count' as unit
        FROM workflow_orchestrations 
        WHERE created_at >= NOW() - p_time_range
        
        UNION ALL
        
        SELECT 
            'successful_workflows' as name,
            COUNT(*)::NUMERIC as value,
            'count' as unit
        FROM workflow_orchestrations 
        WHERE created_at >= NOW() - p_time_range AND status = 'completed'
        
        UNION ALL
        
        SELECT 
            'failed_workflows' as name,
            COUNT(*)::NUMERIC as value,
            'count' as unit
        FROM workflow_orchestrations 
        WHERE created_at >= NOW() - p_time_range AND status = 'failed'
        
        UNION ALL
        
        SELECT 
            'avg_execution_time' as name,
            COALESCE(AVG(duration_seconds), 0)::NUMERIC as value,
            'seconds' as unit
        FROM workflow_orchestrations 
        WHERE created_at >= NOW() - p_time_range AND duration_seconds IS NOT NULL
        
        UNION ALL
        
        SELECT 
            'total_api_calls' as name,
            COALESCE(SUM(api_calls_made), 0)::NUMERIC as value,
            'count' as unit
        FROM workflow_orchestrations 
        WHERE created_at >= NOW() - p_time_range
        
        UNION ALL
        
        SELECT 
            'estimated_cost' as name,
            COALESCE(SUM(cost_estimate), 0)::NUMERIC as value,
            'dollars' as unit
        FROM workflow_orchestrations 
        WHERE created_at >= NOW() - p_time_range
    )
    SELECT 
        m.name as metric_name,
        m.value as metric_value,
        m.unit as metric_unit,
        p_time_range::TEXT as time_period
    FROM metrics m;
END;
$$ LANGUAGE plpgsql;

-- Create indexes for performance monitoring
CREATE INDEX IF NOT EXISTS idx_workflow_orchestrations_performance 
ON workflow_orchestrations (created_at, status, duration_seconds);

CREATE INDEX IF NOT EXISTS idx_agent_node_states_performance 
ON agent_node_states (agent_type, status, created_at);