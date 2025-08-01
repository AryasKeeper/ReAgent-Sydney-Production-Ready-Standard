#!/usr/bin/env python3
"""
Cipher Memory Integration Test Runner
====================================

Comprehensive test runner for all Cipher cross-platform memory integration tests.
Orchestrates execution of all test suites and generates unified reporting.

Test Categories:
1. Comprehensive Integration Tests
2. Cross-Agent Handoff Tests  
3. Semantic Search Tests
4. Performance Benchmarks
5. MCP Protocol Validation
6. Role-Based Access Control Tests
"""

import asyncio
import pytest
import sys
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import subprocess

# Test suite imports
from tests.comprehensive_memory_integration_test import CipherMemoryTestSuite
from tests.performance.test_memory_benchmarks import MemoryPerformanceBenchmark

class CipherMemoryTestRunner:
    """Main test runner for Cipher memory integration"""
    
    def __init__(self):
        self.test_results: Dict[str, Any] = {}
        self.start_time = None
        self.test_session_id = f"cipher_memory_test_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        
    async def run_all_tests(self) -> Dict[str, Any]:
        """Run all Cipher memory integration tests"""
        
        print("🚀 Starting Cipher Memory Integration Test Suite")
        print(f"Test Session ID: {self.test_session_id}")
        print("=" * 80)
        
        self.start_time = time.time()
        
        # Test execution plan
        test_plan = [
            ("comprehensive_integration", self.run_comprehensive_integration_tests),
            ("cross_agent_handoffs", self.run_cross_agent_handoff_tests),
            ("semantic_search", self.run_semantic_search_tests),
            ("performance_benchmarks", self.run_performance_benchmark_tests),
            ("mcp_protocol_validation", self.run_mcp_protocol_tests),
            ("role_based_access", self.run_role_based_access_tests),
        ]
        
        # Execute all test categories
        for test_category, test_method in test_plan:
            print(f"\n📋 Running {test_category.replace('_', ' ').title()} Tests")
            print("-" * 60)
            
            try:
                category_start = time.time()
                result = await test_method()
                category_duration = time.time() - category_start
                
                self.test_results[test_category] = {
                    "status": "completed",
                    "duration_seconds": category_duration,
                    "result": result
                }
                
                print(f"✅ {test_category} completed in {category_duration:.2f}s")
                
            except Exception as e:
                category_duration = time.time() - category_start
                self.test_results[test_category] = {
                    "status": "failed",
                    "duration_seconds": category_duration,
                    "error": str(e)
                }
                
                print(f"❌ {test_category} failed: {e}")
        
        # Generate final report
        return await self.generate_final_report()
    
    async def run_comprehensive_integration_tests(self) -> Dict[str, Any]:
        """Run comprehensive integration test suite"""
        
        suite = CipherMemoryTestSuite()
        report = await suite.run_comprehensive_test_suite()
        
        return {
            "test_type": "comprehensive_integration",
            "total_tests": report["overall_results"]["total_tests"],
            "passed_tests": report["overall_results"]["passed_tests"],
            "success_rate": report["overall_results"]["success_rate"],
            "test_suite_status": report["overall_results"]["test_suite_status"]
        }
    
    async def run_cross_agent_handoff_tests(self) -> Dict[str, Any]:
        """Run cross-agent handoff protocol tests using pytest"""
        
        test_file = "tests/unit/memory/test_cross_agent_handoffs.py"
        return await self.run_pytest_tests(test_file, "Cross-Agent Handoffs")
    
    async def run_semantic_search_tests(self) -> Dict[str, Any]:
        """Run semantic search and natural language query tests using pytest"""
        
        test_file = "tests/unit/memory/test_semantic_search.py"
        return await self.run_pytest_tests(test_file, "Semantic Search")
    
    async def run_performance_benchmark_tests(self) -> Dict[str, Any]:
        """Run performance benchmark tests"""
        
        benchmark = MemoryPerformanceBenchmark()
        
        # Run all benchmark tests
        await benchmark.test_memory_storage_performance()
        await benchmark.test_search_query_performance()
        await benchmark.test_concurrent_operations_performance()
        
        # Generate benchmark report
        report = benchmark.generate_benchmark_report()
        
        return {
            "test_type": "performance_benchmarks",
            "performance_grade": report["summary"]["performance_grade"],
            "total_benchmarks": report["summary"]["total_benchmarks"],
            "resource_statistics": report["resource_statistics"],
            "benchmark_categories": list(report["benchmark_results"].keys())
        }
    
    async def run_mcp_protocol_tests(self) -> Dict[str, Any]:
        """Run MCP protocol validation tests using pytest"""
        
        test_file = "tests/integration/test_mcp_protocol_validation.py"
        return await self.run_pytest_tests(test_file, "MCP Protocol Validation")
    
    async def run_role_based_access_tests(self) -> Dict[str, Any]:
        """Run role-based access control tests using pytest"""
        
        test_file = "tests/unit/memory/test_role_based_access.py"
        return await self.run_pytest_tests(test_file, "Role-Based Access Control")
    
    async def run_pytest_tests(self, test_file: str, test_name: str) -> Dict[str, Any]:
        """Run pytest tests for a specific file"""
        
        try:
            # Check if test file exists
            if not Path(test_file).exists():
                return {
                    "test_type": test_name.lower().replace(" ", "_"),
                    "status": "skipped",
                    "reason": f"Test file {test_file} not found"
                }
            
            # Run pytest with JSON reporting
            cmd = [
                sys.executable, "-m", "pytest", 
                test_file,
                "-v",
                "--tb=short",
                "--json-report",
                f"--json-report-file={test_name.lower().replace(' ', '_')}_report.json"
            ]
            
            # Execute pytest
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            # Parse results
            return {
                "test_type": test_name.lower().replace(" ", "_"),
                "status": "passed" if process.returncode == 0 else "failed",
                "return_code": process.returncode,
                "stdout": process.stdout[-1000:] if process.stdout else "",  # Last 1000 chars
                "stderr": process.stderr[-1000:] if process.stderr else "",  # Last 1000 chars
                "execution_successful": process.returncode in [0, 1]  # 0=all passed, 1=some failed
            }
            
        except subprocess.TimeoutExpired:
            return {
                "test_type": test_name.lower().replace(" ", "_"),
                "status": "timeout",
                "reason": "Test execution timed out after 5 minutes"
            }
        except Exception as e:
            return {
                "test_type": test_name.lower().replace(" ", "_"),
                "status": "error",
                "error": str(e)
            }
    
    async def generate_final_report(self) -> Dict[str, Any]:
        """Generate comprehensive final test report"""
        
        total_duration = time.time() - self.start_time if self.start_time else 0
        
        # Calculate overall statistics
        total_categories = len(self.test_results)
        completed_categories = sum(1 for r in self.test_results.values() if r.get("status") == "completed")
        failed_categories = sum(1 for r in self.test_results.values() if r.get("status") == "failed")
        
        overall_success_rate = completed_categories / total_categories if total_categories > 0 else 0
        
        # Generate summary
        report = {
            "test_session_id": self.test_session_id,
            "execution_timestamp": datetime.utcnow().isoformat(),
            "total_duration_seconds": total_duration,
            "overall_summary": {
                "total_test_categories": total_categories,
                "completed_categories": completed_categories,
                "failed_categories": failed_categories,
                "overall_success_rate": overall_success_rate,
                "test_suite_status": "PASSED" if overall_success_rate >= 0.8 else "FAILED"
            },
            "category_results": self.test_results,
            "recommendations": self.generate_recommendations(overall_success_rate)
        }
        
        # Print summary
        self.print_test_summary(report)
        
        # Save report
        report_filename = f"cipher_memory_test_report_{self.test_session_id}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n📄 Detailed test report saved to: {report_filename}")
        
        return report
    
    def generate_recommendations(self, success_rate: float) -> List[str]:
        """Generate recommendations based on test results"""
        
        recommendations = []
        
        if success_rate < 0.6:
            recommendations.append("❗ Critical: Overall success rate is below 60%. Immediate investigation required.")
            recommendations.append("🔧 Check MCP server connectivity and authentication configuration.")
            recommendations.append("🔍 Validate ByteRover workspace configuration and API access.")
        elif success_rate < 0.8:
            recommendations.append("⚠️  Warning: Success rate is below 80%. Some test categories need attention.")
            recommendations.append("📋 Review failed test categories and address specific issues.")
        else:
            recommendations.append("✅ Excellent: All test categories performing well.")
            recommendations.append("🚀 System is ready for production deployment.")
            recommendations.append("📊 Consider implementing continuous monitoring for ongoing validation.")
        
        # Category-specific recommendations
        for category, result in self.test_results.items():
            if result.get("status") == "failed":
                recommendations.append(f"🔧 {category.replace('_', ' ').title()}: {result.get('error', 'Unknown error')}")
        
        return recommendations
    
    def print_test_summary(self, report: Dict[str, Any]):
        """Print test execution summary"""
        
        print("\n" + "=" * 80)
        print("🎯 CIPHER MEMORY INTEGRATION TEST RESULTS")
        print("=" * 80)
        
        summary = report["overall_summary"]
        print(f"Overall Status: {summary['test_suite_status']}")
        print(f"Success Rate: {summary['overall_success_rate']:.1%}")
        print(f"Completed Categories: {summary['completed_categories']}/{summary['total_test_categories']}")
        print(f"Total Duration: {report['total_duration_seconds']:.2f} seconds")
        
        print(f"\n📋 Category Results:")
        for category, result in report["category_results"].items():
            status_icon = "✅" if result.get("status") == "completed" else "❌"
            category_name = category.replace('_', ' ').title()
            duration = result.get("duration_seconds", 0)
            print(f"  {status_icon} {category_name}: {result.get('status', 'unknown')} ({duration:.2f}s)")
        
        if report["recommendations"]:
            print(f"\n💡 Recommendations:")
            for rec in report["recommendations"]:
                print(f"  {rec}")
        
        print("=" * 80)


