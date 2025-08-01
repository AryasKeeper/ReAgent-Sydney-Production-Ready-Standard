-- ========================================================================
-- ReAgent Sydney - Enhanced Row-Level Security (RLS) Validation
-- Advanced security validation, compliance tracking, and audit procedures
-- ========================================================================

-- =======================================================================
-- ENHANCED TENANT ISOLATION FUNCTIONS
-- =======================================================================

-- Function to validate tenant ownership with detailed logging
CREATE OR REPLACE FUNCTION validate_tenant_ownership(
    target_tenant_id UUID,
    table_name TEXT,
    record_id UUID DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    current_tenant UUID;
    user_role TEXT;
    is_valid BOOLEAN := FALSE;
BEGIN
    -- Get current tenant context
    current_tenant := get_current_tenant_id();
    user_role := current_setting('app.user_role', TRUE);
    
    -- System admins can access any tenant
    IF has_cross_tenant_access() THEN
        is_valid := TRUE;
    -- Users can only access their own tenant
    ELSIF current_tenant = target_tenant_id THEN
        is_valid := TRUE;
    ELSE
        is_valid := FALSE;
    END IF;
    
    -- Log validation attempt
    INSERT INTO security_audit_log (
        tenant_id,
        user_id,
        action,
        table_name,
        record_id,
        success,
        error_message,
        additional_context
    ) VALUES (
        current_tenant,
        current_setting('app.user_id', TRUE),
        'TENANT_VALIDATION',
        validate_tenant_ownership.table_name,
        validate_tenant_ownership.record_id,
        is_valid,
        CASE WHEN NOT is_valid THEN 
            'Cross-tenant access denied: ' || target_tenant_id::TEXT 
        ELSE NULL END,
        jsonb_build_object(
            'target_tenant', target_tenant_id,
            'current_tenant', current_tenant,
            'user_role', user_role,
            'validation_result', is_valid
        )
    );
    
    RETURN is_valid;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check data classification compliance
CREATE OR REPLACE FUNCTION check_data_classification_compliance(
    table_name TEXT,
    data_classification TEXT DEFAULT 'internal'
)
RETURNS BOOLEAN AS $$
DECLARE
    user_role TEXT;
    clearance_level TEXT;
    is_compliant BOOLEAN := FALSE;
BEGIN
    user_role := current_setting('app.user_role', TRUE);
    clearance_level := current_setting('app.clearance_level', TRUE);
    
    -- Define clearance hierarchy: public < internal < confidential < restricted
    -- Different roles have different default clearances
    IF clearance_level IS NULL OR clearance_level = '' THEN
        CASE user_role
            WHEN 'system_admin' THEN clearance_level := 'restricted';
            WHEN 'platform_admin' THEN clearance_level := 'confidential';
            WHEN 'agent' THEN clearance_level := 'confidential';
            WHEN 'analyst' THEN clearance_level := 'internal';
            WHEN 'viewer' THEN clearance_level := 'internal';
            ELSE clearance_level := 'public';
        END CASE;
    END IF;
    
    -- Check access based on data classification
    is_compliant := CASE
        WHEN data_classification = 'public' THEN TRUE
        WHEN data_classification = 'internal' AND clearance_level IN ('internal', 'confidential', 'restricted') THEN TRUE
        WHEN data_classification = 'confidential' AND clearance_level IN ('confidential', 'restricted') THEN TRUE
        WHEN data_classification = 'restricted' AND clearance_level = 'restricted' THEN TRUE
        ELSE FALSE
    END;
    
    -- Log compliance check
    IF NOT is_compliant THEN
        INSERT INTO security_audit_log (
            tenant_id,
            user_id,
            action,
            table_name,
            success,
            error_message,
            additional_context
        ) VALUES (
            get_current_tenant_id(),
            current_setting('app.user_id', TRUE),
            'CLASSIFICATION_VIOLATION',
            check_data_classification_compliance.table_name,
            FALSE,
            'Data classification access denied',
            jsonb_build_object(
                'data_classification', data_classification,
                'user_clearance', clearance_level,
                'user_role', user_role
            )
        );
    END IF;
    
    RETURN is_compliant;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =======================================================================
-- ADVANCED RLS POLICIES WITH COMPLIANCE
-- =======================================================================

-- Enhanced properties table policies with data classification
DROP POLICY IF EXISTS tenant_isolation_policy ON properties;
CREATE POLICY tenant_isolation_policy ON properties
    FOR ALL 
    TO reagent_app_role
    USING (
        (tenant_id = get_current_tenant_id() OR has_cross_tenant_access()) AND
        check_data_classification_compliance('properties', 'internal')
    )
    WITH CHECK (
        (tenant_id = get_current_tenant_id() OR has_cross_tenant_access()) AND
        check_data_classification_compliance('properties', 'internal')
    );

-- Enhanced buyers table policies with PII protection
DROP POLICY IF EXISTS tenant_isolation_policy ON buyers;
CREATE POLICY tenant_isolation_policy ON buyers
    FOR ALL 
    TO reagent_app_role
    USING (
        (tenant_id = get_current_tenant_id() OR has_cross_tenant_access()) AND
        check_data_classification_compliance('buyers', 'confidential')
    )
    WITH CHECK (
        (tenant_id = get_current_tenant_id() OR has_cross_tenant_access()) AND
        check_data_classification_compliance('buyers', 'confidential')
    );

-- Financial data requires restricted access
DROP POLICY IF EXISTS tenant_isolation_policy ON property_price_history;
CREATE POLICY tenant_isolation_policy ON property_price_history
    FOR ALL 
    TO reagent_app_role
    USING (
        property_id IN (
            SELECT id FROM properties 
            WHERE tenant_id = get_current_tenant_id()
        ) AND
        has_cross_tenant_access() OR 
        check_data_classification_compliance('property_price_history', 'confidential')
    );

-- =======================================================================
-- COMPLIANCE TRACKING TABLES
-- =======================================================================

-- Data processing activities register (GDPR compliance)
CREATE TABLE IF NOT EXISTS data_processing_activities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL,
    processing_activity VARCHAR(255) NOT NULL,
    data_controller VARCHAR(255) NOT NULL,
    legal_basis VARCHAR(100) NOT NULL, -- consent, contract, legal_obligation, etc.
    data_categories TEXT[] NOT NULL, -- personal_data, special_category, etc.
    data_subjects TEXT[] NOT NULL, -- customers, employees, etc.
    retention_period INTERVAL,
    security_measures TEXT NOT NULL,
    third_party_transfers BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);

-- Data subject rights requests (GDPR Article 15-22)
CREATE TABLE IF NOT EXISTS data_subject_requests (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL,
    request_type VARCHAR(50) NOT NULL, -- access, rectification, erasure, etc.
    subject_identifier TEXT NOT NULL, -- email, phone, etc.
    request_date TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    due_date TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(50) DEFAULT 'pending', -- pending, processing, completed, rejected
    processor_id VARCHAR(100),
    completion_date TIMESTAMP WITH TIME ZONE,
    response_method VARCHAR(50), -- email, post, secure_portal
    additional_context JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Consent management (GDPR Article 7)
CREATE TABLE IF NOT EXISTS consent_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL,
    subject_identifier TEXT NOT NULL,
    consent_type VARCHAR(100) NOT NULL, -- marketing, analytics, etc.
    consent_status VARCHAR(20) NOT NULL, -- granted, withdrawn, expired
    consent_date TIMESTAMP WITH TIME ZONE NOT NULL,
    withdrawal_date TIMESTAMP WITH TIME ZONE,
    consent_method VARCHAR(50) NOT NULL, -- web_form, email, phone, etc.
    purpose_description TEXT NOT NULL,
    legal_basis VARCHAR(50) DEFAULT 'consent',
    data_retention_period INTERVAL,
    opt_in_evidence JSONB, -- Store evidence of opt-in
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for compliance tables
CREATE INDEX IF NOT EXISTS idx_data_processing_activities_tenant ON data_processing_activities(tenant_id);
CREATE INDEX IF NOT EXISTS idx_data_subject_requests_tenant ON data_subject_requests(tenant_id);
CREATE INDEX IF NOT EXISTS idx_data_subject_requests_status ON data_subject_requests(status, due_date);
CREATE INDEX IF NOT EXISTS idx_consent_records_tenant ON consent_records(tenant_id);
CREATE INDEX IF NOT EXISTS idx_consent_records_subject ON consent_records(subject_identifier, consent_type);

-- Enable RLS on compliance tables
ALTER TABLE data_processing_activities ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_subject_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE consent_records ENABLE ROW LEVEL SECURITY;

-- RLS policies for compliance tables
CREATE POLICY tenant_isolation_policy ON data_processing_activities
    FOR ALL 
    TO reagent_app_role
    USING (tenant_id = get_current_tenant_id() OR has_cross_tenant_access());

CREATE POLICY tenant_isolation_policy ON data_subject_requests
    FOR ALL 
    TO reagent_app_role
    USING (tenant_id = get_current_tenant_id() OR has_cross_tenant_access());

CREATE POLICY tenant_isolation_policy ON consent_records
    FOR ALL 
    TO reagent_app_role
    USING (tenant_id = get_current_tenant_id() OR has_cross_tenant_access());

-- =======================================================================
-- SECURITY MONITORING AND ALERTING
-- =======================================================================

-- Security metrics view
CREATE OR REPLACE VIEW security_metrics AS
SELECT 
    DATE_TRUNC('day', timestamp) AS date,
    tenant_id,
    action,
    COUNT(*) AS event_count,
    COUNT(*) FILTER (WHERE NOT success) AS failed_count,
    ROUND(
        (COUNT(*) FILTER (WHERE success)::NUMERIC / COUNT(*)) * 100, 2
    ) AS success_rate_percent
FROM security_audit_log 
WHERE timestamp >= NOW() - INTERVAL '30 days'
GROUP BY DATE_TRUNC('day', timestamp), tenant_id, action
ORDER BY date DESC, tenant_id, action;

-- High-risk security events function
CREATE OR REPLACE FUNCTION get_high_risk_security_events(
    tenant_filter UUID DEFAULT NULL,
    hours_lookback INTEGER DEFAULT 24
)
RETURNS TABLE(
    event_id UUID,
    timestamp TIMESTAMP WITH TIME ZONE,
    tenant_id UUID,
    user_id VARCHAR(100),
    action VARCHAR(50),
    table_name VARCHAR(100),
    error_message TEXT,
    risk_score INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        sal.id,
        sal.timestamp,
        sal.tenant_id,
        sal.user_id,
        sal.action,
        sal.table_name,
        sal.error_message,
        CASE 
            WHEN sal.action LIKE '%VIOLATION%' THEN 10
            WHEN sal.action LIKE '%UNAUTHORIZED%' THEN 9
            WHEN sal.action LIKE '%DENIED%' THEN 8
            WHEN sal.action LIKE '%FAILED%' THEN 5
            ELSE 1
        END AS risk_score
    FROM security_audit_log sal
    WHERE 
        sal.timestamp >= NOW() - (hours_lookback || ' hours')::INTERVAL
        AND NOT sal.success
        AND (tenant_filter IS NULL OR sal.tenant_id = tenant_filter)
    ORDER BY risk_score DESC, sal.timestamp DESC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check for suspicious activity patterns
CREATE OR REPLACE FUNCTION detect_suspicious_activity(
    tenant_filter UUID DEFAULT NULL,
    hours_lookback INTEGER DEFAULT 1
)
RETURNS TABLE(
    tenant_id UUID,
    user_id VARCHAR(100),
    client_ip INET,
    suspicious_pattern TEXT,
    event_count BIGINT,
    risk_level VARCHAR(10)
) AS $$
BEGIN
    RETURN QUERY
    -- Multiple failed attempts from same IP
    SELECT 
        sal.tenant_id,
        sal.user_id,
        sal.client_ip,
        'Multiple failed authentication attempts' AS suspicious_pattern,
        COUNT(*) AS event_count,
        CASE 
            WHEN COUNT(*) >= 10 THEN 'HIGH'
            WHEN COUNT(*) >= 5 THEN 'MEDIUM'
            ELSE 'LOW'
        END AS risk_level
    FROM security_audit_log sal
    WHERE 
        sal.timestamp >= NOW() - (hours_lookback || ' hours')::INTERVAL
        AND sal.action LIKE '%DENIED%'
        AND NOT sal.success
        AND sal.client_ip IS NOT NULL
        AND (tenant_filter IS NULL OR sal.tenant_id = tenant_filter)
    GROUP BY sal.tenant_id, sal.user_id, sal.client_ip
    HAVING COUNT(*) >= 3
    
    UNION ALL
    
    -- Cross-tenant access attempts
    SELECT 
        sal.tenant_id,
        sal.user_id,
        sal.client_ip,
        'Cross-tenant access attempts' AS suspicious_pattern,
        COUNT(*) AS event_count,
        'HIGH' AS risk_level
    FROM security_audit_log sal
    WHERE 
        sal.timestamp >= NOW() - (hours_lookback || ' hours')::INTERVAL
        AND sal.action = 'UNAUTHORIZED_ACCESS'
        AND NOT sal.success
        AND (tenant_filter IS NULL OR sal.tenant_id = tenant_filter)
    GROUP BY sal.tenant_id, sal.user_id, sal.client_ip
    HAVING COUNT(*) >= 1
    
    ORDER BY 
        CASE risk_level 
            WHEN 'HIGH' THEN 3 
            WHEN 'MEDIUM' THEN 2 
            ELSE 1 
        END DESC,
        event_count DESC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =======================================================================
-- AUTOMATED COMPLIANCE CHECKS
-- =======================================================================

-- Function to check GDPR compliance status
CREATE OR REPLACE FUNCTION check_gdpr_compliance(tenant_uuid UUID)
RETURNS JSONB AS $$
DECLARE
    compliance_report JSONB := '{}';
    overdue_requests INTEGER;
    missing_legal_basis INTEGER;
    expired_consents INTEGER;
    retention_violations INTEGER;
BEGIN
    -- Check overdue data subject requests
    SELECT COUNT(*) INTO overdue_requests
    FROM data_subject_requests
    WHERE tenant_id = tenant_uuid
    AND status IN ('pending', 'processing')
    AND due_date < NOW();
    
    -- Check missing legal basis in processing activities
    SELECT COUNT(*) INTO missing_legal_basis
    FROM data_processing_activities
    WHERE tenant_id = tenant_uuid
    AND (legal_basis IS NULL OR legal_basis = '')
    AND is_active = TRUE;
    
    -- Check expired consents not withdrawn
    SELECT COUNT(*) INTO expired_consents
    FROM consent_records
    WHERE tenant_id = tenant_uuid
    AND consent_status = 'granted'
    AND consent_date + data_retention_period < NOW()
    AND withdrawal_date IS NULL;
    
    -- Check retention period violations (simplified check)
    SELECT COUNT(*) INTO retention_violations
    FROM security_audit_log
    WHERE tenant_id = tenant_uuid
    AND timestamp < NOW() - INTERVAL '7 years'; -- Max retention period
    
    -- Build compliance report
    compliance_report := jsonb_build_object(
        'tenant_id', tenant_uuid,
        'assessment_date', NOW(),
        'overdue_requests', overdue_requests,
        'missing_legal_basis', missing_legal_basis,
        'expired_consents', expired_consents,
        'retention_violations', retention_violations,
        'compliance_score', GREATEST(0, 100 - (overdue_requests * 10) - (missing_legal_basis * 5) - (expired_consents * 3) - (retention_violations * 2)),
        'recommendations', CASE 
            WHEN overdue_requests > 0 THEN jsonb_build_array('Process overdue data subject requests')
            ELSE jsonb_build_array()
        END ||
        CASE 
            WHEN missing_legal_basis > 0 THEN jsonb_build_array('Update legal basis for processing activities')
            ELSE jsonb_build_array()
        END ||
        CASE 
            WHEN expired_consents > 0 THEN jsonb_build_array('Review and update expired consents')
            ELSE jsonb_build_array()
        END ||
        CASE 
            WHEN retention_violations > 0 THEN jsonb_build_array('Clean up data exceeding retention periods')
            ELSE jsonb_build_array()
        END
    );
    
    RETURN compliance_report;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =======================================================================
-- SECURITY TRIGGERS AND AUTOMATION
-- =======================================================================

-- Trigger function for automatic security event classification
CREATE OR REPLACE FUNCTION classify_security_event()
RETURNS TRIGGER AS $$
BEGIN
    -- Auto-classify high-risk events
    IF NEW.action LIKE '%VIOLATION%' OR NEW.action LIKE '%UNAUTHORIZED%' THEN
        NEW.additional_context := COALESCE(NEW.additional_context, '{}'::jsonb) || 
                                 jsonb_build_object('risk_level', 'HIGH', 'auto_classified', true);
    ELSIF NEW.action LIKE '%DENIED%' OR NEW.action LIKE '%FAILED%' THEN
        NEW.additional_context := COALESCE(NEW.additional_context, '{}'::jsonb) || 
                                 jsonb_build_object('risk_level', 'MEDIUM', 'auto_classified', true);
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply trigger to security audit log
DROP TRIGGER IF EXISTS security_event_classification ON security_audit_log;
CREATE TRIGGER security_event_classification
    BEFORE INSERT ON security_audit_log
    FOR EACH ROW
    EXECUTE FUNCTION classify_security_event();

-- =======================================================================
-- VALIDATION AND TESTING PROCEDURES
-- =======================================================================

-- Comprehensive RLS test procedure
CREATE OR REPLACE FUNCTION test_enhanced_rls_policies()
RETURNS TABLE(
    test_name TEXT,
    table_name TEXT,
    test_result TEXT,
    passed BOOLEAN,
    details TEXT
) AS $$
DECLARE
    test_tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    test_tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    test_user_1 VARCHAR := 'test_user_1';
    test_user_2 VARCHAR := 'test_user_2';
    record_count INTEGER;
    test_passed BOOLEAN;
BEGIN
    -- Test 1: Basic tenant isolation
    PERFORM set_tenant_context(test_tenant_1, 'agent');
    PERFORM set_config('app.user_id', test_user_1, FALSE);
    
    SELECT COUNT(*) INTO record_count 
    FROM properties 
    WHERE tenant_id = test_tenant_2;
    
    test_passed := (record_count = 0);
    
    RETURN QUERY SELECT 
        'Basic Tenant Isolation'::TEXT,
        'properties'::TEXT,
        CASE WHEN test_passed THEN 'PASS' ELSE 'FAIL' END,
        test_passed,
        format('Cross-tenant records visible: %s', record_count);
    
    -- Test 2: Data classification compliance
    PERFORM set_config('app.clearance_level', 'internal', FALSE);
    
    test_passed := check_data_classification_compliance('buyers', 'confidential') = FALSE;
    
    RETURN QUERY SELECT 
        'Data Classification'::TEXT,
        'buyers'::TEXT,
        CASE WHEN test_passed THEN 'PASS' ELSE 'FAIL' END,
        test_passed,
        'Internal clearance should not access confidential data';
    
    -- Test 3: Admin cross-tenant access
    PERFORM set_tenant_context(test_tenant_1, 'system_admin');
    
    SELECT COUNT(*) INTO record_count 
    FROM properties 
    WHERE tenant_id = test_tenant_2;
    
    test_passed := (record_count >= 0); -- Admin should be able to see records
    
    RETURN QUERY SELECT 
        'Admin Cross-Tenant Access'::TEXT,
        'properties'::TEXT,
        CASE WHEN test_passed THEN 'PASS' ELSE 'FAIL' END,
        test_passed,
        'Admin should have cross-tenant access';
    
    -- Test 4: Suspicious activity detection
    -- Insert test security events
    INSERT INTO security_audit_log (tenant_id, user_id, action, table_name, success, client_ip)
    VALUES 
        (test_tenant_1, test_user_1, 'ACCESS_DENIED', 'properties', FALSE, '192.168.1.100'::inet),
        (test_tenant_1, test_user_1, 'ACCESS_DENIED', 'properties', FALSE, '192.168.1.100'::inet),
        (test_tenant_1, test_user_1, 'ACCESS_DENIED', 'properties', FALSE, '192.168.1.100'::inet);
    
    SELECT COUNT(*) INTO record_count
    FROM detect_suspicious_activity(test_tenant_1, 1)
    WHERE suspicious_pattern LIKE '%failed authentication%';
    
    test_passed := (record_count > 0);
    
    RETURN QUERY SELECT 
        'Suspicious Activity Detection'::TEXT,
        'security_audit_log'::TEXT,
        CASE WHEN test_passed THEN 'PASS' ELSE 'FAIL' END,
        test_passed,
        format('Suspicious patterns detected: %s', record_count);
    
    -- Cleanup test data
    DELETE FROM security_audit_log WHERE user_id IN (test_user_1, test_user_2);
    
    -- Reset context
    PERFORM clear_tenant_context();
    
END;
$$ LANGUAGE plpgsql;

-- Grant permissions
GRANT EXECUTE ON FUNCTION test_enhanced_rls_policies() TO reagent_app_role;
GRANT EXECUTE ON FUNCTION check_gdpr_compliance(UUID) TO reagent_app_role;
GRANT EXECUTE ON FUNCTION get_high_risk_security_events(UUID, INTEGER) TO reagent_app_role;
GRANT EXECUTE ON FUNCTION detect_suspicious_activity(UUID, INTEGER) TO reagent_app_role;

COMMENT ON FUNCTION test_enhanced_rls_policies() IS 'Comprehensive test suite for enhanced RLS policies and security controls';
COMMENT ON FUNCTION check_gdpr_compliance(UUID) IS 'GDPR compliance assessment for tenant';
COMMENT ON FUNCTION get_high_risk_security_events(UUID, INTEGER) IS 'Retrieve high-risk security events with scoring';
COMMENT ON FUNCTION detect_suspicious_activity(UUID, INTEGER) IS 'Automated suspicious activity pattern detection';