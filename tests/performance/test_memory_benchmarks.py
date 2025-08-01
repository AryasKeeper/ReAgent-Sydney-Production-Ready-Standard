#!/usr/bin/env python3
"""
Memory System Performance Benchmarks
===================================

Comprehensive performance testing for Cipher memory integration
focusing on throughput, latency, scalability, and resource utilization.

Benchmark Categories:
- Storage operation performance
- Search query performance  
- Concurrent operation handling
- Memory system scalability
- Resource utilization monitoring
- Cross-agent coordination performance
"""

import asyncio
import pytest
import time
import statistics
import psutil
import resource
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Any, Tuple
import uuid

from src.reagent.core.memory import (
    AgentMemoryCoordinator,
    AgentRole,
    MemoryCollection,
    MemoryEntry,
    MemorySearchQuery
)

class MemoryPerformanceBenchmark:
    """Performance benchmark suite for memory system"""
    
    def __init__(self):
        self.coordinator: AgentMemoryCoordinator = None
        self.benchmark_results: Dict[str, Any] = {}
        self.resource_monitor = ResourceMonitor()
        
    @pytest.fixture(autouse=True)
    async def setup(self):
        """Setup benchmark environment"""
        self.coordinator = AgentMemoryCoordinator(
            workspace_key="pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
            byterover_url="https://mcp.byterover.dev"
        )
        await self.coordinator.__aenter__()
        
        # Start resource monitoring
        self.resource_monitor.start_monitoring()
        
        yield
        
        # Stop monitoring and cleanup
        self.resource_monitor.stop_monitoring()
        await self.coordinator.__aexit__(None, None, None)
    
    @pytest.mark.asyncio
    async def test_memory_storage_performance(self):
        """Benchmark memory storage operations"""
        
        session_id = await self.coordinator.start_agent_session(
            AgentRole.CLAUDE, "Storage performance benchmarking"
        )
        
        # Test different memory sizes and complexities
        test_scenarios = [
            {
                "name": "small_simple",
                "count": 100,
                "content_size": "small",
                "complexity": "simple"
            },
            {
                "name": "medium_complex", 
                "count": 50,
                "content_size": "medium",
                "complexity": "complex"
            },
            {
                "name": "large_detailed",
                "count": 20,
                "content_size": "large", 
                "complexity": "detailed"
            }
        ]
        
        storage_benchmarks = []
        
        for scenario in test_scenarios:
            print(f"Running storage benchmark: {scenario['name']}")
            
            # Generate test memories for scenario
            test_memories = self._generate_test_memories(scenario)
            
            # Measure storage performance
            start_time = time.time()
            start_resources = self.resource_monitor.get_current_usage()
            
            storage_durations = []
            successful_stores = 0
            
            for memory in test_memories:
                op_start = time.time()
                success = await self.coordinator.memory_client.store_memory(memory)
                op_duration = (time.time() - op_start) * 1000
                
                storage_durations.append(op_duration)
                if success:
                    successful_stores += 1
            
            total_time = (time.time() - start_time) * 1000
            end_resources = self.resource_monitor.get_current_usage()
            
            # Calculate metrics
            benchmark_result = {
                "scenario": scenario["name"],
                "total_operations": len(test_memories),
                "successful_operations": successful_stores,
                "success_rate": successful_stores / len(test_memories),
                "total_time_ms": total_time,
                "avg_operation_time_ms": statistics.mean(storage_durations),
                "median_operation_time_ms": statistics.median(storage_durations),
                "min_operation_time_ms": min(storage_durations),
                "max_operation_time_ms": max(storage_durations),
                "std_deviation_ms": statistics.stdev(storage_durations) if len(storage_durations) > 1 else 0,
                "throughput_ops_per_sec": successful_stores / (total_time / 1000),
                "resource_usage": {
                    "memory_delta_mb": end_resources["memory_mb"] - start_resources["memory_mb"],
                    "cpu_avg_percent": (start_resources["cpu_percent"] + end_resources["cpu_percent"]) / 2
                }
            }
            
            storage_benchmarks.append(benchmark_result)
            
            # Performance assertions
            assert benchmark_result["success_rate"] > 0.95, \
                f"Storage success rate {benchmark_result['success_rate']:.3f} should be > 0.95"
            
            assert benchmark_result["avg_operation_time_ms"] < 1000, \
                f"Average storage time {benchmark_result['avg_operation_time_ms']:.2f}ms should be < 1000ms"
        
        await self.coordinator.end_agent_session(session_id)
        self.benchmark_results["storage_performance"] = storage_benchmarks
    
    @pytest.mark.asyncio
    async def test_search_query_performance(self):
        """Benchmark search query operations"""
        
        session_id = await self.coordinator.start_agent_session(
            AgentRole.CLAUDE, "Search performance benchmarking"
        )
        
        # Pre-populate with test data
        await self._populate_search_test_data()
        
        # Define search query test scenarios
        query_scenarios = [
            {
                "name": "simple_keyword",
                "queries": ["database", "performance", "api", "bug", "architecture"],
                "limit": 10
            },
            {
                "name": "natural_language",
                "queries": [
                    "how did we fix the performance issue",
                    "what database optimizations were implemented",
                    "show me recent API integration work",
                    "architectural decisions about microservices"
                ],
                "limit": 10
            },
            {
                "name": "complex_semantic",
                "queries": [
                    "performance optimization techniques for database queries with indexing strategies",
                    "multi-agent coordination protocols for handoff management and context preservation",
                    "API integration challenges and solutions for external service connectivity"
                ],
                "limit": 15
            },
            {
                "name": "collection_filtered",
                "queries": ["optimization", "integration", "coordination"],
                "collections": [MemoryCollection.ARCHITECTURE, MemoryCollection.API_INTEGRATION],
                "limit": 10
            }
        ]
        
        search_benchmarks = []
        
        for scenario in query_scenarios:
            print(f"Running search benchmark: {scenario['name']}")
            
            query_durations = []
            result_counts = []
            successful_queries = 0
            
            start_time = time.time()
            start_resources = self.resource_monitor.get_current_usage()
            
            for query in scenario["queries"]:
                # Execute search query
                query_start = time.time()
                
                try:
                    if "collections" in scenario:
                        memories = await self.coordinator.search_memories(
                            query=query,
                            collections=scenario["collections"],
                            limit=scenario["limit"]
                        )
                    else:
                        memories = await self.coordinator.search_memories(
                            query=query,
                            limit=scenario["limit"]
                        )
                    
                    query_duration = (time.time() - query_start) * 1000
                    query_durations.append(query_duration)
                    result_counts.append(len(memories))
                    successful_queries += 1
                    
                except Exception as e:
                    print(f"Query failed: {query} - {e}")
                    query_durations.append(5000)  # Penalty time for failed queries
            
            total_time = (time.time() - start_time) * 1000
            end_resources = self.resource_monitor.get_current_usage()
            
            # Calculate metrics
            benchmark_result = {
                "scenario": scenario["name"],
                "total_queries": len(scenario["queries"]),
                "successful_queries": successful_queries,
                "success_rate": successful_queries / len(scenario["queries"]),
                "total_time_ms": total_time,
                "avg_query_time_ms": statistics.mean(query_durations),
                "median_query_time_ms": statistics.median(query_durations),
                "min_query_time_ms": min(query_durations),
                "max_query_time_ms": max(query_durations),
                "std_deviation_ms": statistics.stdev(query_durations) if len(query_durations) > 1 else 0,
                "avg_results_per_query": statistics.mean(result_counts) if result_counts else 0,
                "throughput_queries_per_sec": successful_queries / (total_time / 1000),
                "resource_usage": {
                    "memory_delta_mb": end_resources["memory_mb"] - start_resources["memory_mb"],
                    "cpu_avg_percent": (start_resources["cpu_percent"] + end_resources["cpu_percent"]) / 2
                }
            }
            
            search_benchmarks.append(benchmark_result)
            
            # Performance assertions
            assert benchmark_result["success_rate"] > 0.9, \
                f"Search success rate {benchmark_result['success_rate']:.3f} should be > 0.9"
            
            assert benchmark_result["avg_query_time_ms"] < 2000, \
                f"Average query time {benchmark_result['avg_query_time_ms']:.2f}ms should be < 2000ms"
        
        await self.coordinator.end_agent_session(session_id)
        self.benchmark_results["search_performance"] = search_benchmarks
    
    @pytest.mark.asyncio
    async def test_concurrent_operations_performance(self):
        """Benchmark concurrent memory operations"""
        
        # Test concurrent storage operations
        await self._benchmark_concurrent_storage()
        
        # Test concurrent search operations
        await self._benchmark_concurrent_search()
        
        # Test mixed concurrent operations
        await self._benchmark_mixed_concurrent_operations()
    
    async def _benchmark_concurrent_storage(self):
        """Benchmark concurrent storage operations"""
        
        concurrency_levels = [5, 10, 20, 50]
        concurrent_storage_benchmarks = []
        
        for concurrency in concurrency_levels:
            print(f"Testing concurrent storage with {concurrency} concurrent operations")
            
            # Create concurrent sessions
            sessions = []
            for i in range(min(concurrency, 10)):  # Limit concurrent sessions
                session_id = await self.coordinator.start_agent_session(
                    AgentRole.CLAUDE, f"Concurrent storage test {i}"
                )
                sessions.append(session_id)
            
            # Generate memories for concurrent storage
            memories_per_worker = 10
            total_memories = concurrency * memories_per_worker
            
            async def store_memory_batch(batch_id: int, session_id: str) -> Tuple[int, List[float]]:
                durations = []
                successes = 0
                
                for i in range(memories_per_worker):
                    memory = MemoryEntry(
                        collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                        agent_role=AgentRole.CLAUDE,
                        title=f"Concurrent Test Memory {batch_id}-{i}",
                        content=f"Concurrent storage test memory batch {batch_id}, item {i}. " * 5,
                        context={"concurrent_test": True, "batch_id": batch_id, "item": i},
                        tags=["concurrent", "test", f"batch_{batch_id}"]
                    )
                    
                    start = time.time()
                    success = await self.coordinator.memory_client.store_memory(memory)
                    duration = (time.time() - start) * 1000
                    
                    durations.append(duration)
                    if success:
                        successes += 1
                
                return successes, durations
            
            # Execute concurrent storage
            start_time = time.time()
            start_resources = self.resource_monitor.get_current_usage()
            
            # Create tasks for concurrent execution
            tasks = []
            for i in range(concurrency):
                session_id = sessions[i % len(sessions)]  # Distribute across available sessions
                task = store_memory_batch(i, session_id)
                tasks.append(task)
            
            # Execute all concurrent tasks
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            total_time = (time.time() - start_time) * 1000
            end_resources = self.resource_monitor.get_current_usage()
            
            # Process results
            all_durations = []
            total_successes = 0
            
            for result in results:
                if isinstance(result, Exception):
                    print(f"Concurrent batch failed: {result}")
                else:
                    successes, durations = result
                    total_successes += successes
                    all_durations.extend(durations)
            
            # Calculate benchmark metrics
            benchmark_result = {
                "concurrency_level": concurrency,
                "total_operations": total_memories,
                "successful_operations": total_successes,
                "success_rate": total_successes / total_memories,
                "total_time_ms": total_time,
                "avg_operation_time_ms": statistics.mean(all_durations) if all_durations else 0,
                "median_operation_time_ms": statistics.median(all_durations) if all_durations else 0,
                "max_operation_time_ms": max(all_durations) if all_durations else 0,
                "throughput_ops_per_sec": total_successes / (total_time / 1000),
                "resource_usage": {
                    "memory_delta_mb": end_resources["memory_mb"] - start_resources["memory_mb"],
                    "cpu_avg_percent": (start_resources["cpu_percent"] + end_resources["cpu_percent"]) / 2
                }
            }
            
            concurrent_storage_benchmarks.append(benchmark_result)
            
            # Clean up sessions
            for session_id in sessions:
                await self.coordinator.end_agent_session(session_id)
            
            # Performance assertions
            assert benchmark_result["success_rate"] > 0.8, \
                f"Concurrent storage success rate {benchmark_result['success_rate']:.3f} should be > 0.8"
        
        self.benchmark_results["concurrent_storage"] = concurrent_storage_benchmarks
    
    async def _benchmark_concurrent_search(self):
        """Benchmark concurrent search operations"""
        
        # Pre-populate with searchable data
        await self._populate_search_test_data()
        
        concurrency_levels = [5, 10, 20, 50]
        concurrent_search_benchmarks = []
        
        search_queries = [
            "database optimization",
            "performance improvement", 
            "API integration",
            "bug fixes",
            "architecture decisions",
            "memory system",
            "vector search",
            "authentication",
            "coordination protocol",
            "microservices"
        ]
        
        for concurrency in concurrency_levels:
            print(f"Testing concurrent search with {concurrency} concurrent queries")
            
            async def execute_search_batch(batch_id: int) -> Tuple[int, List[float], List[int]]:
                durations = []
                result_counts = []
                successes = 0
                
                queries_per_batch = 5
                for i in range(queries_per_batch):
                    query = search_queries[(batch_id * queries_per_batch + i) % len(search_queries)]
                    
                    start = time.time()
                    try:
                        memories = await self.coordinator.search_memories(
                            query=query,
                            limit=10
                        )
                        duration = (time.time() - start) * 1000
                        durations.append(duration)
                        result_counts.append(len(memories))
                        successes += 1
                    except Exception as e:
                        duration = (time.time() - start) * 1000
                        durations.append(duration)
                        result_counts.append(0)
                        print(f"Search failed: {query} - {e}")
                
                return successes, durations, result_counts
            
            # Execute concurrent searches
            start_time = time.time()
            start_resources = self.resource_monitor.get_current_usage()
            
            tasks = [execute_search_batch(i) for i in range(concurrency)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            total_time = (time.time() - start_time) * 1000
            end_resources = self.resource_monitor.get_current_usage()
            
            # Process results
            all_durations = []
            all_result_counts = []
            total_successes = 0
            total_queries = 0
            
            for result in results:
                if isinstance(result, Exception):
                    print(f"Concurrent search batch failed: {result}")
                else:
                    successes, durations, result_counts = result
                    total_successes += successes
                    total_queries += len(durations)
                    all_durations.extend(durations)
                    all_result_counts.extend(result_counts)
            
            # Calculate benchmark metrics
            benchmark_result = {
                "concurrency_level": concurrency,
                "total_queries": total_queries,
                "successful_queries": total_successes,
                "success_rate": total_successes / total_queries if total_queries > 0 else 0,
                "total_time_ms": total_time,
                "avg_query_time_ms": statistics.mean(all_durations) if all_durations else 0,
                "median_query_time_ms": statistics.median(all_durations) if all_durations else 0,
                "max_query_time_ms": max(all_durations) if all_durations else 0,
                "avg_results_per_query": statistics.mean(all_result_counts) if all_result_counts else 0,
                "throughput_queries_per_sec": total_successes / (total_time / 1000) if total_time > 0 else 0,
                "resource_usage": {
                    "memory_delta_mb": end_resources["memory_mb"] - start_resources["memory_mb"],
                    "cpu_avg_percent": (start_resources["cpu_percent"] + end_resources["cpu_percent"]) / 2
                }
            }
            
            concurrent_search_benchmarks.append(benchmark_result)
            
            # Performance assertions
            assert benchmark_result["success_rate"] > 0.85, \
                f"Concurrent search success rate {benchmark_result['success_rate']:.3f} should be > 0.85"
        
        self.benchmark_results["concurrent_search"] = concurrent_search_benchmarks
    
    async def _benchmark_mixed_concurrent_operations(self):
        """Benchmark mixed concurrent operations (storage + search)"""
        
        print("Testing mixed concurrent operations (storage + search)")
        
        session_id = await self.coordinator.start_agent_session(
            AgentRole.CLAUDE, "Mixed concurrent operations test"
        )
        
        async def storage_worker(worker_id: int) -> Dict[str, Any]:
            successes = 0
            durations = []
            
            for i in range(10):
                memory = MemoryEntry(
                    collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                    agent_role=AgentRole.CLAUDE,
                    title=f"Mixed Test Storage {worker_id}-{i}",
                    content=f"Mixed concurrent test storage worker {worker_id}, item {i}. " * 3,
                    context={"mixed_test": True, "worker_id": worker_id, "item": i},
                    tags=["mixed", "storage", f"worker_{worker_id}"]
                )
                
                start = time.time()
                success = await self.coordinator.memory_client.store_memory(memory)
                duration = (time.time() - start) * 1000
                
                durations.append(duration)
                if success:
                    successes += 1
                
                # Small delay between operations
                await asyncio.sleep(0.01)
            
            return {"type": "storage", "successes": successes, "durations": durations}
        
        async def search_worker(worker_id: int) -> Dict[str, Any]:
            successes = 0
            durations = []
            result_counts = []
            
            queries = ["mixed test", "storage", "performance", "concurrent", "benchmark"]
            
            for i in range(10):
                query = queries[i % len(queries)]
                
                start = time.time()
                try:
                    memories = await self.coordinator.search_memories(
                        query=query,
                        limit=5
                    )
                    duration = (time.time() - start) * 1000
                    durations.append(duration)
                    result_counts.append(len(memories))
                    successes += 1
                except Exception:
                    duration = (time.time() - start) * 1000
                    durations.append(duration)
                    result_counts.append(0)
                
                # Small delay between operations
                await asyncio.sleep(0.01)
            
            return {"type": "search", "successes": successes, "durations": durations, "result_counts": result_counts}
        
        # Execute mixed concurrent operations
        start_time = time.time()
        start_resources = self.resource_monitor.get_current_usage()
        
        # Create mixed workload: 5 storage workers + 5 search workers
        tasks = []
        for i in range(5):
            tasks.append(storage_worker(i))
            tasks.append(search_worker(i))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = (time.time() - start_time) * 1000
        end_resources = self.resource_monitor.get_current_usage()
        
        # Process results
        storage_results = [r for r in results if isinstance(r, dict) and r["type"] == "storage"]
        search_results = [r for r in results if isinstance(r, dict) and r["type"] == "search"]
        
        # Calculate mixed operation metrics
        total_storage_ops = sum(len(r["durations"]) for r in storage_results)
        total_storage_successes = sum(r["successes"] for r in storage_results)
        total_search_ops = sum(len(r["durations"]) for r in search_results)
        total_search_successes = sum(r["successes"] for r in search_results)
        
        all_storage_durations = []
        all_search_durations = []
        
        for r in storage_results:
            all_storage_durations.extend(r["durations"])
        for r in search_results:
            all_search_durations.extend(r["durations"])
        
        benchmark_result = {
            "total_operations": total_storage_ops + total_search_ops,
            "storage_operations": {
                "total": total_storage_ops,
                "successful": total_storage_successes,
                "success_rate": total_storage_successes / total_storage_ops if total_storage_ops > 0 else 0,
                "avg_duration_ms": statistics.mean(all_storage_durations) if all_storage_durations else 0
            },
            "search_operations": {
                "total": total_search_ops,
                "successful": total_search_successes,
                "success_rate": total_search_successes / total_search_ops if total_search_ops > 0 else 0,
                "avg_duration_ms": statistics.mean(all_search_durations) if all_search_durations else 0
            },
            "overall_metrics": {
                "total_time_ms": total_time,
                "throughput_ops_per_sec": (total_storage_successes + total_search_successes) / (total_time / 1000),
                "resource_usage": {
                    "memory_delta_mb": end_resources["memory_mb"] - start_resources["memory_mb"],
                    "cpu_avg_percent": (start_resources["cpu_percent"] + end_resources["cpu_percent"]) / 2
                }
            }
        }
        
        await self.coordinator.end_agent_session(session_id)
        self.benchmark_results["mixed_concurrent"] = benchmark_result
        
        # Performance assertions
        assert benchmark_result["storage_operations"]["success_rate"] > 0.9, \
            "Mixed concurrent storage success rate should be > 0.9"
        assert benchmark_result["search_operations"]["success_rate"] > 0.9, \
            "Mixed concurrent search success rate should be > 0.9"
    
    def _generate_test_memories(self, scenario: Dict[str, Any]) -> List[MemoryEntry]:
        """Generate test memories for benchmarking"""
        
        memories = []
        content_templates = {
            "small": "Test memory content {i}",
            "medium": "Test memory content {i}. " * 10,
            "large": "Test memory content {i}. " * 50
        }
        
        complexity_configs = {
            "simple": {"tags": ["test"], "context": {}},
            "complex": {
                "tags": ["test", "performance", "benchmark", "complex"],
                "context": {"test_type": "performance", "complexity": "complex"}
            },
            "detailed": {
                "tags": ["test", "performance", "benchmark", "detailed", "comprehensive"],
                "context": {
                    "test_type": "performance",
                    "complexity": "detailed",
                    "metadata": {"created_for": "benchmarking", "scenario": scenario["name"]},
                    "attributes": {"size": scenario["content_size"], "count": scenario["count"]}
                }
            }
        }
        
        content_template = content_templates[scenario["content_size"]]
        complexity_config = complexity_configs[scenario["complexity"]]
        
        for i in range(scenario["count"]):
            memory = MemoryEntry(
                collection=MemoryCollection.DEVELOPMENT_PROGRESS,
                agent_role=AgentRole.CLAUDE,
                title=f"Benchmark Test Memory {scenario['name']} {i}",
                content=content_template.format(i=i),
                tags=complexity_config["tags"] + [f"item_{i}"],
                context={**complexity_config["context"], "item_id": i, "scenario": scenario["name"]}
            )
            memories.append(memory)
        
        return memories
    
    async def _populate_search_test_data(self):
        """Pre-populate memory system with searchable test data"""
        
        # Only populate if not already done
        existing_memories = await self.coordinator.search_memories(
            query="search_test_data",
            limit=1
        )
        
        if existing_memories:
            return  # Already populated
        
        test_data = [
            {
                "title": "Database Query Optimization Implementation",
                "content": "Implemented database query optimization using btree indexes and query plan analysis. Reduced query execution time by 60% for property search operations.",
                "tags": ["database", "optimization", "performance", "queries", "btree", "search"],
                "collection": MemoryCollection.DEVELOPMENT_PROGRESS
            },
            {
                "title": "API Rate Limiting Integration",
                "content": "Integrated rate limiting for external API calls to Domain, REA, and CoreLogic services. Implemented exponential backoff and retry logic for robust API integration.",
                "tags": ["api", "integration", "rate-limiting", "domain", "rea", "corelogic", "retry"],
                "collection": MemoryCollection.API_INTEGRATION
            },
            {
                "title": "Microservices Architecture Design",
                "content": "Designed microservices architecture for property intelligence platform with independent agent services and unified state management through LangGraph workflows.",
                "tags": ["architecture", "microservices", "design", "agents", "langgraph", "workflows"],
                "collection": MemoryCollection.ARCHITECTURE
            },
            {
                "title": "Vector Search Performance Bug Fix",
                "content": "Fixed performance issue in vector similarity search by implementing connection pooling and parallel query processing. Resolved timeout issues under high load conditions.",
                "tags": ["bug-fix", "vector-search", "performance", "connection-pooling", "parallel", "timeout"],
                "collection": MemoryCollection.BUGS_AND_FIXES
            },
            {
                "title": "Cross-Agent Coordination Protocol",
                "content": "Established coordination protocols for handoffs between Claude, Gemini, and Windsurf agents. Includes context preservation and priority-based queue management.",
                "tags": ["coordination", "handoff", "context", "priority", "queue", "agents"],
                "collection": MemoryCollection.AGENT_COORDINATION
            }
        ]
        
        # Store test data
        for data in test_data:
            memory = MemoryEntry(
                collection=data["collection"],
                agent_role=AgentRole.CLAUDE,
                title=data["title"],
                content=data["content"],
                tags=data["tags"] + ["search_test_data"],
                context={"test_data": True, "search_benchmark": True}
            )
            await self.coordinator.memory_client.store_memory(memory)
    
    def generate_benchmark_report(self) -> Dict[str, Any]:
        """Generate comprehensive benchmark report"""
        
        resource_stats = self.resource_monitor.get_statistics()
        
        report = {
            "benchmark_timestamp": datetime.utcnow().isoformat(),
            "system_info": {
                "cpu_count": psutil.cpu_count(),
                "memory_total_gb": psutil.virtual_memory().total / (1024**3),
                "python_version": f"{resource.getrusage(resource.RUSAGE_SELF).ru_utime:.2f}s user time"
            },
            "resource_statistics": resource_stats,
            "benchmark_results": self.benchmark_results,
            "summary": {
                "total_benchmarks": len(self.benchmark_results),
                "performance_grade": self._calculate_performance_grade()
            }
        }
        
        return report
    
    def _calculate_performance_grade(self) -> str:
        """Calculate overall performance grade"""
        
        scores = []
        
        # Grade storage performance
        if "storage_performance" in self.benchmark_results:
            storage_scores = []
            for benchmark in self.benchmark_results["storage_performance"]:
                if benchmark["success_rate"] > 0.95 and benchmark["avg_operation_time_ms"] < 500:
                    storage_scores.append(90)
                elif benchmark["success_rate"] > 0.9 and benchmark["avg_operation_time_ms"] < 1000:
                    storage_scores.append(80)
                else:
                    storage_scores.append(70)
            scores.extend(storage_scores)
        
        # Grade search performance
        if "search_performance" in self.benchmark_results:
            search_scores = []
            for benchmark in self.benchmark_results["search_performance"]:
                if benchmark["success_rate"] > 0.95 and benchmark["avg_query_time_ms"] < 1000:
                    search_scores.append(90)
                elif benchmark["success_rate"] > 0.9 and benchmark["avg_query_time_ms"] < 2000:
                    search_scores.append(80)
                else:
                    search_scores.append(70)
            scores.extend(search_scores)
        
        # Grade concurrent performance
        if "concurrent_storage" in self.benchmark_results:
            for benchmark in self.benchmark_results["concurrent_storage"]:
                if benchmark["success_rate"] > 0.9 and benchmark["throughput_ops_per_sec"] > 50:
                    scores.append(85)
                elif benchmark["success_rate"] > 0.8 and benchmark["throughput_ops_per_sec"] > 25:
                    scores.append(75)
                else:
                    scores.append(65)
        
        if not scores:
            return "N/A"
        
        avg_score = statistics.mean(scores)
        
        if avg_score >= 90:
            return "A"
        elif avg_score >= 80:
            return "B"
        elif avg_score >= 70:
            return "C"
        elif avg_score >= 60:
            return "D"
        else:
            return "F"


class ResourceMonitor:
    """Monitor system resource usage during benchmarks"""
    
    def __init__(self):
        self.monitoring = False
        self.measurements = []
        self.start_time = None
    
    def start_monitoring(self):
        """Start resource monitoring"""
        self.monitoring = True
        self.measurements = []
        self.start_time = time.time()
    
    def stop_monitoring(self):
        """Stop resource monitoring"""
        self.monitoring = False
    
    def get_current_usage(self) -> Dict[str, float]:
        """Get current resource usage"""
        process = psutil.Process()
        
        return {
            "memory_mb": process.memory_info().rss / (1024 * 1024),
            "cpu_percent": process.cpu_percent(),
            "timestamp": time.time() - (self.start_time or 0)
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get resource usage statistics"""
        if not self.measurements:
            return {"status": "no_measurements"}
        
        memory_values = [m["memory_mb"] for m in self.measurements]
        cpu_values = [m["cpu_percent"] for m in self.measurements if m["cpu_percent"] > 0]
        
        return {
            "memory_stats": {
                "min_mb": min(memory_values) if memory_values else 0,
                "max_mb": max(memory_values) if memory_values else 0,
                "avg_mb": statistics.mean(memory_values) if memory_values else 0
            },
            "cpu_stats": {
                "min_percent": min(cpu_values) if cpu_values else 0,
                "max_percent": max(cpu_values) if cpu_values else 0,
                "avg_percent": statistics.mean(cpu_values) if cpu_values else 0
            },
            "measurement_count": len(self.measurements)
        }


# Test execution
@pytest.mark.asyncio
async def test_comprehensive_memory_benchmarks():
    """Run comprehensive memory performance benchmarks"""
    
    benchmark = MemoryPerformanceBenchmark()
    
    # Run all benchmark tests
    await benchmark.test_memory_storage_performance()
    await benchmark.test_search_query_performance()
    await benchmark.test_concurrent_operations_performance()
    
    # Generate and validate report
    report = benchmark.generate_benchmark_report()
    
    # Save benchmark report
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    report_filename = f"memory_benchmark_report_{timestamp}.json"
    
    import json
    with open(report_filename, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    print(f"Benchmark report saved to: {report_filename}")
    
    # Assert overall performance
    assert report["summary"]["performance_grade"] in ["A", "B", "C"], \
        f"Performance grade {report['summary']['performance_grade']} should be C or better"
    
    return report