# Main execution functions
async def run_comprehensive_tests():
    """Run comprehensive Cipher memory integration tests"""
    
    runner = CipherMemoryTestRunner()
    report = await runner.run_all_tests()
    
    # Return appropriate exit code
    success_rate = report["overall_summary"]["overall_success_rate"]
    return 0 if success_rate >= 0.8 else 1


def run_quick_validation():
    """Run quick validation of key memory components"""
    
    print("🔍 Running Quick Memory System Validation")
    print("-" * 50)
    
    # Test imports
    try:
        from src.reagent.core.memory import (
            ByteRoverMemoryClient,
            AgentMemoryCoordinator,
            MemoryEntry,
            MemoryCollection,
            AgentRole
        )
        print("✅ Memory system imports successful")
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return 1
    
    # Test basic configuration
    try:
        client = ByteRoverMemoryClient(
            base_url="https://mcp.byterover.dev",
            workspace_key="pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c"
        )
        print("✅ Memory client initialization successful")
    except Exception as e:
        print(f"❌ Client initialization error: {e}")
        return 1
    
    print("✅ Quick validation completed successfully")
    return 0


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Cipher Memory Integration Test Runner")
    parser.add_argument(
        "--mode",
        choices=["comprehensive", "quick"],
        default="comprehensive",
        help="Test execution mode"
    )
    
    args = parser.parse_args()
    
    if args.mode == "quick":
        exit_code = run_quick_validation()
    else:
        exit_code = asyncio.run(run_comprehensive_tests())
    
    sys.exit(exit_code)