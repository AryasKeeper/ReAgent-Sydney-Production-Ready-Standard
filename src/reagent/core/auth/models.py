"""Authentication data models for ReAgent Sydney."""

from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class UserRole(str, Enum):
    """User roles for role-based access control."""
    ADMIN = "admin"
    AGENT = "agent"
    ANALYST = "analyst"
    VIEWER = "viewer"
    API_CLIENT = "api_client"


class User(Base):
    """User model for authentication."""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    role = Column(SQLEnum(UserRole), default=UserRole.VIEWER, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_login = Column(DateTime, nullable=True)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    api_key = Column(String, nullable=True, unique=True)
    api_key_expires = Column(DateTime, nullable=True)


# Pydantic models for API serialization
class UserBase(BaseModel):
    """Base user model."""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50, regex="^[a-zA-Z0-9_-]+$")
    full_name: Optional[str] = Field(None, max_length=100)
    role: UserRole = UserRole.VIEWER


class UserCreate(UserBase):
    """User creation model."""
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)
    
    def validate_passwords_match(self):
        """Validate that passwords match."""
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class UserLogin(BaseModel):
    """User login model."""
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class UserUpdate(BaseModel):
    """User update model."""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, max_length=100)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """User response model (excludes sensitive data)."""
    id: int
    is_active: bool
    is_verified: bool
    created_at: datetime
    last_login: Optional[datetime]
    
    class Config:
        from_attributes = True


class TokenData(BaseModel):
    """Token payload data."""
    username: Optional[str] = None
    user_id: Optional[str] = None  # Changed to str for UUID support
    tenant_id: Optional[str] = None
    client_id: Optional[str] = None
    role: Optional[UserRole] = None
    scopes: List[str] = []
    token_type: Optional[str] = None


class Token(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: Optional[str] = None
    scope: Optional[str] = None
    id_token: Optional[str] = None


class APIKeyCreate(BaseModel):
    """API key creation model."""
    name: str = Field(..., min_length=1, max_length=100)
    expires_days: Optional[int] = Field(default=365, ge=1, le=3650)  # 1 day to 10 years
    scopes: List[str] = []


class APIKeyResponse(BaseModel):
    """API key response model."""
    name: str
    key: str
    expires_at: Optional[datetime]
    created_at: datetime
    scopes: List[str]


# OAuth2 Models
class OAuth2ClientCreate(BaseModel):
    """OAuth2 client creation model."""
    client_name: str = Field(..., min_length=3, max_length=100)
    tenant_id: str = Field(..., min_length=36, max_length=36)  # UUID
    redirect_uris: List[str] = Field(..., min_items=1)
    scopes: List[str] = Field(default_factory=list)
    grant_types: List[str] = Field(default=["authorization_code", "refresh_token"])
    is_public: bool = Field(default=False)


class OAuth2ClientResponse(BaseModel):
    """OAuth2 client response model."""
    client_id: str
    client_name: str
    tenant_id: str
    redirect_uris: List[str]
    scopes: List[str]
    grant_types: List[str]
    is_public: bool
    is_active: bool
    created_at: datetime
    client_secret: Optional[str] = None  # Only included on creation


class OAuth2AuthorizeRequest(BaseModel):
    """OAuth2 authorization request model."""
    response_type: str = Field(..., regex="^code$")  # Only support authorization code flow
    client_id: str = Field(..., min_length=1)
    redirect_uri: str = Field(..., min_length=1)
    scope: Optional[str] = None
    state: Optional[str] = None
    code_challenge: Optional[str] = None  # PKCE
    code_challenge_method: Optional[str] = Field(None, regex="^(S256|plain)$")


class OAuth2TokenRequest(BaseModel):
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


class OAuth2TokenResponse(BaseModel):
    """OAuth2 token response model."""
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    refresh_token: Optional[str] = None
    scope: Optional[str] = None
    id_token: Optional[str] = None


class OAuth2ErrorResponse(BaseModel):
    """OAuth2 error response model."""
    error: str
    error_description: Optional[str] = None
    error_uri: Optional[str] = None
    state: Optional[str] = None