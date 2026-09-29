"""Schemas for /admin/users — an institution's admin managing its own people."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class AdminUserRead(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    skill_tier: str
    is_active: bool
    registered_at: datetime


class AdminUserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    role: str = "student"
    skill_tier: str = "beginner"
    # Set by the admin and shared with the person; there is no email
    # provider yet to send an invite. They can change it via
    # "Forgot password", or the admin can issue a reset link instead.
    password: str = Field(..., min_length=8, max_length=128)


class AdminUserUpdate(BaseModel):
    role: str | None = None
    skill_tier: str | None = None
    is_active: bool | None = None
    # Correcting a person's details (a misspelt name, a mistyped school email).
    full_name: str | None = Field(None, min_length=2, max_length=255)
    email: EmailStr | None = None


class TenantSettingsRead(BaseModel):
    name: str
    slug: str
    registration_mode: str


class TenantSettingsUpdate(BaseModel):
    registration_mode: str | None = None
