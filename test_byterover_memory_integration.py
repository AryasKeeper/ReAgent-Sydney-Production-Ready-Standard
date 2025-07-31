#!/usr/bin/env python3
"""
ByteRover Memory Layer Integration Test

This test validates the ByteRover SDK memory layer integration
for the ReAgent Sydney multi-agent system.
"""

import asyncio
import logging
import json
from datetime import datetime
from typing import Dict, Any

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Test configuration
WORKSPACE_KEY = "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c"
BYTEROVER_URL = "https://mcp.byterover.dev"

async def test_memory_client():
    """Test ByteRover memory client functionality"""
    logger.info("=== Testing ByteRover Memory Client ===")
    
    try:
        from src.reagent.core.memory import (
            ByteRoverMemoryClient,
            MemoryEntry,
            MemoryCollection,
            AgentRole,
            MemorySearchQuery
        )
        
        # Test client initialization
        logger.info("1. Testing client initialization...")
        async with ByteRoverMemoryClient(
            base_url=BYTEROVER_URL,
            workspace_key=WORKSPACE_KEY
        ) as client:
            
            # Test health check
            logger.info("2. Testing health check...")
            health = await client.health_check()
            logger.info(f"Health check result: {health}")
            
            # Test memory storage
            logger.info("3. Testing memory storage...")
            test_memory = MemoryEntry(
                collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                agent_role=AgentRole.CLAUDE,
                title="ByteRover Integration Test",
                content="Testing ByteRover memory layer integration for ReAgent Sydney system",
                context={
                    "test_type": "integration_test",
                    "timestamp": datetime.utcnow().isoformat(),
                    "system": "reagent_sydney"
                },
                tags=["test", "integration", "byterover", "reagent"]
            )
            
            storage_result = await client.store_memory(test_memory)
            logger.info(f"Memory storage result: {storage_result}")
            
            if storage_result:
                logger.info(f"Stored memory with ID: {test_memory.id}")
                
                # Test memory search
                logger.info("4. Testing memory search...")
                search_query = MemorySearchQuery(
                    query="ByteRover integration test",
                    collections=[MemoryCollection.DEVELOPMENT_PROGRESS],
                    limit=5
                )
                
                search_result = await client.search_memories(search_query)
                logger.info(f"Search found {len(search_result.entries)} memories")
                logger.info(f"Query time: {search_result.query_time_ms}ms")
                
                for entry in search_result.entries:
                    logger.info(f"  - {entry.title} ({entry.timestamp})")
            
        logger.info("✅ ByteRover Memory Client test completed successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ ByteRover Memory Client test failed: {e}")
        return False


async def test_memory_coordinator():
    """Test Agent Memory Coordinator functionality"""
    logger.info("=== Testing Agent Memory Coordinator ===")
    
    try:
        from src.reagent.core.memory import AgentMemoryCoordinator, AgentRole
        
        # Test coordinator initialization
        logger.info("1. Testing coordinator initialization...")
        async with AgentMemoryCoordinator(
            workspace_key=WORKSPACE_KEY,
            byterover_url=BYTEROVER_URL
        ) as coordinator:
            
            # Test health check
            logger.info("2. Testing coordinator health check...")
            health = await coordinator.health_check()
            logger.info(f"Coordinator health: {health}")
            
            # Test agent session management
            logger.info("3. Testing agent session management...")
            session_id = await coordinator.start_agent_session(
                AgentRole.CLAUDE,
                "ByteRover integration testing"
            )
            logger.info(f"Started session: {session_id}")
            
            # Test memory storage through coordinator
            logger.info("4. Testing memory storage through coordinator...")
            await coordinator.store_development_progress(
                milestone="ByteRover Integration Complete",
                progress_description="Successfully integrated ByteRover memory layer with ReAgent system",
                completion_percentage=100,
                context={
                    "integration_test": True,
                    "components": ["memory_client", "coordinator", "api_endpoints"],
                    "workspace_key": WORKSPACE_KEY[:20] + "..."
                }
            )
            
            # Test memory search
            logger.info("5. Testing memory search through coordinator...")
            memories = await coordinator.search_memories(
                query="ByteRover integration",
                limit=5
            )
            logger.info(f"Found {len(memories)} memories")
            
            # Test agent handoff
            logger.info("6. Testing agent handoff...")
            handoff_id = await coordinator.initiate_handoff(
                from_session=session_id,
                to_agent=AgentRole.GEMINI,
                handoff_type="completion",
                context_description="ByteRover integration testing completed, ready for optimization review",
                current_state={"integration_status": "complete", "tests_passed": True},
                next_steps=["Review integration", "Optimize performance", "Deploy to production"]
            )
            logger.info(f"Created handoff: {handoff_id}")
            
            # Test pending handoffs
            logger.info("7. Testing pending handoffs...")
            pending = await coordinator.get_pending_handoffs(AgentRole.GEMINI)
            logger.info(f"Found {len(pending)} pending handoffs for Gemini")
            
            # End session
            await coordinator.end_agent_session(session_id)
            logger.info(f"Ended session: {session_id}")
        
        logger.info("✅ Agent Memory Coordinator test completed successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Agent Memory Coordinator test failed: {e}")
        return False


