"""Pydantic schemas for authentication, registration, and token responses."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import EmailStrNorm, NonEmptyStr, ORMBaseSchema


class UserRegister(BaseModel):
    """Payload for registering a new user account."""

    full_name: NonEmptyStr = Field(..., max_length=100)
    email: EmailStrNorm = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def _reject_blank_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        return value


class UserLogin(BaseModel):
    """Payload for authenticating with email and password."""

    email: EmailStrNorm = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(ORMBaseSchema):
    """Safe user profile returned by API responses (excludes password hashes)."""

    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    """JWT access token response returned upon successful login."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
