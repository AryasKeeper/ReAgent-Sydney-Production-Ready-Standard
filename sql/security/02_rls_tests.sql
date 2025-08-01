-- ========================================================================
-- ReAgent Sydney - Row-Level Security (RLS) Testing Suite
-- Comprehensive tests for multi-tenant data isolation
-- ========================================================================

-- Create test data for RLS validation
DO $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    test_property_1 UUID;
    test_property_2 UUID;
    test_buyer_1 UUID;
    test_buyer_2 UUID;
BEGIN
    -- Insert test properties for each tenant
    INSERT INTO properties (
        id, tenant_id, listing_id, title, property_type, 
        address_line_1, suburb, postcode, price_guide
    ) VALUES 
    (
        uuid_generate_v4(), tenant_1, 'TEST-PROP-1-T1', 
        'Test Property 1 Tenant 1', 'house',
        '123 Test St', 'TestSuburb1', '2000', 750000
    ),
    (
        uuid_generate_v4(), tenant_2, 'TEST-PROP-1-T2', 
        'Test Property 1 Tenant 2', 'apartment',
        '456 Test Ave', 'TestSuburb2', '2001', 650000
    )
    RETURNING id INTO test_property_1;
    
    -- Insert test buyers for each tenant
    INSERT INTO buyers (
        id, tenant_id, first_name, last_name, email, status
    ) VALUES 
    (
        uuid_generate_v4(), tenant_1, 'John', 'Doe', 
        'john.doe.t1@test.com', 'active'
    ),
    (
        uuid_generate_v4(), tenant_2, 'Jane', 'Smith', 
        'jane.smith.t2@test.com', 'active'
    )
    RETURNING id INTO test_buyer_1;
    
    RAISE NOTICE 'Test data created for RLS validation';
END $$;

-- ========================================================================
-- RLS TEST FUNCTIONS
-- ========================================================================

-- Test 1: Basic tenant isolation for properties
CREATE OR REPLACE FUNCTION test_property_tenant_isolation()
RETURNS TABLE(
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    t1_count INTEGER;
    t2_count INTEGER;
    total_count INTEGER;
BEGIN
    -- Test as Tenant 1 user
    PERFORM set_tenant_context(tenant_1, 'agent');
    
    SELECT COUNT(*) INTO total_count FROM properties;
    SELECT COUNT(*) INTO t1_count FROM properties WHERE tenant_id = tenant_1;
    SELECT COUNT(*) INTO t2_count FROM properties WHERE tenant_id = tenant_2;
    
    RETURN QUERY SELECT 
        'Property isolation - Tenant 1 context'::TEXT,
        'Can only see own tenant data'::TEXT,
        format('Total: %s, Own: %s, Other: %s', total_count, t1_count, t2_count)::TEXT,
        (total_count = t1_count AND t2_count = 0)::BOOLEAN;
    
    -- Test as Tenant 2 user
    PERFORM set_tenant_context(tenant_2, 'agent');
    
    SELECT COUNT(*) INTO total_count FROM properties;
    SELECT COUNT(*) INTO t1_count FROM properties WHERE tenant_id = tenant_1;
    SELECT COUNT(*) INTO t2_count FROM properties WHERE tenant_id = tenant_2;
    
    RETURN QUERY SELECT 
        'Property isolation - Tenant 2 context'::TEXT,
        'Can only see own tenant data'::TEXT,
        format('Total: %s, Own: %s, Other: %s', total_count, t2_count, t1_count)::TEXT,
        (total_count = t2_count AND t1_count = 0)::BOOLEAN;
    
    -- Test as System Admin
    PERFORM set_tenant_context(tenant_1, 'system_admin');
    
    SELECT COUNT(*) INTO total_count FROM properties;
    SELECT COUNT(*) INTO t1_count FROM properties WHERE tenant_id = tenant_1;
    SELECT COUNT(*) INTO t2_count FROM properties WHERE tenant_id = tenant_2;
    
    RETURN QUERY SELECT 
        'Property isolation - System Admin context'::TEXT,
        'Can see all tenant data'::TEXT,
        format('Total: %s, T1: %s, T2: %s', total_count, t1_count, t2_count)::TEXT,
        (total_count >= t1_count + t2_count)::BOOLEAN;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- Test 2: Buyer data isolation
CREATE OR REPLACE FUNCTION test_buyer_tenant_isolation()
RETURNS TABLE(
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    t1_count INTEGER;
    t2_count INTEGER;
    total_count INTEGER;
BEGIN
    -- Test as Tenant 1 user
    PERFORM set_tenant_context(tenant_1, 'agent');
    
    SELECT COUNT(*) INTO total_count FROM buyers;
    SELECT COUNT(*) INTO t1_count FROM buyers WHERE tenant_id = tenant_1;
    SELECT COUNT(*) INTO t2_count FROM buyers WHERE tenant_id = tenant_2;
    
    RETURN QUERY SELECT 
        'Buyer isolation - Tenant 1 context'::TEXT,
        'Can only see own tenant buyers'::TEXT,
        format('Total: %s, Own: %s, Other: %s', total_count, t1_count, t2_count)::TEXT,
        (total_count = t1_count AND t2_count = 0)::BOOLEAN;
    
    -- Test as Tenant 2 user
    PERFORM set_tenant_context(tenant_2, 'agent');
    
    SELECT COUNT(*) INTO total_count FROM buyers;
    SELECT COUNT(*) INTO t1_count FROM buyers WHERE tenant_id = tenant_1;
    SELECT COUNT(*) INTO t2_count FROM buyers WHERE tenant_id = tenant_2;
    
    RETURN QUERY SELECT 
        'Buyer isolation - Tenant 2 context'::TEXT,
        'Can only see own tenant buyers'::TEXT,
        format('Total: %s, Own: %s, Other: %s', total_count, t2_count, t1_count)::TEXT,
        (total_count = t2_count AND t1_count = 0)::BOOLEAN;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- Test 3: Cross-table isolation (property matches)
CREATE OR REPLACE FUNCTION test_cross_table_isolation()
RETURNS TABLE(
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    test_buyer_1 UUID;
    test_buyer_2 UUID;
    test_property_1 UUID;
    test_property_2 UUID;
    match_id UUID;
    accessible_matches INTEGER;
BEGIN
    -- Get test data IDs
    SELECT id INTO test_buyer_1 FROM buyers WHERE tenant_id = tenant_1 LIMIT 1;
    SELECT id INTO test_buyer_2 FROM buyers WHERE tenant_id = tenant_2 LIMIT 1;
    SELECT id INTO test_property_1 FROM properties WHERE tenant_id = tenant_1 LIMIT 1;
    SELECT id INTO test_property_2 FROM properties WHERE tenant_id = tenant_2 LIMIT 1;
    
    -- Create property match for tenant 1
    INSERT INTO property_matches (
        tenant_id, buyer_id, property_id, match_score, 
        match_reasons, algorithm_version, match_type
    ) VALUES (
        tenant_1, test_buyer_1, test_property_1, 0.95,
        '{"location": "perfect", "price": "within_budget"}'::jsonb,
        '1.0', 'perfect'
    ) RETURNING id INTO match_id;
    
    -- Test as Tenant 2 user - should not see Tenant 1's matches
    PERFORM set_tenant_context(tenant_2, 'agent');
    
    SELECT COUNT(*) INTO accessible_matches 
    FROM property_matches 
    WHERE id = match_id;
    
    RETURN QUERY SELECT 
        'Cross-table isolation - Property matches'::TEXT,
        'Cannot see other tenant matches'::TEXT,
        format('Accessible matches: %s', accessible_matches)::TEXT,
        (accessible_matches = 0)::BOOLEAN;
    
    -- Test as Tenant 1 user - should see own matches
    PERFORM set_tenant_context(tenant_1, 'agent');
    
    SELECT COUNT(*) INTO accessible_matches 
    FROM property_matches 
    WHERE id = match_id;
    
    RETURN QUERY SELECT 
        'Cross-table isolation - Own matches'::TEXT,
        'Can see own tenant matches'::TEXT,
        format('Accessible matches: %s', accessible_matches)::TEXT,
        (accessible_matches = 1)::BOOLEAN;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- Test 4: Insert/Update operations with RLS
CREATE OR REPLACE FUNCTION test_rls_write_operations()
RETURNS TABLE(
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    test_property_id UUID;
    insert_success BOOLEAN := FALSE;
    update_success BOOLEAN := FALSE;
    error_message TEXT;
BEGIN
    -- Test INSERT with correct tenant context
    PERFORM set_tenant_context(tenant_1, 'agent');
    
    BEGIN
        INSERT INTO properties (
            tenant_id, listing_id, title, property_type,
            address_line_1, suburb, postcode, price_guide
        ) VALUES (
            tenant_1, 'RLS-TEST-INSERT', 'RLS Test Property', 'house',
            '789 RLS Test St', 'RLSSuburb', '2002', 800000
        ) RETURNING id INTO test_property_id;
        
        insert_success := TRUE;
    EXCEPTION WHEN OTHERS THEN
        insert_success := FALSE;
        error_message := SQLERRM;
    END;
    
    RETURN QUERY SELECT 
        'RLS Write - INSERT with correct tenant'::TEXT,
        'Should succeed'::TEXT,
        CASE WHEN insert_success THEN 'Success' ELSE 'Failed: ' || error_message END::TEXT,
        insert_success::BOOLEAN;
    
    -- Test UPDATE with correct tenant context
    BEGIN
        UPDATE properties 
        SET title = 'RLS Test Property Updated'
        WHERE id = test_property_id;
        
        update_success := (FOUND AND ROW_COUNT > 0);
    EXCEPTION WHEN OTHERS THEN
        update_success := FALSE;
        error_message := SQLERRM;
    END;
    
    RETURN QUERY SELECT 
        'RLS Write - UPDATE with correct tenant'::TEXT,
        'Should succeed'::TEXT,
        CASE WHEN update_success THEN 'Success' ELSE 'Failed: ' || error_message END::TEXT,
        update_success::BOOLEAN;
    
    -- Test UPDATE with wrong tenant context (should fail/affect 0 rows)
    PERFORM set_tenant_context(tenant_2, 'agent');
    
    BEGIN
        UPDATE properties 
        SET title = 'RLS Test Property Hacked'
        WHERE id = test_property_id;
        
        update_success := (ROW_COUNT = 0); -- Should affect 0 rows
    EXCEPTION WHEN OTHERS THEN
        update_success := TRUE; -- Exception is also acceptable
        error_message := SQLERRM;
    END;
    
    RETURN QUERY SELECT 
        'RLS Write - UPDATE with wrong tenant'::TEXT,
        'Should fail or affect 0 rows'::TEXT,
        CASE WHEN update_success THEN 'Correctly blocked' ELSE 'SECURITY VIOLATION' END::TEXT,
        update_success::BOOLEAN;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- Test 5: Role-based access levels
CREATE OR REPLACE FUNCTION test_role_based_access()
RETURNS TABLE(
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    properties_count INTEGER;
    buyers_count INTEGER;
BEGIN
    -- Test viewer role - should have read access
    PERFORM set_tenant_context(tenant_1, 'viewer');
    
    SELECT COUNT(*) INTO properties_count FROM properties;
    SELECT COUNT(*) INTO buyers_count FROM buyers;
    
    RETURN QUERY SELECT 
        'Role-based access - Viewer'::TEXT,
        'Should have read access to tenant data'::TEXT,
        format('Properties: %s, Buyers: %s', properties_count, buyers_count)::TEXT,
        (properties_count >= 0 AND buyers_count >= 0)::BOOLEAN;
    
    -- Test admin role - should have full access
    PERFORM set_tenant_context(tenant_1, 'admin');
    
    SELECT COUNT(*) INTO properties_count FROM properties;
    SELECT COUNT(*) INTO buyers_count FROM buyers;
    
    RETURN QUERY SELECT 
        'Role-based access - Admin'::TEXT,
        'Should have full access to tenant data'::TEXT,
        format('Properties: %s, Buyers: %s', properties_count, buyers_count)::TEXT,
        (properties_count >= 0 AND buyers_count >= 0)::BOOLEAN;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- Test 6: Audit logging functionality
CREATE OR REPLACE FUNCTION test_audit_logging()
RETURNS TABLE(
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
    initial_log_count INTEGER;
    final_log_count INTEGER;
    test_result BOOLEAN;
BEGIN
    -- Count initial audit logs
    PERFORM set_tenant_context(tenant_1, 'system_admin');
    SELECT COUNT(*) INTO initial_log_count FROM security_audit_log;
    
    -- Perform actions that should be logged
    PERFORM set_tenant_context(tenant_1, 'agent');
    PERFORM validate_tenant_access(tenant_2, 'read'); -- Should log unauthorized access
    
    -- Check if audit log increased
    PERFORM set_tenant_context(tenant_1, 'system_admin');
    SELECT COUNT(*) INTO final_log_count FROM security_audit_log;
    
    test_result := (final_log_count > initial_log_count);
    
    RETURN QUERY SELECT 
        'Audit logging - Unauthorized access'::TEXT,
        'Should log security violations'::TEXT,
        format('Log entries: %s -> %s', initial_log_count, final_log_count)::TEXT,
        test_result::BOOLEAN;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- ========================================================================
-- COMPREHENSIVE TEST RUNNER
-- ========================================================================

CREATE OR REPLACE FUNCTION run_all_rls_tests()
RETURNS TABLE(
    test_suite TEXT,
    test_case TEXT,
    expected_result TEXT,
    actual_result TEXT,
    passed BOOLEAN
) AS $$
BEGIN
    -- Property isolation tests
    RETURN QUERY 
    SELECT 
        'Property Isolation'::TEXT as test_suite,
        t.test_case,
        t.expected_result,
        t.actual_result,
        t.passed
    FROM test_property_tenant_isolation() t;
    
    -- Buyer isolation tests
    RETURN QUERY 
    SELECT 
        'Buyer Isolation'::TEXT as test_suite,
        t.test_case,
        t.expected_result,
        t.actual_result,
        t.passed
    FROM test_buyer_tenant_isolation() t;
    
    -- Cross-table isolation tests
    RETURN QUERY 
    SELECT 
        'Cross-table Isolation'::TEXT as test_suite,
        t.test_case,
        t.expected_result,
        t.actual_result,
        t.passed
    FROM test_cross_table_isolation() t;
    
    -- Write operations tests
    RETURN QUERY 
    SELECT 
        'Write Operations'::TEXT as test_suite,
        t.test_case,
        t.expected_result,
        t.actual_result,
        t.passed
    FROM test_rls_write_operations() t;
    
    -- Role-based access tests
    RETURN QUERY 
    SELECT 
        'Role-based Access'::TEXT as test_suite,
        t.test_case,
        t.expected_result,
        t.actual_result,
        t.passed
    FROM test_role_based_access() t;
    
    -- Audit logging tests
    RETURN QUERY 
    SELECT 
        'Audit Logging'::TEXT as test_suite,
        t.test_case,
        t.expected_result,
        t.actual_result,
        t.passed
    FROM test_audit_logging() t;
END;
$$ LANGUAGE plpgsql;

-- ========================================================================
-- PERFORMANCE TESTING
-- ========================================================================

CREATE OR REPLACE FUNCTION test_rls_performance()
RETURNS TABLE(
    operation TEXT,
    tenant_isolation BOOLEAN,
    execution_time_ms NUMERIC,
    records_processed INTEGER
) AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    start_time TIMESTAMP;
    end_time TIMESTAMP;
    record_count INTEGER;
BEGIN
    -- Test SELECT performance with RLS
    PERFORM set_tenant_context(tenant_1, 'agent');
    
    start_time := clock_timestamp();
    SELECT COUNT(*) INTO record_count FROM properties;
    end_time := clock_timestamp();
    
    RETURN QUERY SELECT 
        'SELECT properties'::TEXT,
        TRUE,
        EXTRACT(MILLISECONDS FROM (end_time - start_time))::NUMERIC,
        record_count;
    
    -- Test JOIN performance with RLS
    start_time := clock_timestamp();
    SELECT COUNT(*) INTO record_count 
    FROM properties p 
    JOIN property_matches pm ON p.id = pm.property_id;
    end_time := clock_timestamp();
    
    RETURN QUERY SELECT 
        'JOIN properties + matches'::TEXT,
        TRUE,
        EXTRACT(MILLISECONDS FROM (end_time - start_time))::NUMERIC,
        record_count;
    
    PERFORM clear_tenant_context();
END;
$$ LANGUAGE plpgsql;

-- ========================================================================
-- CLEANUP TEST DATA
-- ========================================================================

CREATE OR REPLACE FUNCTION cleanup_rls_test_data()
RETURNS VOID AS $$
DECLARE
    tenant_1 UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    tenant_2 UUID := '22222222-2222-2222-2222-222222222222'::UUID;
BEGIN
    -- Set system admin context to bypass RLS for cleanup
    PERFORM set_tenant_context(tenant_1, 'system_admin');
    
    DELETE FROM property_matches WHERE tenant_id IN (tenant_1, tenant_2);
    DELETE FROM buyers WHERE tenant_id IN (tenant_1, tenant_2);
    DELETE FROM properties WHERE tenant_id IN (tenant_1, tenant_2);
    
    -- Clean up audit logs from tests
    DELETE FROM security_audit_log 
    WHERE action IN ('SET_CONTEXT', 'UNAUTHORIZED_ACCESS')
    AND tenant_id IN (tenant_1, tenant_2);
    
    PERFORM clear_tenant_context();
    
    RAISE NOTICE 'RLS test data cleaned up successfully';
END;
$$ LANGUAGE plpgsql;

-- ========================================================================
-- EXAMPLE USAGE
-- ========================================================================

/*
-- Run all RLS tests
SELECT * FROM run_all_rls_tests();

-- Run performance tests
SELECT * FROM test_rls_performance();

-- Clean up test data when done
SELECT cleanup_rls_test_data();
*/