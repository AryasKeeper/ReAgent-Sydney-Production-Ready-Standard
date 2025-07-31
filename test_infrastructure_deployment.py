#!/usr/bin/env python3
"""
ReAgent Infrastructure Deployment Validation Script
Tests all core services for proper configuration and connectivity
"""

import json
import sys
import time
import requests
import psycopg2
import redis
from typing import Dict, List, Tuple


class InfrastructureValidator:
    """Validates the complete ReAgent infrastructure deployment"""
    
    def __init__(self):
        self.results = {}
        self.services = {
            'postgres': {'host': 'localhost', 'port': 5432},
            'redis': {'host': 'localhost', 'port': 6379}, 
            'weaviate': {'host': 'localhost', 'port': 8080},
            'prometheus': {'host': 'localhost', 'port': 9090},
            'grafana': {'host': 'localhost', 'port': 3001}
        }
    
    def test_postgres(self) -> Tuple[bool, str]:
        """Test PostgreSQL + TimescaleDB connection"""
        try:
            conn = psycopg2.connect(
                host='localhost',
                port=5432,
                database='reagent',
                user='reagent',
                password='reagent_dev_password'
            )
            
            cursor = conn.cursor()
            
            # Test basic connectivity
            cursor.execute("SELECT 1;")
            result = cursor.fetchone()
            
            # Test TimescaleDB extension
            cursor.execute("SELECT extname FROM pg_extension WHERE extname = 'timescaledb';")
            timescale_result = cursor.fetchone()
            
            cursor.close()
            conn.close()
            
            if result and timescale_result:
                return True, "PostgreSQL + TimescaleDB connection successful"
            else:
                return False, "TimescaleDB extension not found"
                
        except Exception as e:
            return False, f"PostgreSQL connection failed: {str(e)}"
    
    def test_redis(self) -> Tuple[bool, str]:
        """Test Redis connection and basic operations"""
        try:
            r = redis.Redis(host='localhost', port=6379, db=0)
            
            # Test basic operations
            r.set('test_key', 'test_value')
            value = r.get('test_key')
            r.delete('test_key')
            
            if value == b'test_value':
                info = r.info()
                version = info.get('redis_version', 'unknown')
                return True, f"Redis connection successful (v{version})"
            else:
                return False, "Redis basic operations failed"
                
        except Exception as e:
            return False, f"Redis connection failed: {str(e)}"
    
    def test_weaviate(self) -> Tuple[bool, str]:
        """Test Weaviate vector database"""
        try:
            # Test health endpoint
            response = requests.get('http://localhost:8080/v1/.well-known/ready', timeout=10)
            if response.status_code != 200:
                return False, f"Weaviate health check failed: {response.status_code}"
            
            # Test meta endpoint for modules
            meta_response = requests.get('http://localhost:8080/v1/meta', timeout=10)
            if meta_response.status_code != 200:
                return False, f"Weaviate meta endpoint failed: {meta_response.status_code}"
            
            meta_data = meta_response.json()
            modules = meta_data.get('modules', {})
            
            required_modules = ['text2vec-openai', 'generative-openai', 'qna-openai']
            missing_modules = [mod for mod in required_modules if mod not in modules]
            
            if missing_modules:
                return False, f"Missing required modules: {missing_modules}"
            
            version = meta_data.get('version', 'unknown')
            return True, f"Weaviate healthy (v{version}) with OpenAI modules"
            
        except Exception as e:
            return False, f"Weaviate connection failed: {str(e)}"
    
    def test_prometheus(self) -> Tuple[bool, str]:
        """Test Prometheus monitoring"""
        try:
            # Test health endpoint
            response = requests.get('http://localhost:9090/-/healthy', timeout=10)
            if response.status_code != 200:
                return False, f"Prometheus health check failed: {response.status_code}"
            
            # Test metrics endpoint
            metrics_response = requests.get('http://localhost:9090/api/v1/query?query=up', timeout=10)
            if metrics_response.status_code != 200:
                return False, f"Prometheus metrics endpoint failed: {metrics_response.status_code}"
            
            return True, "Prometheus monitoring active"
            
        except Exception as e:
            return False, f"Prometheus connection failed: {str(e)}"
    
    def test_grafana(self) -> Tuple[bool, str]:
        """Test Grafana dashboard service"""
        try:
            # Test health endpoint
            response = requests.get('http://localhost:3001/api/health', timeout=10)
            if response.status_code != 200:
                return False, f"Grafana health check failed: {response.status_code}"
            
            health_data = response.json()
            version = health_data.get('version', 'unknown')
            database = health_data.get('database', 'unknown')
            
            if database != 'ok':
                return False, f"Grafana database not healthy: {database}"
            
            return True, f"Grafana dashboard active (v{version})"
            
        except Exception as e:
            return False, f"Grafana connection failed: {str(e)}"
    
    def test_network_connectivity(self) -> Tuple[bool, str]:
        """Test Docker network connectivity between services"""
        try:
            # Test if services can resolve each other by hostname
            test_cases = [
                ('PostgreSQL', 'localhost:5432'),
                ('Redis', 'localhost:6379'),
                ('Weaviate', 'localhost:8080'),
                ('Prometheus', 'localhost:9090'),
                ('Grafana', 'localhost:3001')
            ]
            
            failed_connections = []
            for service, endpoint in test_cases:
                try:
                    import socket
                    host, port = endpoint.split(':')
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(5)
                    result = sock.connect_ex((host, int(port)))
                    sock.close()
                    
                    if result != 0:
                        failed_connections.append(service)
                except Exception:
                    failed_connections.append(service)
            
            if failed_connections:
                return False, f"Network connectivity failed for: {failed_connections}"
            
            return True, "All services reachable via network"
            
        except Exception as e:
            return False, f"Network connectivity test failed: {str(e)}"
    
    def run_validation(self) -> Dict:
        """Run complete infrastructure validation"""
        print("🚀 Starting ReAgent Infrastructure Validation...")
        print("=" * 60)
        
        tests = [
            ('PostgreSQL + TimescaleDB', self.test_postgres),
            ('Redis Cache', self.test_redis),
            ('Weaviate Vector DB', self.test_weaviate),
            ('Prometheus Monitoring', self.test_prometheus),
            ('Grafana Dashboards', self.test_grafana),
            ('Network Connectivity', self.test_network_connectivity)
        ]
        
        passed = 0
        failed = 0
        
        for test_name, test_func in tests:
            print(f"Testing {test_name}...", end=" ")
            
            try:
                success, message = test_func()
                if success:
                    print(f"✅ PASS - {message}")
                    passed += 1
                    self.results[test_name] = {'status': 'PASS', 'message': message}
                else:
                    print(f"❌ FAIL - {message}")
                    failed += 1
                    self.results[test_name] = {'status': 'FAIL', 'message': message}
                    
            except Exception as e:
                print(f"❌ ERROR - {str(e)}")
                failed += 1
                self.results[test_name] = {'status': 'ERROR', 'message': str(e)}
        
        print("=" * 60)
        print(f"Validation Complete: {passed} passed, {failed} failed")
        
        # Generate summary
        summary = {
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'total_tests': len(tests),
            'passed': passed,
            'failed': failed,
            'success_rate': f"{(passed/len(tests)*100):.1f}%",
            'overall_status': 'HEALTHY' if failed == 0 else 'ISSUES_DETECTED',
            'test_results': self.results
        }
        
        return summary


def main():
    """Main execution function"""
    validator = InfrastructureValidator()
    results = validator.run_validation()
    
    # Save results to file
    with open('infrastructure_validation_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n📊 Detailed results saved to: infrastructure_validation_results.json")
    
    if results['overall_status'] == 'HEALTHY':
        print("🎉 Infrastructure deployment successful! All services are healthy.")
        sys.exit(0)
    else:
        print("⚠️  Infrastructure has issues that need attention.")
        sys.exit(1)


if __name__ == '__main__':
    main()