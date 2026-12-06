"""Pydantic schemas for authentication and user settings."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    organization: Optional[str] = Field(default="", max_length=160)

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserSettingsUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    organization: Optional[str] = Field(default=None, max_length=160)
    chunk_size: Optional[int] = Field(default=None, ge=200, le=3000)
    chunk_overlap: Optional[int] = Field(default=None, ge=0, le=600)
    top_k: Optional[int] = Field(default=None, ge=1, le=15)
    similarity_threshold: Optional[float] = Field(default=None, ge=0.0, le=0.95)


class UserResponse(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    organization: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    similarity_threshold: float
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
