-- ========================================================================
-- ReAgent Sydney - Row-Level Security (RLS) Implementation
-- Multi-tenant data isolation with tenant_id based access control
-- ========================================================================

-- Add tenant_id column to all core tables if not exists
-- Properties table
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'properties' AND column_name = 'tenant_id') THEN
        ALTER TABLE properties ADD COLUMN tenant_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::UUID;
        CREATE INDEX IF NOT EXISTS idx_properties_tenant_id ON properties(tenant_id);
    END IF;
END $$;

-- Buyers table
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'buyers' AND column_name = 'tenant_id') THEN
        ALTER TABLE buyers ADD COLUMN tenant_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::UUID;
        CREATE INDEX IF NOT EXISTS idx_buyers_tenant_id ON buyers(tenant_id);
    END IF;
END $$;

-- Property matches table
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'property_matches' AND column_name = 'tenant_id') THEN
        ALTER TABLE property_matches ADD COLUMN tenant_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::UUID;
        CREATE INDEX IF NOT EXISTS idx_property_matches_tenant_id ON property_matches(tenant_id);
    END IF;
END $$;

-- Users table (auth)
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'users' AND column_name = 'tenant_id') THEN
        ALTER TABLE users ADD COLUMN tenant_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::UUID;
        CREATE INDEX IF NOT EXISTS idx_users_tenant_id ON users(tenant_id);
    END IF;
END $$;

-- Agent executions table
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'agent_executions' AND column_name = 'tenant_id') THEN
        ALTER TABLE agent_executions ADD COLUMN tenant_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::UUID;
        CREATE INDEX IF NOT EXISTS idx_agent_executions_tenant_id ON agent_executions(tenant_id);
    END IF;
END $$;

-- Market trends table
DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'market_trends' AND column_name = 'tenant_id') THEN
        ALTER TABLE market_trends ADD COLUMN tenant_id UUID NOT NULL DEFAULT '00000000-0000-0000-0000-000000000000'::UUID;
        CREATE INDEX IF NOT EXISTS idx_market_trends_tenant_id ON market_trends(tenant_id);
    END IF;
END $$;

-- =======================================================================
-- ENABLE ROW-LEVEL SECURITY ON ALL TENANT TABLES
-- =======================================================================

-- Properties and related tables
ALTER TABLE properties ENABLE ROW LEVEL SECURITY;
ALTER TABLE property_price_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE property_inspections ENABLE ROW LEVEL SECURITY;
ALTER TABLE property_market_metrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE property_interactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE price_changes ENABLE ROW LEVEL SECURITY;

-- Buyers and related tables
ALTER TABLE buyers ENABLE ROW LEVEL SECURITY;
ALTER TABLE buyer_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE property_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE buyer_search_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE buyer_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE buyer_segment_memberships ENABLE ROW LEVEL SECURITY;

-- Market data tables
ALTER TABLE market_trends ENABLE ROW LEVEL SECURITY;
ALTER TABLE suburb_stats ENABLE ROW LEVEL SECURITY;

-- Agent tables
ALTER TABLE agent_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_logs ENABLE ROW LEVEL SECURITY;

-- Auth tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- =======================================================================
-- TENANT CONTEXT FUNCTIONS
-- =======================================================================

-- Function to get current tenant from JWT token
CREATE OR REPLACE FUNCTION get_current_tenant_id()
RETURNS UUID AS $$
DECLARE
    tenant_id UUID;
BEGIN
    -- Try to get tenant_id from session variable set by application
    BEGIN
        tenant_id := current_setting('app.tenant_id')::UUID;
        RETURN tenant_id;
    EXCEPTION WHEN OTHERS THEN
        -- If no tenant context, deny access by returning null
        -- This will cause RLS policies to deny access
        RETURN NULL;
    END;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check if user is system admin
CREATE OR REPLACE FUNCTION is_system_admin()
RETURNS BOOLEAN AS $$
DECLARE
    user_role TEXT;
