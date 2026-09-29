"""Schemas for the cross-tenant /platform API (platform operators only)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

# Lowercase letters, digits and hyphens; 2-50 chars; can't start or end
# with a hyphen. This is what people type into the login form.
SLUG_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,48}[a-z0-9])$"

RegistrationMode = Literal["open", "invite_only"]


class TenantOverview(BaseModel):
    """One institution as the platform operator sees it: who they are,
    what they pay for, how big they are — never what their students wrote."""
    id: UUID
    name: str
    slug: str
    is_active: bool
    registration_mode: str
    registered_at: datetime
    user_count: int
    project_count: int
    admin_emails: list[str]
    plan_slug: str | None
    plan_name: str | None
    plan_interval: str | None
    subscription_status: str | None
    subscription_started_at: datetime | None
    current_period_end: datetime | None


class TenantCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., pattern=SLUG_PATTERN)
    admin_email: EmailStr
    admin_full_name: str = Field(..., min_length=2, max_length=255)
    admin_password: str = Field(..., min_length=8, max_length=128)
    plan_slug: str = "free"
    # New institutions default to invite-only: see Tenant.registration_mode.
    registration_mode: RegistrationMode = "invite_only"


class TenantUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=255)
    registration_mode: RegistrationMode | None = None


class PlanChange(BaseModel):
    plan_slug: str
    note: str | None = Field(None, max_length=500)


class PlatformUserRead(BaseModel):
    """A user in some tenant, for support — roles and status, not content."""
    id: UUID
    email: str
    full_name: str
    role: str
    skill_tier: str
    is_active: bool
    is_platform_admin: bool
    registered_at: datetime


class ResetLinkResponse(BaseModel):
    """No email provider is wired in yet, so the operator relays this link
    to the person themselves. It is single-use and short-lived."""
    reset_link: str
    expires_in_minutes: int
