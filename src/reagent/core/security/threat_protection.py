"""
Advanced Threat Protection and DDoS Mitigation

Enterprise-grade threat protection system with real-time monitoring,
automated threat response, and comprehensive security intelligence.
"""

import asyncio
import hashlib
import ipaddress
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import json
import re

import redis.asyncio as redis
from fastapi import Request, HTTPException, status
import geoip2.database
import geoip2.errors

from ...config.settings import settings
from ...utils.logging import get_reagent_logger

logger = get_reagent_logger("threat_protection")


class ThreatLevel(Enum):
    """Threat severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ThreatType(Enum):
    """Types of security threats."""
    BRUTE_FORCE = "brute_force"
    DDoS = "ddos"
    SQL_INJECTION = "sql_injection"
    XSS = "xss"
    SUSPICIOUS_BEHAVIOR = "suspicious_behavior"
    BOT_TRAFFIC = "bot_traffic"
    GEO_ANOMALY = "geo_anomaly"
    RATE_LIMIT_ABUSE = "rate_limit_abuse"
    CREDENTIAL_STUFFING = "credential_stuffing"
    API_ABUSE = "api_abuse"


class ActionType(Enum):
    """Security response actions."""
    BLOCK = "block"
    CHALLENGE = "challenge"
    MONITOR = "monitor"
    RATE_LIMIT = "rate_limit"
    QUARANTINE = "quarantine"
    NOTIFY = "notify"


@dataclass
class ThreatIndicator:
    """Security threat indicator."""
    
    indicator_type: ThreatType
    source_ip: str
    threat_level: ThreatLevel
    confidence_score: float
    detection_time: datetime
    description: str
    evidence: Dict[str, Any] = field(default_factory=dict)
    user_agent: Optional[str] = None
    endpoint: Optional[str] = None
    tenant_id: Optional[str] = None
    geo_location: Optional[Dict[str, str]] = None


@dataclass
class SecurityAction:
    """Security response action."""
    
    action_type: ActionType
    target_ip: str
    duration_seconds: int
    reason: str
    created_at: datetime
    expires_at: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


class ThreatIntelligence:
    """
    Real-time threat intelligence and protection system.
    
    Provides comprehensive threat detection including:
    - DDoS attack mitigation
    - Brute force protection
    - Bot traffic detection
    - Geographic anomaly detection
    - Behavioral analysis
    - Automated response actions
    """
    
    def __init__(self, redis_client=None):
        self.redis = redis_client
        self.logger = get_reagent_logger(__name__)
        
        # Threat detection thresholds
        self.detection_thresholds = {
            # DDoS detection
            "requests_per_second": 50,
            "requests_per_minute": 1000,
            "concurrent_connections": 100,
            
            # Brute force detection
            "failed_logins_per_hour": 20,
            "failed_logins_per_ip": 10,
            "credential_attempts": 5,
            
            # Bot detection
            "request_pattern_similarity": 0.9,
            "user_agent_suspicion": 0.8,
            "javascript_challenge_failure": 3,
            
            # Geographic anomalies
            "login_country_change": True,
            "impossible_travel_speed": 1000,  # km/h
            
            # API abuse
            "endpoint_abuse_ratio": 0.3,
            "error_rate_threshold": 0.5,
            "payload_size_anomaly": 10  # MB
        }
        
        # Known malicious indicators
        self.known_threats = {
            "malicious_ips": set(),
            "malicious_user_agents": set(),
            "malicious_asns": set(),
            "tor_exit_nodes": set()
        }
        
        # GeoIP database (in production, use MaxMind GeoIP2)
        self.geoip_db = None
        try:
            # self.geoip_db = geoip2.database.Reader('/path/to/GeoLite2-City.mmdb')
            pass  # Placeholder for GeoIP integration
        except Exception as e:
            self.logger.warning(f"GeoIP database not available: {e}")
        
        # Active security actions
        self.security_actions: Dict[str, SecurityAction] = {}
    
    async def analyze_request(self, request: Request) -> Optional[ThreatIndicator]:
        """
        Analyze incoming request for security threats.
        
        Args:
            request: FastAPI request object
            
        Returns:
            ThreatIndicator if threat detected, None otherwise
        """
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("User-Agent", "")
        
        # Perform multiple threat checks in parallel
        threat_checks = await asyncio.gather(
            self._check_ddos_patterns(client_ip, request),
            self._check_brute_force_attempts(client_ip, request),
            self._check_bot_behavior(client_ip, user_agent, request),
            self._check_payload_anomalies(request),
            self._check_geographic_anomalies(client_ip, request),
            self._check_known_threats(client_ip, user_agent),
            return_exceptions=True
        )
        
        # Find highest severity threat
        highest_threat = None
        for threat in threat_checks:
            if isinstance(threat, ThreatIndicator):
                if not highest_threat or self._threat_severity_score(threat) > self._threat_severity_score(highest_threat):
                    highest_threat = threat
        
        return highest_threat
    
    async def _check_ddos_patterns(self, client_ip: str, request: Request) -> Optional[ThreatIndicator]:
        """Check for DDoS attack patterns."""
        if not self.redis:
            return None
        
        current_time = int(time.time())
        
        # Check requests per second
        rps_key = f"ddos:rps:{client_ip}"
        rps_count = await self.redis.incr(rps_key)
        await self.redis.expire(rps_key, 1)
        
        if rps_count > self.detection_thresholds["requests_per_second"]:
            return ThreatIndicator(
                indicator_type=ThreatType.DDoS,
                source_ip=client_ip,
                threat_level=ThreatLevel.HIGH,
                confidence_score=0.9,
                detection_time=datetime.utcnow(),
                description=f"DDoS attack detected: {rps_count} requests per second",
                evidence={
                    "requests_per_second": rps_count,
                    "threshold": self.detection_thresholds["requests_per_second"]
                },
                endpoint=str(request.url.path)
            )
        
        # Check requests per minute
        rpm_key = f"ddos:rpm:{client_ip}"
        rpm_count = await self.redis.incr(rpm_key)
        await self.redis.expire(rpm_key, 60)
        
        if rpm_count > self.detection_thresholds["requests_per_minute"]:
            return ThreatIndicator(
                indicator_type=ThreatType.DDoS,
                source_ip=client_ip,
                threat_level=ThreatLevel.CRITICAL,
                confidence_score=0.95,
                detection_time=datetime.utcnow(),
                description=f"Sustained DDoS attack: {rpm_count} requests per minute",
                evidence={
                    "requests_per_minute": rpm_count,
                    "threshold": self.detection_thresholds["requests_per_minute"]
                },
                endpoint=str(request.url.path)
            )
        
        return None
    
    async def _check_brute_force_attempts(self, client_ip: str, request: Request) -> Optional[ThreatIndicator]:
        """Check for brute force attack patterns."""
        if not self.redis:
            return None
        
        # Check if this is an authentication endpoint
        auth_endpoints = ["/auth/login", "/oauth/token", "/api/v1/auth/login"]
        if not any(request.url.path.startswith(endpoint) for endpoint in auth_endpoints):
            return None
        
        # Check failed login attempts
        failed_key = f"brute_force:failed:{client_ip}"
        failed_count = await self.redis.get(failed_key)
        failed_count = int(failed_count) if failed_count else 0
        
        if failed_count >= self.detection_thresholds["failed_logins_per_ip"]:
            return ThreatIndicator(
                indicator_type=ThreatType.BRUTE_FORCE,
                source_ip=client_ip,
                threat_level=ThreatLevel.HIGH,
                confidence_score=0.8,
                detection_time=datetime.utcnow(),
                description=f"Brute force attack detected: {failed_count} failed attempts",
                evidence={
                    "failed_attempts": failed_count,
                    "threshold": self.detection_thresholds["failed_logins_per_ip"]
                },
                endpoint=str(request.url.path)
            )
        
        return None
    
    async def _check_bot_behavior(self, client_ip: str, user_agent: str, request: Request) -> Optional[ThreatIndicator]:
        """Check for automated bot behavior."""
        if not self.redis:
            return None
        
        bot_indicators = 0
        confidence = 0.0
        evidence = {}
        
        # Check for suspicious user agents
        suspicious_patterns = [
            r'bot', r'crawler', r'spider', r'scraper', r'python-requests',
            r'curl', r'wget', r'libwww', r'urllib', r'httpie'
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, user_agent.lower()):
                bot_indicators += 1
                confidence += 0.2
                evidence['suspicious_user_agent'] = user_agent
                break
        
        # Check for missing common headers
        common_headers = ['Accept', 'Accept-Language', 'Accept-Encoding']
        missing_headers = [h for h in common_headers if h not in request.headers]
        
        if len(missing_headers) >= 2:
            bot_indicators += 1
            confidence += 0.3
            evidence['missing_headers'] = missing_headers
        
        # Check request patterns
        pattern_key = f"bot:pattern:{client_ip}"
        pattern_data = await self.redis.get(pattern_key)
        
        if pattern_data:
            pattern_similarity = self._calculate_pattern_similarity(pattern_data, str(request.url.path))
            if pattern_similarity > self.detection_thresholds["request_pattern_similarity"]:
                bot_indicators += 1
                confidence += 0.4
                evidence['pattern_similarity'] = pattern_similarity
        
        # Store request pattern
        await self.redis.setex(pattern_key, 3600, str(request.url.path))
        
        if bot_indicators >= 2 and confidence >= 0.6:
            return ThreatIndicator(
                indicator_type=ThreatType.BOT_TRAFFIC,
                source_ip=client_ip,
                threat_level=ThreatLevel.MEDIUM,
                confidence_score=min(confidence, 1.0),
                detection_time=datetime.utcnow(),
                description=f"Bot traffic detected with {bot_indicators} indicators",
                evidence=evidence,
                user_agent=user_agent,
                endpoint=str(request.url.path)
            )
        
        return None
    
    async def _check_payload_anomalies(self, request: Request) -> Optional[ThreatIndicator]:
        """Check for malicious payload patterns."""
        # Check for SQL injection patterns
        sql_patterns = [
            r"union\s+select", r"drop\s+table", r"delete\s+from",
            r"insert\s+into", r"update\s+.*set", r"exec\s*\(",
            r"'.*or.*'.*=.*'", r"'.*and.*'.*=.*'"
        ]
        
        # Check query parameters and body
        query_string = str(request.url.query).lower()
        
        for pattern in sql_patterns:
            if re.search(pattern, query_string, re.IGNORECASE):
                return ThreatIndicator(
                    indicator_type=ThreatType.SQL_INJECTION,
                    source_ip=self._get_client_ip(request),
                    threat_level=ThreatLevel.HIGH,
                    confidence_score=0.9,
                    detection_time=datetime.utcnow(),
                    description="SQL injection attempt detected",
                    evidence={
                        "malicious_pattern": pattern,
                        "query_string": query_string[:200]  # Truncate for logging
                    },
                    endpoint=str(request.url.path)
                )
        
        # Check for XSS patterns
        xss_patterns = [
            r"<script", r"javascript:", r"onerror=", r"onload=",
            r"eval\s*\(", r"alert\s*\(", r"document\.cookie"
        ]
        
        for pattern in xss_patterns:
            if re.search(pattern, query_string, re.IGNORECASE):
                return ThreatIndicator(
                    indicator_type=ThreatType.XSS,
                    source_ip=self._get_client_ip(request),
                    threat_level=ThreatLevel.HIGH,
                    confidence_score=0.85,
                    detection_time=datetime.utcnow(),
                    description="XSS attack attempt detected",
                    evidence={
                        "malicious_pattern": pattern,
                        "query_string": query_string[:200]
                    },
                    endpoint=str(request.url.path)
                )
        
        return None
    
    async def _check_geographic_anomalies(self, client_ip: str, request: Request) -> Optional[ThreatIndicator]:
        """Check for geographic anomalies."""
        if not self.geoip_db:
            return None
        
        try:
            # Get current location
            response = self.geoip_db.city(client_ip)
            current_country = response.country.iso_code
            current_city = response.city.name
            
            # Check against previous locations for this user/session
            if self.redis:
                location_key = f"geo:location:{client_ip}"
                previous_location = await self.redis.get(location_key)
                
                if previous_location:
                    prev_data = json.loads(previous_location)
                    prev_country = prev_data.get("country")
                    
                    # Check for suspicious country changes
                    if prev_country and prev_country != current_country:
                        # Calculate time since last location
                        last_seen = datetime.fromisoformat(prev_data["timestamp"])
                        time_diff = datetime.utcnow() - last_seen
                        
                        # Flag impossible travel (less than 1 hour between countries)
                        if time_diff.total_seconds() < 3600:
                            return ThreatIndicator(
                                indicator_type=ThreatType.GEO_ANOMALY,
                                source_ip=client_ip,
                                threat_level=ThreatLevel.MEDIUM,
                                confidence_score=0.7,
                                detection_time=datetime.utcnow(),
                                description=f"Impossible travel detected: {prev_country} to {current_country}",
                                evidence={
                                    "previous_country": prev_country,
                                    "current_country": current_country,
                                    "time_difference_minutes": time_diff.total_seconds() / 60
                                },
                                geo_location={
                                    "country": current_country,
                                    "city": current_city
                                }
                            )
                
                # Store current location
                location_data = {
                    "country": current_country,
                    "city": current_city,
                    "timestamp": datetime.utcnow().isoformat()
                }
                await self.redis.setex(location_key, 86400, json.dumps(location_data))
        
        except geoip2.errors.AddressNotFoundError:
            # IP not in database, possibly private or invalid
            pass
        except Exception as e:
            self.logger.error(f"GeoIP lookup failed: {e}")
        
        return None
    
    async def _check_known_threats(self, client_ip: str, user_agent: str) -> Optional[ThreatIndicator]:
        """Check against known threat intelligence."""
        # Check malicious IP list
        if client_ip in self.known_threats["malicious_ips"]:
            return ThreatIndicator(
                indicator_type=ThreatType.SUSPICIOUS_BEHAVIOR,
                source_ip=client_ip,
                threat_level=ThreatLevel.HIGH,
                confidence_score=0.9,
                detection_time=datetime.utcnow(),
                description="Request from known malicious IP address",
                evidence={"threat_list": "malicious_ips"},
                user_agent=user_agent
            )
        
        # Check malicious user agents
        if user_agent in self.known_threats["malicious_user_agents"]:
            return ThreatIndicator(
                indicator_type=ThreatType.SUSPICIOUS_BEHAVIOR,
                source_ip=client_ip,
                threat_level=ThreatLevel.MEDIUM,
                confidence_score=0.8,
                detection_time=datetime.utcnow(),
                description="Request from known malicious user agent",
                evidence={"threat_list": "malicious_user_agents"},
                user_agent=user_agent
            )
        
        return None
    
    async def execute_security_action(self, threat: ThreatIndicator) -> SecurityAction:
        """
        Execute appropriate security action based on threat.
        
        Args:
            threat: Detected threat indicator
            
        Returns:
            Security action taken
        """
        # Determine action based on threat level and type
        action_type = self._determine_action(threat)
        duration = self._calculate_action_duration(threat)
        
        action = SecurityAction(
            action_type=action_type,
            target_ip=threat.source_ip,
            duration_seconds=duration,
            reason=threat.description,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(seconds=duration),
            metadata={
                "threat_type": threat.indicator_type.value,
                "threat_level": threat.threat_level.value,
                "confidence_score": threat.confidence_score,
                "evidence": threat.evidence
            }
        )
        
        # Store action in Redis and memory
        if self.redis:
            action_key = f"security_action:{threat.source_ip}"
            action_data = {
                "action_type": action.action_type.value,
                "target_ip": action.target_ip,
                "duration_seconds": action.duration_seconds,
                "reason": action.reason,
                "created_at": action.created_at.isoformat(),
                "expires_at": action.expires_at.isoformat(),
                "metadata": action.metadata
            }
            await self.redis.setex(action_key, duration, json.dumps(action_data))
        
        self.security_actions[threat.source_ip] = action
        
        # Log security action
        self.logger.warning(
            "Security action executed",
            action_type=action.action_type.value,
            target_ip=action.target_ip,
            threat_type=threat.indicator_type.value,
            threat_level=threat.threat_level.value,
            duration=duration
        )
        
        return action
    
    async def is_blocked(self, client_ip: str) -> Optional[SecurityAction]:
        """Check if IP is currently blocked."""
        # Check memory first
        if client_ip in self.security_actions:
            action = self.security_actions[client_ip]
            if datetime.utcnow() < action.expires_at:
                return action
            else:
                # Expired, remove from memory
                del self.security_actions[client_ip]
        
        # Check Redis
        if self.redis:
            action_key = f"security_action:{client_ip}"
            action_data = await self.redis.get(action_key)
            
            if action_data:
                data = json.loads(action_data)
                return SecurityAction(
                    action_type=ActionType(data["action_type"]),
                    target_ip=data["target_ip"],
                    duration_seconds=data["duration_seconds"],
                    reason=data["reason"],
                    created_at=datetime.fromisoformat(data["created_at"]),
                    expires_at=datetime.fromisoformat(data["expires_at"]),
                    metadata=data["metadata"]
                )
        
        return None
    
    def _determine_action(self, threat: ThreatIndicator) -> ActionType:
        """Determine appropriate action for threat."""
        if threat.threat_level == ThreatLevel.CRITICAL:
            return ActionType.BLOCK
        elif threat.threat_level == ThreatLevel.HIGH:
            if threat.indicator_type in [ThreatType.DDoS, ThreatType.BRUTE_FORCE]:
                return ActionType.BLOCK
            else:
                return ActionType.RATE_LIMIT
        elif threat.threat_level == ThreatLevel.MEDIUM:
            if threat.indicator_type == ThreatType.BOT_TRAFFIC:
                return ActionType.CHALLENGE
            else:
                return ActionType.RATE_LIMIT
        else:  # LOW
            return ActionType.MONITOR
    
    def _calculate_action_duration(self, threat: ThreatIndicator) -> int:
        """Calculate duration for security action."""
        base_durations = {
            ThreatLevel.CRITICAL: 3600,  # 1 hour
            ThreatLevel.HIGH: 1800,      # 30 minutes
            ThreatLevel.MEDIUM: 900,     # 15 minutes
            ThreatLevel.LOW: 300         # 5 minutes
        }
        
        base_duration = base_durations[threat.threat_level]
        
        # Adjust based on threat type
        if threat.indicator_type == ThreatType.DDoS:
            base_duration *= 2  # DDoS gets longer blocks
        elif threat.indicator_type == ThreatType.BOT_TRAFFIC:
            base_duration //= 2  # Bots get shorter challenges
        
        return base_duration
    
    def _threat_severity_score(self, threat: ThreatIndicator) -> float:
        """Calculate numerical severity score for threat comparison."""
        level_scores = {
            ThreatLevel.CRITICAL: 4.0,
            ThreatLevel.HIGH: 3.0,
            ThreatLevel.MEDIUM: 2.0,
            ThreatLevel.LOW: 1.0
        }
        
        return level_scores[threat.threat_level] * threat.confidence_score
    
    def _calculate_pattern_similarity(self, pattern1: str, pattern2: str) -> float:
        """Calculate similarity between request patterns."""
        # Simple similarity calculation (can be enhanced with ML)
        if pattern1 == pattern2:
            return 1.0
        
        # Check for similar paths
        path1_parts = pattern1.split('/')
        path2_parts = pattern2.split('/')
        
        if len(path1_parts) != len(path2_parts):
            return 0.0
        
        matches = sum(1 for p1, p2 in zip(path1_parts, path2_parts) if p1 == p2)
        return matches / len(path1_parts)
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        if request.client:
            return request.client.host
        
        return "unknown"
    
    async def update_threat_intelligence(self, malicious_ips: Set[str] = None, malicious_user_agents: Set[str] = None):
        """Update threat intelligence data."""
        if malicious_ips:
            self.known_threats["malicious_ips"].update(malicious_ips)
        
        if malicious_user_agents:
            self.known_threats["malicious_user_agents"].update(malicious_user_agents)
        
        self.logger.info("Threat intelligence updated")


# Global threat intelligence instance
_threat_intelligence: Optional[ThreatIntelligence] = None


def get_threat_intelligence() -> ThreatIntelligence:
    """Get or create global threat intelligence instance."""
    global _threat_intelligence
    
    if _threat_intelligence is None:
        from ...core.cache.redis_client import get_redis_client
        redis_client = get_redis_client()
        _threat_intelligence = ThreatIntelligence(redis_client)
    
    return _threat_intelligence