BEGIN
    BEGIN
        user_role := current_setting('app.user_role');
        RETURN user_role = 'system_admin';
    EXCEPTION WHEN OTHERS THEN
        RETURN FALSE;
    END;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check if user has cross-tenant access
CREATE OR REPLACE FUNCTION has_cross_tenant_access()
RETURNS BOOLEAN AS $$
DECLARE
    user_role TEXT;
BEGIN
    BEGIN
        user_role := current_setting('app.user_role');
        RETURN user_role IN ('system_admin', 'platform_admin', 'support_admin');
    EXCEPTION WHEN OTHERS THEN
        RETURN FALSE;
    END;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =======================================================================
-- ROW-LEVEL SECURITY POLICIES
-- =======================================================================

-- Properties table policies
DROP POLICY IF EXISTS tenant_isolation_policy ON properties;
CREATE POLICY tenant_isolation_policy ON properties
    FOR ALL 
    TO reagent_app_role
    USING (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    )
    WITH CHECK (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    );

-- Property price history policies
DROP POLICY IF EXISTS tenant_isolation_policy ON property_price_history;
CREATE POLICY tenant_isolation_policy ON property_price_history
    FOR ALL 
    TO reagent_app_role
    USING (
        property_id IN (
            SELECT id FROM properties 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Property inspections policies
DROP POLICY IF EXISTS tenant_isolation_policy ON property_inspections;
CREATE POLICY tenant_isolation_policy ON property_inspections
    FOR ALL 
    TO reagent_app_role
    USING (
        property_id IN (
            SELECT id FROM properties 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Property market metrics policies
DROP POLICY IF EXISTS tenant_isolation_policy ON property_market_metrics;
CREATE POLICY tenant_isolation_policy ON property_market_metrics
    FOR ALL 
    TO reagent_app_role
    USING (
        property_id IN (
            SELECT id FROM properties 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Buyers table policies
DROP POLICY IF EXISTS tenant_isolation_policy ON buyers;
CREATE POLICY tenant_isolation_policy ON buyers
    FOR ALL 
    TO reagent_app_role
    USING (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    )
    WITH CHECK (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    );

-- Buyer preferences policies
DROP POLICY IF EXISTS tenant_isolation_policy ON buyer_preferences;
CREATE POLICY tenant_isolation_policy ON buyer_preferences
    FOR ALL 
    TO reagent_app_role
    USING (
        buyer_id IN (
            SELECT id FROM buyers 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Property matches policies
DROP POLICY IF EXISTS tenant_isolation_policy ON property_matches;
CREATE POLICY tenant_isolation_policy ON property_matches
    FOR ALL 
    TO reagent_app_role
    USING (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    )
    WITH CHECK (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    );

-- Buyer search history policies
DROP POLICY IF EXISTS tenant_isolation_policy ON buyer_search_history;
CREATE POLICY tenant_isolation_policy ON buyer_search_history
    FOR ALL 
    TO reagent_app_role
    USING (
        buyer_id IN (
            SELECT id FROM buyers 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Property interactions policies
DROP POLICY IF EXISTS tenant_isolation_policy ON property_interactions;
CREATE POLICY tenant_isolation_policy ON property_interactions
    FOR ALL 
    TO reagent_app_role
    USING (
        buyer_id IN (
            SELECT id FROM buyers 
            WHERE tenant_id = get_current_tenant_id()
        ) AND property_id IN (
            SELECT id FROM properties 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Market trends policies (shared data with tenant context)
DROP POLICY IF EXISTS tenant_isolation_policy ON market_trends;
CREATE POLICY tenant_isolation_policy ON market_trends
    FOR ALL 
    TO reagent_app_role
    USING (
        tenant_id = get_current_tenant_id() OR 
        tenant_id = '00000000-0000-0000-0000-000000000000'::UUID OR -- Shared market data
        has_cross_tenant_access()
    )
    WITH CHECK (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    );

-- Suburb stats policies (shared market data)
DROP POLICY IF EXISTS tenant_isolation_policy ON suburb_stats;
CREATE POLICY tenant_isolation_policy ON suburb_stats
    FOR ALL 
    TO reagent_app_role
    USING (TRUE); -- Market data is shared across tenants

-- Agent executions policies
DROP POLICY IF EXISTS tenant_isolation_policy ON agent_executions;
CREATE POLICY tenant_isolation_policy ON agent_executions
    FOR ALL 
    TO reagent_app_role
    USING (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    )
    WITH CHECK (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    );

-- Agent tasks policies
DROP POLICY IF EXISTS tenant_isolation_policy ON agent_tasks;
CREATE POLICY tenant_isolation_policy ON agent_tasks
    FOR ALL 
    TO reagent_app_role
    USING (
        execution_id IN (
            SELECT id FROM agent_executions 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Agent logs policies
DROP POLICY IF EXISTS tenant_isolation_policy ON agent_logs;
CREATE POLICY tenant_isolation_policy ON agent_logs
    FOR ALL 
    TO reagent_app_role
    USING (
        execution_id IN (
            SELECT id FROM agent_executions 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- Users table policies
DROP POLICY IF EXISTS tenant_isolation_policy ON users;
CREATE POLICY tenant_isolation_policy ON users
    FOR ALL 
    TO reagent_app_role
    USING (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    )
    WITH CHECK (
        tenant_id = get_current_tenant_id() OR 
        has_cross_tenant_access()
    );

-- Price changes policies
DROP POLICY IF EXISTS tenant_isolation_policy ON price_changes;
CREATE POLICY tenant_isolation_policy ON price_changes
    FOR ALL 
    TO reagent_app_role
    USING (
        property_id IN (
            SELECT id FROM properties 
            WHERE tenant_id = get_current_tenant_id()
        ) OR has_cross_tenant_access()
    );

-- =======================================================================
-- DATABASE ROLES AND PERMISSIONS
-- =======================================================================

-- Create application role for tenant-aware access
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'reagent_app_role') THEN
        CREATE ROLE reagent_app_role;
    END IF;
END
$$;

-- Grant necessary permissions to application role
GRANT USAGE ON SCHEMA public TO reagent_app_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO reagent_app_role;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO reagent_app_role;

-- Ensure main application user inherits from app role
ALTER ROLE reagent INHERIT;
GRANT reagent_app_role TO reagent;

-- =======================================================================
-- AUDIT LOGGING SETUP
-- =======================================================================

-- Create audit log table for RLS violations and access patterns
CREATE TABLE IF NOT EXISTS security_audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    tenant_id UUID,
    user_id VARCHAR(100),
    action VARCHAR(50) NOT NULL, -- 'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'RLS_VIOLATION'
    table_name VARCHAR(100) NOT NULL,
    record_id UUID,
    client_ip INET,
    user_agent TEXT,
    session_id VARCHAR(100),
    success BOOLEAN DEFAULT TRUE,
    error_message TEXT,
    additional_context JSONB
);

-- Create index for efficient querying
CREATE INDEX IF NOT EXISTS idx_security_audit_log_timestamp ON security_audit_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_security_audit_log_tenant ON security_audit_log(tenant_id);
CREATE INDEX IF NOT EXISTS idx_security_audit_log_action ON security_audit_log(action);

-- Security audit log doesn't need RLS (system-level logging)
-- But restrict access to security admins only
ALTER TABLE security_audit_log ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS security_admin_only ON security_audit_log;
CREATE POLICY security_admin_only ON security_audit_log
    FOR ALL 
    TO reagent_app_role
    USING (has_cross_tenant_access());

-- =======================================================================
-- HELPER FUNCTIONS FOR APPLICATION LAYER
-- =======================================================================

-- Function to set tenant context for session
CREATE OR REPLACE FUNCTION set_tenant_context(
    tenant_uuid UUID,
    user_role_name TEXT DEFAULT 'viewer'
)
RETURNS VOID AS $$
BEGIN
    -- Set tenant context
    PERFORM set_config('app.tenant_id', tenant_uuid::TEXT, FALSE);
    PERFORM set_config('app.user_role', user_role_name, FALSE);
    
    -- Log the context setting
    INSERT INTO security_audit_log (
        tenant_id,
        action,
        table_name,
        success,
        additional_context
    ) VALUES (
        tenant_uuid,
        'SET_CONTEXT',
        'system',
        TRUE,
        jsonb_build_object(
            'user_role', user_role_name,
            'session_id', current_setting('app.session_id', TRUE)
        )
    );
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to clear tenant context
CREATE OR REPLACE FUNCTION clear_tenant_context()
RETURNS VOID AS $$
BEGIN
    PERFORM set_config('app.tenant_id', '', FALSE);
    PERFORM set_config('app.user_role', '', FALSE);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to validate tenant access
CREATE OR REPLACE FUNCTION validate_tenant_access(
    target_tenant_id UUID,
    required_permission TEXT DEFAULT 'read'
)
RETURNS BOOLEAN AS $$
DECLARE
    current_tenant UUID;
    user_role TEXT;
BEGIN
    current_tenant := get_current_tenant_id();
    user_role := current_setting('app.user_role', TRUE);
    
    -- System admins can access any tenant
    IF has_cross_tenant_access() THEN
        RETURN TRUE;
    END IF;
    
    -- Users can only access their own tenant
    IF current_tenant = target_tenant_id THEN
        RETURN TRUE;
    END IF;
    
    -- Log unauthorized access attempt
    INSERT INTO security_audit_log (
        tenant_id,
        action,
        table_name,
        success,
        error_message,
        additional_context
    ) VALUES (
        current_tenant,
        'UNAUTHORIZED_ACCESS',
        'tenant_validation',
        FALSE,
        'Attempted access to tenant: ' || target_tenant_id::TEXT,
        jsonb_build_object(
            'target_tenant', target_tenant_id,
            'current_tenant', current_tenant,
            'user_role', user_role,
            'permission', required_permission
        )
    );
    
    RETURN FALSE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =======================================================================
-- PERFORMANCE OPTIMIZATION
-- =======================================================================

-- Create composite indexes for efficient tenant queries
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_properties_tenant_listing 
    ON properties(tenant_id, listing_id) WHERE deleted_at IS NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_buyers_tenant_email 
    ON buyers(tenant_id, email) WHERE deleted_at IS NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_property_matches_tenant_buyer 
    ON property_matches(tenant_id, buyer_id, created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_agent_executions_tenant_status 
    ON agent_executions(tenant_id, status, started_at DESC);

-- =======================================================================
-- VALIDATION AND TESTING
-- =======================================================================

-- Create test function to validate RLS policies
CREATE OR REPLACE FUNCTION test_rls_policies()
RETURNS TABLE(
    test_name TEXT,
    table_name TEXT,
    passed BOOLEAN,
    message TEXT
) AS $$
DECLARE
    test_tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    test_tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    record_count INTEGER;
BEGIN
    -- Test 1: Properties isolation
    PERFORM set_tenant_context(test_tenant_1, 'agent');
    SELECT COUNT(*) INTO record_count FROM properties WHERE tenant_id = test_tenant_2;
    
    RETURN QUERY SELECT 
        'tenant_isolation'::TEXT,
        'properties'::TEXT,
        (record_count = 0)::BOOLEAN,
        CASE WHEN record_count = 0 
             THEN 'Properties properly isolated between tenants'
             ELSE 'SECURITY VIOLATION: Cross-tenant data visible'
        END;
    
    -- Reset context
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION test_rls_policies() IS 'Test RLS policies for proper tenant isolation';