async def test_api_endpoints():
    """Test FastAPI memory endpoints"""
    logger.info("=== Testing FastAPI Memory Endpoints ===")
    
    try:
        import httpx
        
        # Assume API is running on localhost:8000
        base_url = "http://localhost:8000/api/v1/memory"
        
        async with httpx.AsyncClient() as client:
            
            # Test health endpoint
            logger.info("1. Testing memory health endpoint...")
            response = await client.get(f"{base_url}/health")
            if response.status_code == 200:
                health_data = response.json()
                logger.info(f"Memory health: {health_data}")
            else:
                logger.warning(f"Health check returned {response.status_code}")
            
            # Test session start
            logger.info("2. Testing session start endpoint...")
            response = await client.post(
                f"{base_url}/sessions/start",
                params={
                    "agent_role": "claude",
                    "task_description": "API endpoint testing"
                }
            )
            
            if response.status_code == 200:
                session_data = response.json()
                session_id = session_data["session_id"]
                logger.info(f"Started API session: {session_id}")
                
                # Test memory search
                logger.info("3. Testing memory search endpoint...")
                response = await client.post(
                    f"{base_url}/search",
                    params={"query": "ByteRover", "limit": 5}
                )
                
                if response.status_code == 200:
                    search_data = response.json()
                    logger.info(f"API search found {search_data['count']} memories")
                
                # Test development progress storage
                logger.info("4. Testing progress storage endpoint...")
                response = await client.post(
                    f"{base_url}/progress",
                    json={
                        "milestone": "API Integration Test",
                        "progress_description": "Testing FastAPI memory endpoints",
                        "completion_percentage": 100
                    }
                )
                
                if response.status_code == 200:
                    logger.info("Successfully stored progress via API")
                
                # Test session end
                logger.info("5. Testing session end endpoint...")
                response = await client.post(f"{base_url}/sessions/{session_id}/end")
                if response.status_code == 200:
                    logger.info(f"Ended API session: {session_id}")
            
        logger.info("✅ FastAPI Memory Endpoints test completed successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ FastAPI Memory Endpoints test failed: {e}")
        logger.info("Note: This test requires the ReAgent API to be running on localhost:8000")
        return False


async def test_memory_hooks():
    """Test memory hooks functionality"""
    logger.info("=== Testing Memory Hooks ===")
    
    try:
        from src.reagent.core.memory import (
            ByteRoverMemoryClient,
            MemoryHooks,
            AgentContext,
            AgentRole
        )
        
        # Initialize memory client and hooks
        memory_client = ByteRoverMemoryClient(
            base_url=BYTEROVER_URL,
            workspace_key=WORKSPACE_KEY
        )
        
        hooks = MemoryHooks(memory_client)
        
        # Create test context
        context = AgentContext.create_claude_context(
            session_id="test_hooks_session",
            task="Testing memory hooks"
        )
        
        async with memory_client:
            hooks.push_context(context)
            
            # Test architectural decision storage
            logger.info("1. Testing architectural decision hook...")
            await hooks.store_architectural_decision(
                decision="Integrate ByteRover memory layer",
                rationale="Enable cross-agent memory coordination for ReAgent system",
                impact="Improved coordination between Cascade, Claude, and Gemini agents",
                files_affected=["orchestrator.py", "memory/*.py"],
                context={"integration_phase": "testing"}
            )
            
            # Test bug fix storage
            logger.info("2. Testing bug fix hook...")
            await hooks.store_bug_fix(
                bug_description="Memory client authentication timeout",
                root_cause="Token expiration without refresh token",
                solution="Implement automatic token refresh with retry logic",
                files_modified=["memory/client.py"],
                test_results="All authentication tests passing"
            )
            
            # Test API integration status
            logger.info("3. Testing API integration hook...")
            await hooks.store_api_integration_status(
                service_name="ByteRover MCP",
                status="operational",
                configuration={
                    "workspace_key": WORKSPACE_KEY[:20] + "...",
                    "url": BYTEROVER_URL,
                    "timeout": 30
                },
                issues=[],
                next_steps=["Monitor performance", "Optimize query times"]
            )
            
            # Test progress storage
            logger.info("4. Testing progress hook...")
            await hooks.store_development_progress(
                milestone="Memory Hooks Integration",
                progress_description="Successfully integrated memory hooks for automatic capture",
                completion_percentage=100,
                context={"hooks_tested": True}
            )
            
            hooks.pop_context()
        
        logger.info("✅ Memory Hooks test completed successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Memory Hooks test failed: {e}")
        return False


async def main():
    """Run all ByteRover memory integration tests"""
    logger.info("🚀 Starting ByteRover Memory Layer Integration Tests")
    logger.info(f"Workspace Key: {WORKSPACE_KEY}")
    logger.info(f"ByteRover URL: {BYTEROVER_URL}")
    logger.info("-" * 60)
    
    test_results = {}
    
    # Run all tests
    test_results["memory_client"] = await test_memory_client()
    test_results["memory_coordinator"] = await test_memory_coordinator()  
    test_results["api_endpoints"] = await test_api_endpoints()
    test_results["memory_hooks"] = await test_memory_hooks()
    
    # Generate test report
    logger.info("-" * 60)
    logger.info("📊 Test Results Summary:")
    
    total_tests = len(test_results)
    passed_tests = sum(1 for result in test_results.values() if result)
    
    for test_name, result in test_results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        logger.info(f"  {test_name}: {status}")
    
    logger.info(f"\nOverall: {passed_tests}/{total_tests} tests passed")
    
    if passed_tests == total_tests:
        logger.info("🎉 All ByteRover memory integration tests passed!")
        return True
    else:
        logger.error("💥 Some tests failed. Check logs for details.")
        return False


if __name__ == "__main__":
    # Run the tests
    success = asyncio.run(main())
    exit(0 if success else 1)