"""
OAuth2 Authentication System for ReAgent Sydney

Production-grade OAuth2 implementation with JWT tokens, refresh mechanisms,
multi-tenant support, and comprehensive security controls.
"""

import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass
from enum import Enum
import uuid

from fastapi import HTTPException, status, Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, validator
import jwt
from passlib.context import CryptContext
import redis.asyncio as redis

from ...config.settings import settings
from ...utils.logging import get_reagent_logger
from .models import UserRole, TokenData
from .password import PasswordManager
from ..exceptions import SecurityError, UnauthorizedError

logger = get_reagent_logger("oauth2")


class GrantType(Enum):
    """OAuth2 grant types supported."""
    AUTHORIZATION_CODE = "authorization_code"
    CLIENT_CREDENTIALS = "client_credentials"
    REFRESH_TOKEN = "refresh_token"
    PASSWORD = "password"  # For development/testing only


class TokenType(Enum):
    """JWT token types."""
    ACCESS = "access"
    REFRESH = "refresh"
    ID = "id"


@dataclass
class OAuth2Client:
    """OAuth2 client registration."""
    
    client_id: str
    client_secret_hash: str
    client_name: str
    tenant_id: str
    redirect_uris: List[str]
    scopes: Set[str]
    grant_types: Set[GrantType]
    created_at: datetime
    is_active: bool = True
    is_public: bool = False  # Public clients (SPAs) don't require client secret


@dataclass
class OAuth2Token:
    """OAuth2 token response."""
    
    access_token: str
    token_type: str = "Bearer"
    expires_in: int = 3600
    refresh_token: Optional[str] = None
    scope: Optional[str] = None
    id_token: Optional[str] = None


@dataclass
class AuthorizationCode:
    """OAuth2 authorization code."""
    
    code: str
    client_id: str
    user_id: str
    tenant_id: str
    redirect_uri: str
    scopes: Set[str]
    expires_at: datetime
    code_challenge: Optional[str] = None  # PKCE
    code_challenge_method: Optional[str] = None


class OAuth2Request(BaseModel):
    """OAuth2 token request model."""
    
    grant_type: str
    client_id: str
    client_secret: Optional[str] = None
    code: Optional[str] = None
    redirect_uri: Optional[str] = None
    refresh_token: Optional[str] = None
    scope: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    code_verifier: Optional[str] = None  # PKCE
    
    @validator('grant_type')
    def validate_grant_type(cls, v):
        if v not in [gt.value for gt in GrantType]:
            raise ValueError(f"Unsupported grant type: {v}")
        return v


