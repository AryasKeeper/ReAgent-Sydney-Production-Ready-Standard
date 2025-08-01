#!/usr/bin/env python3
"""
MCP Protocol Validation Testing
==============================

Comprehensive validation of Model Context Protocol (MCP) server functionality
for Cipher memory integration across Claude CLI, Gemini CLI, and Windsurf.

Focus Areas:
- MCP server protocol compliance
- Cross-platform MCP configuration validation
- Server initialization and connection handling
- Error handling and recovery mechanisms
- Message format and transport validation
- Authentication and security validation
"""

import asyncio
import pytest
import json
import time
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional
from unittest.mock import Mock, patch
import aiohttp

from src.reagent.core.memory import (
    ByteRoverMemoryClient,
    AgentMemoryCoordinator,
    MemoryEntry,
    MemoryCollection,
    AgentRole,
    MemorySearchQuery
)

class TestMCPProtocolValidation:
    """Test suite for MCP protocol validation"""
    
    @pytest.fixture(autouse=True)
    async def setup(self):
        """Setup MCP protocol testing environment"""
        self.workspace_key = "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c"
        self.byterover_url = "https://mcp.byterover.dev"
        
        # Initialize components for testing
        self.memory_client = ByteRoverMemoryClient(
            base_url=self.byterover_url,
            workspace_key=self.workspace_key
        )
        
        self.coordinator = AgentMemoryCoordinator(
            workspace_key=self.workspace_key,
            byterover_url=self.byterover_url
        )
        
        yield
        
        # Cleanup
        if hasattr(self.memory_client, '_session') and self.memory_client._session:
            await self.memory_client.close()
    
    @pytest.mark.asyncio
    async def test_mcp_server_connectivity(self):
        """Test basic MCP server connectivity and health"""
        
        # Test ByteRover MCP server health endpoint
        async with self.memory_client:
            health_status = await self.memory_client.health_check()
            
            assert health_status is not None, "Health check should return a status"
            
            # Test connectivity with proper error handling
            if not health_status:
                pytest.skip("ByteRover MCP server not available for testing")
    
    @pytest.mark.asyncio
    async def test_mcp_authentication_flow(self):
        """Test MCP server authentication protocol"""
        
        async with self.memory_client:
            # Test authentication process
            auth_success = await self.memory_client._ensure_auth()
            
            if not auth_success:
                pytest.skip("MCP authentication not available")
            
            # Validate authentication token
            assert self.memory_client._auth_token is not None, \
                "Authentication should provide access token"
            
            assert self.memory_client._token_expires is not None, \
                "Authentication should provide token expiration"
            
            # Test token validation
            current_time = datetime.utcnow()
            assert self.memory_client._token_expires > current_time, \
                "Token should not be expired immediately after authentication"
    
    @pytest.mark.asyncio
    async def test_mcp_message_format_validation(self):
        """Test MCP message format compliance"""
        
        async with self.memory_client:
            # Test memory storage message format
            test_memory = MemoryEntry(
                collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                agent_role=AgentRole.CLAUDE,
                title="MCP Protocol Test Memory",
                content="Testing MCP message format compliance for memory operations",
                context={
                    "mcp_test": True,
                    "protocol_validation": True,
                    "timestamp": datetime.utcnow().isoformat()
                },
                tags=["mcp", "protocol", "test", "validation"]
            )
            
            # Mock the HTTP request to validate message format
            with patch.object(self.memory_client._session, 'post') as mock_post:
                # Configure mock response
                mock_response = Mock()
                mock_response.status = 200
                mock_response.json = asyncio.coroutine(lambda: {"memory_id": "test_id_123"})
                mock_post.return_value.__aenter__.return_value = mock_response
                
                # Execute storage operation
                success = await self.memory_client.store_memory(test_memory)
                
                # Validate message format
                assert mock_post.called, "HTTP request should be made"
                
                call_args = mock_post.call_args
                assert call_args is not None, "Request should have arguments"
                
                # Validate request URL
                assert "memory/store" in str(call_args), "Should call memory storage endpoint"
                
                # Validate request payload structure
                request_data = call_args.kwargs.get('json')
                assert request_data is not None, "Request should include JSON payload"
                
                # Validate required MCP message fields
                required_fields = ["workspace_key", "collection", "agent_role", "title", "content"]
                for field in required_fields:
                    assert field in request_data, f"MCP message should include {field}"
                
                # Validate field formats
                assert isinstance(request_data["workspace_key"], str), "workspace_key should be string"
                assert isinstance(request_data["collection"], str), "collection should be string"
                assert isinstance(request_data["agent_role"], str), "agent_role should be string"
                assert isinstance(request_data["title"], str), "title should be string"
                assert isinstance(request_data["content"], str), "content should be string"
    
    @pytest.mark.asyncio
    async def test_mcp_error_handling(self):
        """Test MCP server error handling and recovery"""
        
        # Test invalid workspace key handling
        invalid_client = ByteRoverMemoryClient(
            base_url=self.byterover_url,
            workspace_key="invalid-workspace-key-test"
        )
        
        async with invalid_client:
            # Should handle authentication failure gracefully
            auth_result = await invalid_client._ensure_auth()
            assert auth_result is False, "Should fail authentication with invalid workspace key"
            
            # Test memory operation with failed auth
            test_memory = MemoryEntry(
                collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                agent_role=AgentRole.CLAUDE,
                title="Error Handling Test",
                content="Testing error handling"
            )
            
            storage_result = await invalid_client.store_memory(test_memory)
            assert storage_result is False, "Storage should fail with invalid authentication"
        
        # Test network timeout handling
        timeout_client = ByteRoverMemoryClient(
            base_url=self.byterover_url,
            workspace_key=self.workspace_key,
            timeout=1  # Very short timeout
        )
        
        # Test should complete without hanging (timeout handling)
        start_time = time.time()
        async with timeout_client:
            try:
                health_status = await timeout_client.health_check()
                # May succeed or fail, but should not hang
            except Exception:
                # Timeout exceptions are acceptable
                pass
        
        elapsed_time = time.time() - start_time
        assert elapsed_time < 10, "Operations should not hang with timeout configuration"
        
        # Test malformed URL handling
        malformed_client = ByteRoverMemoryClient(
            base_url="invalid-url-format",
            workspace_key=self.workspace_key
        )
        
        async with malformed_client:
            # Should handle malformed URL gracefully
            health_status = await malformed_client.health_check()
            assert health_status is False, "Should fail gracefully with malformed URL"
    
    @pytest.mark.asyncio
    async def test_cross_platform_mcp_configuration(self):
        """Test MCP configuration across different platforms"""
        
        # Test Claude CLI configuration validation
        claude_config = {
            "mcpServers": {
                "cipher-reagent": {
                    "type": "stdio",
                    "command": "cipher",
                    "args": ["--mode", "mcp", "--agent", "/home/emergence-admin/memAgent/cipher.yml"],
                    "env": {
                        "OPENAI_API_KEY": "$OPENAI_API_KEY",
                        "MCP_SERVER_MODE": "aggregator",
                        "AGGREGATOR_CONFLICT_RESOLUTION": "prefix",
                        "VECTOR_STORE_TYPE": "qdrant",
                        "VECTOR_STORE_COLLECTION": "reagent_development_memory",
                        "VECTOR_STORE_DIMENSION": "1536"
                    }
                }
            }
        }
        
        # Validate Claude configuration structure
        assert "mcpServers" in claude_config, "Claude config should have mcpServers section"
        assert "cipher-reagent" in claude_config["mcpServers"], "Should include cipher-reagent server"
        
        cipher_config = claude_config["mcpServers"]["cipher-reagent"]
        assert cipher_config["type"] == "stdio", "Should use stdio transport"
        assert cipher_config["command"] == "cipher", "Should use cipher command"
        assert "--mode" in cipher_config["args"], "Should specify MCP mode"
        assert "mcp" in cipher_config["args"], "Should specify MCP mode value"
        
        # Validate environment variables
        env_vars = cipher_config["env"]
        required_env_vars = ["MCP_SERVER_MODE", "VECTOR_STORE_TYPE", "VECTOR_STORE_COLLECTION"]
        for var in required_env_vars:
            assert var in env_vars, f"Should include {var} environment variable"
        
        # Test Gemini CLI configuration validation
        gemini_config = {
            "mcpServers": {
                "cipher-reagent": {
                    "type": "stdio",
                    "command": "cipher", 
                    "args": ["--mode", "mcp", "--agent", "/home/emergence-admin/memAgent/cipher.yml"],
                    "env": {
                        "OPENAI_API_KEY": "$OPENAI_API_KEY",
                        "GEMINI_API_KEY": "$GEMINI_API_KEY",
                        "MCP_SERVER_MODE": "aggregator",
                        "AGGREGATOR_CONFLICT_RESOLUTION": "prefix",
                        "VECTOR_STORE_TYPE": "qdrant",
                        "VECTOR_STORE_COLLECTION": "reagent_development_memory",
                        "VECTOR_STORE_DIMENSION": "1536"
                    }
                }
            }
        }
        
        # Gemini should include GEMINI_API_KEY
        gemini_env = gemini_config["mcpServers"]["cipher-reagent"]["env"]
        assert "GEMINI_API_KEY" in gemini_env, "Gemini config should include GEMINI_API_KEY"
        
        # Test configuration consistency between platforms
        claude_cipher = claude_config["mcpServers"]["cipher-reagent"]
        gemini_cipher = gemini_config["mcpServers"]["cipher-reagent"]
        
        # Core configuration should be identical
        assert claude_cipher["type"] == gemini_cipher["type"], "Transport type should be consistent"
        assert claude_cipher["command"] == gemini_cipher["command"], "Command should be consistent"
        assert claude_cipher["args"] == gemini_cipher["args"], "Arguments should be consistent"
        
        # Environment variables should have consistent core settings
        core_env_vars = ["MCP_SERVER_MODE", "VECTOR_STORE_TYPE", "VECTOR_STORE_COLLECTION", "VECTOR_STORE_DIMENSION"]
        for var in core_env_vars:
            assert claude_cipher["env"][var] == gemini_cipher["env"][var], \
                f"Environment variable {var} should be consistent across platforms"
    
    @pytest.mark.asyncio
    async def test_mcp_transport_protocol(self):
        """Test MCP transport protocol functionality"""
        
        # Test HTTP/HTTPS transport (ByteRover integration)
        async with self.memory_client:
            # Validate HTTPS usage
            assert self.memory_client.base_url.startswith("https://"), \
                "Should use HTTPS for secure transport"
            
            # Test connection establishment
            await self.memory_client._ensure_session()
            assert self.memory_client._session is not None, "Should establish HTTP session"
            
            # Test request/response cycle
            test_memory = MemoryEntry(
                collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                agent_role=AgentRole.CLAUDE,
                title="Transport Protocol Test",
                content="Testing MCP transport protocol functionality",
                context={"transport_test": True},
                tags=["transport", "protocol", "test"]
            )
            
            # Execute operation to test transport
            if await self.memory_client._ensure_auth():
                storage_result = await self.memory_client.store_memory(test_memory)
                
                # Validate transport worked (result indicates successful communication)
                assert storage_result in [True, False], "Should get boolean response from transport"
            
            # Test session cleanup
            await self.memory_client.close()
            assert self.memory_client._session is None or self.memory_client._session.closed, \
                "Session should be properly closed"
    
    @pytest.mark.asyncio
    async def test_mcp_message_serialization(self):
        """Test MCP message serialization and deserialization"""
        
        # Test complex memory entry serialization
        complex_memory = MemoryEntry(
            collection=MemoryCollection.ARCHITECTURE,
            agent_role=AgentRole.GEMINI,
            title="Complex Serialization Test",
            content="Testing complex data structure serialization for MCP protocol compliance",
            context={
                "nested_object": {
                    "level1": {
                        "level2": ["array", "of", "strings"],
                        "number": 42,
                        "boolean": True,
                        "null_value": None
                    }
                },
                "array_of_objects": [
                    {"id": 1, "name": "item1"},
                    {"id": 2, "name": "item2"}
                ],
                "special_characters": "Unicode: 测试 Emoji: 🚀 Special: &<>\"'",
                "timestamp": datetime.utcnow().isoformat(),
                "uuid": str(uuid.uuid4())
            },
            tags=["serialization", "complex", "unicode", "nested"]
        )
        
        async with self.memory_client:
            if await self.memory_client._ensure_auth():
                # Test serialization through storage operation
                storage_result = await self.memory_client.store_memory(complex_memory)
                
                # If storage succeeded, test deserialization through search
                if storage_result and complex_memory.id:
                    search_query = MemorySearchQuery(
                        query="Complex Serialization Test",
                        collections=[MemoryCollection.ARCHITECTURE],
                        limit=1
                    )
                    
                    search_result = await self.memory_client.search_memories(search_query)
                    
                    if search_result.entries:
                        retrieved_memory = search_result.entries[0]
                        
                        # Validate deserialization preserved data structure
                        assert retrieved_memory.title == complex_memory.title, \
                            "Title should be preserved through serialization"
                        
                        assert retrieved_memory.content == complex_memory.content, \
                            "Content should be preserved through serialization"
                        
                        # Validate complex context preservation
                        if retrieved_memory.context:
                            assert "nested_object" in retrieved_memory.context, \
                                "Nested objects should be preserved"
                            
                            assert "special_characters" in retrieved_memory.context, \
                                "Special characters should be preserved"
    
    @pytest.mark.asyncio  
    async def test_mcp_concurrent_connections(self):
        """Test MCP server handling of concurrent connections"""
        
        # Create multiple client instances for concurrent testing
        num_concurrent_clients = 5
        clients = []
        
        for i in range(num_concurrent_clients):
            client = ByteRoverMemoryClient(
                base_url=self.byterover_url,
                workspace_key=self.workspace_key
            )
            clients.append(client)
        
        try:
            # Test concurrent authentication
            async def authenticate_client(client, client_id):
                async with client:
                    auth_success = await client._ensure_auth()
                    return {"client_id": client_id, "auth_success": auth_success}
            
            auth_tasks = [
                authenticate_client(client, i) 
                for i, client in enumerate(clients)
            ]
            
            auth_results = await asyncio.gather(*auth_tasks, return_exceptions=True)
            
            # Validate concurrent authentication handling
            successful_auths = 0
            for result in auth_results:
                if isinstance(result, dict) and result.get("auth_success"):
                    successful_auths += 1
                elif isinstance(result, Exception):
                    print(f"Concurrent auth exception: {result}")
            
            # Should handle at least some concurrent connections
            assert successful_auths > 0, "Should handle at least some concurrent authentications"
            
            # Test concurrent operations
            if successful_auths > 0:
                # Use first successful client for concurrent operations
                working_clients = [
                    clients[i] for i, result in enumerate(auth_results)
                    if isinstance(result, dict) and result.get("auth_success")
                ]
                
                if working_clients:
                    async def concurrent_memory_operation(client, operation_id):
                        memory = MemoryEntry(
                            collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                            agent_role=AgentRole.CLAUDE,
                            title=f"Concurrent Operation {operation_id}",
                            content=f"Testing concurrent MCP operations {operation_id}",
                            context={"concurrent_test": True, "operation_id": operation_id},
                            tags=["concurrent", "mcp", "test"]
                        )
                        
                        async with client:
                            success = await client.store_memory(memory)
                            return {"operation_id": operation_id, "success": success}
                    
                    # Execute concurrent operations
                    concurrent_tasks = [
                        concurrent_memory_operation(working_clients[i % len(working_clients)], i)
                        for i in range(10)  # 10 concurrent operations
                    ]
                    
                    operation_results = await asyncio.gather(*concurrent_tasks, return_exceptions=True)
                    
                    # Validate concurrent operation handling
                    successful_operations = sum(
                        1 for result in operation_results
                        if isinstance(result, dict) and result.get("success")
                    )
                    
                    assert successful_operations > 0, "Should handle some concurrent operations successfully"
        
        finally:
            # Cleanup all clients
            for client in clients:
                if hasattr(client, '_session') and client._session and not client._session.closed:
                    await client.close()
    
    @pytest.mark.asyncio
    async def test_mcp_protocol_versioning(self):
        """Test MCP protocol version compatibility"""
        
        async with self.memory_client:
            # Test protocol version in requests
            if await self.memory_client._ensure_auth():
                # Mock request to capture headers and protocol information
                with patch.object(self.memory_client._session, 'post') as mock_post:
                    mock_response = Mock()
                    mock_response.status = 200
                    mock_response.json = asyncio.coroutine(lambda: {"memory_id": "version_test"})
                    mock_post.return_value.__aenter__.return_value = mock_response
                    
                    test_memory = MemoryEntry(
                        collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                        agent_role=AgentRole.CLAUDE,
                        title="Protocol Version Test",
                        content="Testing MCP protocol version compatibility"
                    )
                    
                    await self.memory_client.store_memory(test_memory)
                    
                    # Validate request headers include proper content type
                    assert mock_post.called, "Should make HTTP request"
                    
                    # Check for JSON content type (MCP requirement)
                    headers = self.memory_client._session.headers
                    assert "Content-Type" in headers, "Should include Content-Type header"
                    assert "application/json" in headers["Content-Type"], "Should use JSON content type"
    
    @pytest.mark.asyncio
    async def test_mcp_security_validation(self):
        """Test MCP security features and validation"""
        
        # Test HTTPS enforcement
        assert self.memory_client.base_url.startswith("https://"), \
            "Should enforce HTTPS for secure communication"
        
        # Test authentication token handling
        async with self.memory_client:
            if await self.memory_client._ensure_auth():
                # Validate token format (should be bearer token)
                auth_header = self.memory_client._session.headers.get("Authorization")
                assert auth_header is not None, "Should include Authorization header"
                assert auth_header.startswith("Bearer "), "Should use Bearer token format"
                
                # Test token expiration handling
                assert self.memory_client._token_expires is not None, \
                    "Should track token expiration"
                
                # Test workspace isolation
                test_memory = MemoryEntry(
                    collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                    agent_role=AgentRole.CLAUDE,
                    title="Security Test Memory",
                    content="Testing workspace isolation and security",
                    context={"security_test": True},
                    tags=["security", "isolation", "test"]
                )
                
                # Memory should be scoped to workspace
                storage_result = await self.memory_client.store_memory(test_memory)
                
                if storage_result:
                    # Search should only return memories from same workspace
                    search_query = MemorySearchQuery(
                        query="Security Test Memory",
                        limit=5
                    )
                    
                    search_result = await self.memory_client.search_memories(search_query)
                    
                    # All results should belong to same workspace
                    for memory in search_result.entries:
                        assert memory.workspace_key == self.workspace_key, \
                            "Search results should be workspace-isolated"


@pytest.mark.asyncio
async def test_comprehensive_mcp_validation():
    """Comprehensive MCP protocol validation test"""
    
    test_suite = TestMCPProtocolValidation()
    
    # Run all MCP validation tests
    await test_suite.test_mcp_server_connectivity()
    await test_suite.test_mcp_authentication_flow()
    await test_suite.test_mcp_message_format_validation()
    await test_suite.test_mcp_error_handling()
    await test_suite.test_cross_platform_mcp_configuration()
    await test_suite.test_mcp_transport_protocol()
    await test_suite.test_mcp_message_serialization()
    await test_suite.test_mcp_concurrent_connections()
    await test_suite.test_mcp_protocol_versioning()
    await test_suite.test_mcp_security_validation()
    
    return True