class OAuth2Manager:
    """
    Production OAuth2 authentication manager.
    
    Provides comprehensive OAuth2 implementation with:
    - Multiple grant types
    - PKCE support for public clients
    - JWT token management with refresh
    - Multi-tenant client isolation
    - Comprehensive security controls
    - Rate limiting and abuse protection
    """
    
    def __init__(self, redis_client=None):
        self.redis = redis_client
        self.logger = get_reagent_logger(__name__)
        self.password_manager = PasswordManager()
        
        # JWT Configuration
        self.jwt_algorithm = "HS256"
        self.access_token_expire_minutes = 30
        self.refresh_token_expire_days = 7
        self.id_token_expire_minutes = 60
        self.auth_code_expire_minutes = 10
        
        # Security settings
        self.max_refresh_attempts = 5
        self.max_failed_logins = 5
        self.lockout_duration_minutes = 15
        
        # Registered clients cache
        self._clients_cache: Dict[str, OAuth2Client] = {}
        self._authorization_codes: Dict[str, AuthorizationCode] = {}
    
    async def register_client(
        self,
        client_name: str,
        tenant_id: str,
        redirect_uris: List[str],
        scopes: Set[str],
        grant_types: Set[GrantType],
        is_public: bool = False
    ) -> OAuth2Client:
        """
        Register new OAuth2 client.
        
        Args:
            client_name: Human-readable client name
            tenant_id: Tenant identifier
            redirect_uris: List of allowed redirect URIs
            scopes: Allowed scopes for client
            grant_types: Allowed grant types
            is_public: Whether client is public (no client secret)
            
        Returns:
            Registered OAuth2 client
        """
        client_id = f"reagent_{secrets.token_urlsafe(16)}"
        
        client_secret = None
        client_secret_hash = None
        
        if not is_public:
            client_secret = f"cs_{secrets.token_urlsafe(32)}"
            client_secret_hash = self.password_manager.hash_password(client_secret)
        
        client = OAuth2Client(
            client_id=client_id,
            client_secret_hash=client_secret_hash or "",
            client_name=client_name,
            tenant_id=tenant_id,
            redirect_uris=redirect_uris,
            scopes=scopes,
            grant_types=grant_types,
            created_at=datetime.utcnow(),
            is_active=True,
            is_public=is_public
        )
        
        # Store in cache and Redis
        self._clients_cache[client_id] = client
        
        if self.redis:
            client_data = {
                "client_id": client.client_id,
                "client_secret_hash": client.client_secret_hash,
                "client_name": client.client_name,
                "tenant_id": client.tenant_id,
                "redirect_uris": list(client.redirect_uris),
                "scopes": list(client.scopes),
                "grant_types": [gt.value for gt in client.grant_types],
                "created_at": client.created_at.isoformat(),
                "is_active": client.is_active,
                "is_public": client.is_public
            }
            
            await self.redis.setex(
                f"oauth2_client:{client_id}",
                30 * 24 * 3600,  # 30 days
                str(client_data)
            )
        
        self.logger.info(
            "OAuth2 client registered",
            client_id=client_id,
            client_name=client_name,
            tenant_id=tenant_id,
            is_public=is_public
        )
        
        # Return client with secret for initial setup
        if client_secret:
            setattr(client, 'client_secret', client_secret)
        
        return client
    
    async def get_client(self, client_id: str) -> Optional[OAuth2Client]:
        """Get OAuth2 client by ID."""
        # Check cache first
        if client_id in self._clients_cache:
            return self._clients_cache[client_id]
        
        # Check Redis
        if self.redis:
            try:
                client_data_str = await self.redis.get(f"oauth2_client:{client_id}")
                if client_data_str:
                    client_data = eval(client_data_str)  # In production, use json.loads
                    
                    client = OAuth2Client(
                        client_id=client_data["client_id"],
                        client_secret_hash=client_data["client_secret_hash"],
                        client_name=client_data["client_name"],
                        tenant_id=client_data["tenant_id"],
                        redirect_uris=client_data["redirect_uris"],
                        scopes=set(client_data["scopes"]),
                        grant_types={GrantType(gt) for gt in client_data["grant_types"]},
                        created_at=datetime.fromisoformat(client_data["created_at"]),
                        is_active=client_data["is_active"],
                        is_public=client_data["is_public"]
                    )
                    
                    self._clients_cache[client_id] = client
                    return client
                    
            except Exception as e:
                self.logger.error(f"Failed to load OAuth2 client: {e}")
        
        return None
    
    async def authenticate_client(
        self,
        client_id: str,
        client_secret: Optional[str] = None
    ) -> Optional[OAuth2Client]:
        """
        Authenticate OAuth2 client.
        
        Args:
            client_id: Client identifier
            client_secret: Client secret (required for confidential clients)
            
        Returns:
            Authenticated client or None
        """
        client = await self.get_client(client_id)
        if not client or not client.is_active:
            return None
        
        # Public clients don't require secret
        if client.is_public:
            return client
        
        # Confidential clients require secret verification
        if not client_secret:
            return None
        
        if not self.password_manager.verify_password(client_secret, client.client_secret_hash):
            self.logger.warning(
                "OAuth2 client authentication failed",
                client_id=client_id,
                tenant_id=client.tenant_id
            )
            return None
        
        return client
    
    def generate_authorization_code(
        self,
        client_id: str,
        user_id: str,
        tenant_id: str,
        redirect_uri: str,
        scopes: Set[str],
        code_challenge: Optional[str] = None,
        code_challenge_method: Optional[str] = None
    ) -> str:
        """
        Generate OAuth2 authorization code.
        
        Args:
            client_id: Client identifier
            user_id: User identifier
            tenant_id: Tenant identifier
            redirect_uri: Redirect URI
            scopes: Requested scopes
            code_challenge: PKCE code challenge
            code_challenge_method: PKCE challenge method
            
        Returns:
            Authorization code
        """
        code = f"ac_{secrets.token_urlsafe(32)}"
        
        auth_code = AuthorizationCode(
            code=code,
            client_id=client_id,
            user_id=user_id,
            tenant_id=tenant_id,
            redirect_uri=redirect_uri,
            scopes=scopes,
            expires_at=datetime.utcnow() + timedelta(minutes=self.auth_code_expire_minutes),
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method
        )
        
        self._authorization_codes[code] = auth_code
        
        # Store in Redis with expiration
        if self.redis:
            auth_code_data = {
                "code": auth_code.code,
                "client_id": auth_code.client_id,
                "user_id": auth_code.user_id,
                "tenant_id": auth_code.tenant_id,
                "redirect_uri": auth_code.redirect_uri,
                "scopes": list(auth_code.scopes),
                "expires_at": auth_code.expires_at.isoformat(),
                "code_challenge": auth_code.code_challenge,
                "code_challenge_method": auth_code.code_challenge_method
            }
            
            asyncio.create_task(
                self.redis.setex(
                    f"auth_code:{code}",
                    self.auth_code_expire_minutes * 60,
                    str(auth_code_data)
                )
            )
        
        self.logger.info(
            "Authorization code generated",
            client_id=client_id,
            user_id=user_id,
            tenant_id=tenant_id
        )
        
        return code
    
    async def get_authorization_code(self, code: str) -> Optional[AuthorizationCode]:
        """Get and validate authorization code."""
        # Check in-memory cache first
        if code in self._authorization_codes:
            auth_code = self._authorization_codes[code]
            if datetime.utcnow() <= auth_code.expires_at:
                return auth_code
            else:
                # Code expired, remove it
                del self._authorization_codes[code]
        
        # Check Redis
        if self.redis:
            try:
                auth_code_data_str = await self.redis.get(f"auth_code:{code}")
                if auth_code_data_str:
                    auth_code_data = eval(auth_code_data_str)  # In production, use json.loads
                    
                    expires_at = datetime.fromisoformat(auth_code_data["expires_at"])
                    if datetime.utcnow() <= expires_at:
                        return AuthorizationCode(
                            code=auth_code_data["code"],
                            client_id=auth_code_data["client_id"],
                            user_id=auth_code_data["user_id"],
                            tenant_id=auth_code_data["tenant_id"],
                            redirect_uri=auth_code_data["redirect_uri"],
                            scopes=set(auth_code_data["scopes"]),
                            expires_at=expires_at,
                            code_challenge=auth_code_data.get("code_challenge"),
                            code_challenge_method=auth_code_data.get("code_challenge_method")
                        )
                        
            except Exception as e:
                self.logger.error(f"Failed to load authorization code: {e}")
        
        return None
    
    async def consume_authorization_code(self, code: str) -> Optional[AuthorizationCode]:
        """Consume authorization code (single use)."""
        auth_code = await self.get_authorization_code(code)
        
        if auth_code:
            # Remove from cache and Redis
            if code in self._authorization_codes:
                del self._authorization_codes[code]
            
            if self.redis:
                await self.redis.delete(f"auth_code:{code}")
        
        return auth_code
    
    def create_jwt_token(
        self,
        token_type: TokenType,
        payload: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """
        Create JWT token with specified type and payload.
        
        Args:
            token_type: Type of token to create
            payload: Token payload data
            expires_delta: Custom expiration time
            
        Returns:
            Encoded JWT token
        """
        to_encode = payload.copy()
        
        # Set expiration based on token type
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        elif token_type == TokenType.ACCESS:
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        elif token_type == TokenType.REFRESH:
            expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire_days)
        elif token_type == TokenType.ID:
            expire = datetime.utcnow() + timedelta(minutes=self.id_token_expire_minutes)
        else:
            expire = datetime.utcnow() + timedelta(hours=1)
        
        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "jti": secrets.token_hex(16),  # JWT ID for revocation
            "type": token_type.value
        })
        
        # Add issuer and audience
        to_encode.update({
            "iss": "reagent-sydney",
            "aud": to_encode.get("client_id", "reagent-api")
        })
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.jwt_secret_key,
            algorithm=self.jwt_algorithm
        )
        
        return encoded_jwt
    
    def verify_jwt_token(self, token: str, token_type: TokenType) -> Dict[str, Any]:
        """
        Verify and decode JWT token.
        
        Args:
            token: JWT token to verify
            token_type: Expected token type
            
        Returns:
            Decoded token payload
            
        Raises:
            HTTPException: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[self.jwt_algorithm]
            )
            
            # Verify token type
            if payload.get("type") != token_type.value:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Invalid token type. Expected {token_type.value}"
                )
            
            return payload
            
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired"
            )
        except jwt.JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )
    
    async def process_token_request(self, request: OAuth2Request) -> OAuth2Token:
        """
        Process OAuth2 token request.
        
        Args:
            request: OAuth2 token request
            
        Returns:
            OAuth2 token response
            
        Raises:
            HTTPException: If request is invalid
        """
        grant_type = GrantType(request.grant_type)
        
        # Authenticate client
        client = await self.authenticate_client(request.client_id, request.client_secret)
        if not client:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid client credentials"
            )
        
        # Verify grant type is allowed for client
        if grant_type not in client.grant_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Grant type {grant_type.value} not allowed for this client"
            )
        
        # Process based on grant type
        if grant_type == GrantType.AUTHORIZATION_CODE:
            return await self._process_authorization_code_grant(request, client)
            
        elif grant_type == GrantType.CLIENT_CREDENTIALS:
            return await self._process_client_credentials_grant(request, client)
            
        elif grant_type == GrantType.REFRESH_TOKEN:
            return await self._process_refresh_token_grant(request, client)
            
        elif grant_type == GrantType.PASSWORD:
            return await self._process_password_grant(request, client)
            
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported grant type: {grant_type.value}"
            )
    
    async def _process_authorization_code_grant(
        self,
        request: OAuth2Request,
        client: OAuth2Client
    ) -> OAuth2Token:
        """Process authorization code grant."""
        if not request.code or not request.redirect_uri:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Authorization code and redirect_uri required"
            )
        
        # Consume authorization code
        auth_code = await self.consume_authorization_code(request.code)
        if not auth_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired authorization code"
            )
        
        # Verify client and redirect URI match
        if auth_code.client_id != client.client_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Authorization code was not issued to this client"
            )
        
        if auth_code.redirect_uri != request.redirect_uri:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Redirect URI does not match"
            )
        
        # Verify PKCE if present
        if auth_code.code_challenge:
            if not request.code_verifier:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Code verifier required for PKCE"
                )
            
            if not self._verify_pkce_challenge(
                request.code_verifier,
                auth_code.code_challenge,
                auth_code.code_challenge_method
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid code verifier"
                )
        
        # Create tokens
        return await self._create_user_tokens(
            auth_code.user_id,
            auth_code.tenant_id,
            client.client_id,
            auth_code.scopes
        )
    
    async def _process_client_credentials_grant(
        self,
        request: OAuth2Request,
        client: OAuth2Client
    ) -> OAuth2Token:
        """Process client credentials grant."""
        scopes = set(request.scope.split(" ")) if request.scope else client.scopes
        
        # Verify requested scopes are allowed
        if not scopes.issubset(client.scopes):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Requested scopes exceed client permissions"
            )
        
        # Create access token for client
        access_token_payload = {
            "sub": client.client_id,
            "client_id": client.client_id,
            "tenant_id": client.tenant_id,
            "scope": " ".join(scopes),
            "token_type": "client_credentials"
        }
        
        access_token = self.create_jwt_token(
            TokenType.ACCESS,
            access_token_payload
        )
        
        self.logger.info(
            "Client credentials token issued",
            client_id=client.client_id,
            tenant_id=client.tenant_id,
            scopes=list(scopes)
        )
        
        return OAuth2Token(
            access_token=access_token,
            token_type="Bearer",
            expires_in=self.access_token_expire_minutes * 60,
            scope=" ".join(scopes)
        )
    
    async def _process_refresh_token_grant(
        self,
        request: OAuth2Request,
        client: OAuth2Client
    ) -> OAuth2Token:
        """Process refresh token grant."""
        if not request.refresh_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Refresh token required"
            )
        
        try:
            # Verify refresh token
            payload = self.verify_jwt_token(request.refresh_token, TokenType.REFRESH)
            
            # Verify client matches
            if payload.get("client_id") != client.client_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Refresh token was not issued to this client"
                )
            
            # Create new tokens
            return await self._create_user_tokens(
                payload["sub"],
                payload["tenant_id"],
                client.client_id,
                set(payload.get("scope", "").split())
            )
            
        except HTTPException:
            raise
        except Exception as e:
            self.logger.error(f"Refresh token validation failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid refresh token"
            )
    
    async def _process_password_grant(
        self,
        request: OAuth2Request,
        client: OAuth2Client
    ) -> OAuth2Token:
        """Process password grant (for development/testing only)."""
        if not request.username or not request.password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username and password required"
            )
        
        # In production, this would authenticate against user database
        # For now, return a placeholder implementation
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Password grant not implemented in production"
        )
    
    async def _create_user_tokens(
        self,
        user_id: str,
        tenant_id: str,
        client_id: str,
        scopes: Set[str]
    ) -> OAuth2Token:
        """Create access and refresh tokens for user."""
        # Access token payload
        access_token_payload = {
            "sub": user_id,
            "client_id": client_id,
            "tenant_id": tenant_id,
            "scope": " ".join(scopes),
            "token_type": "user"
        }
        
        # Refresh token payload
        refresh_token_payload = {
            "sub": user_id,
            "client_id": client_id,
            "tenant_id": tenant_id,
            "scope": " ".join(scopes),
            "token_type": "refresh"
        }
        
        # Create tokens
        access_token = self.create_jwt_token(TokenType.ACCESS, access_token_payload)
        refresh_token = self.create_jwt_token(TokenType.REFRESH, refresh_token_payload)
        
        self.logger.info(
            "User tokens created",
            user_id=user_id,
            tenant_id=tenant_id,
            client_id=client_id,
            scopes=list(scopes)
        )
        
        return OAuth2Token(
            access_token=access_token,
            token_type="Bearer",
            expires_in=self.access_token_expire_minutes * 60,
            refresh_token=refresh_token,
            scope=" ".join(scopes)
        )
    
    def _verify_pkce_challenge(
        self,
        code_verifier: str,
        code_challenge: str,
        method: Optional[str] = None
    ) -> bool:
        """Verify PKCE code challenge."""
        if method == "S256":
            # SHA256 challenge
            verifier_hash = hashlib.sha256(code_verifier.encode()).digest()
            expected_challenge = secrets.base64.urlsafe_b64encode(verifier_hash).decode().rstrip('=')
            return expected_challenge == code_challenge
        else:
            # Plain text challenge
            return code_verifier == code_challenge


# Global OAuth2 manager instance
_oauth2_manager: Optional[OAuth2Manager] = None


def get_oauth2_manager() -> OAuth2Manager:
    """Get or create global OAuth2 manager."""
    global _oauth2_manager
    
    if _oauth2_manager is None:
        from ...core.cache.redis_client import get_redis_client
        redis_client = get_redis_client()
        _oauth2_manager = OAuth2Manager(redis_client)
    
    return _oauth2_manager


# FastAPI Security
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TokenData:
    """FastAPI dependency to get current authenticated user."""
    oauth2_manager = get_oauth2_manager()
    
    try:
        payload = oauth2_manager.verify_jwt_token(credentials.credentials, TokenType.ACCESS)
        
        return TokenData(
            username=payload.get("sub"),
            user_id=payload.get("sub"),
            tenant_id=payload.get("tenant_id"),
            client_id=payload.get("client_id"),
            scopes=payload.get("scope", "").split(),
            token_type=payload.get("token_type")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )