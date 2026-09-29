from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    tenant_slug: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="student")
    skill_tier: str = Field(default="beginner")
    # Must be true: ticking the Terms/Privacy box is recorded against the
    # account (which version, and when). Defaults to false so an API client
    # that forgets it is refused rather than silently opted in.
    accept_terms: bool = False


class LoginRequest(BaseModel):
    tenant_slug: str
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ForgotPasswordRequest(BaseModel):
    tenant_slug: str = Field(..., min_length=2, max_length=100)
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class MessageResponse(BaseModel):
    message: str


class UserRead(BaseModel):
    id: UUID
    tenant_id: UUID
    email: str
    full_name: str
    role: str
    skill_tier: str
    avatar_url: str | None = None
    # Cosmetic for the UI (shows the Platform link). The server enforces
    # platform access itself on every /platform request.
    is_platform_admin: bool = False

    class Config:
        from_attributes = True

    @classmethod
    def from_user(cls, user) -> "UserRead":
        """The one place a User becomes a UserRead. Every endpoint that
        returns the current user goes through here, so a field added to
        UserRead can't be silently dropped by one hand-built copy."""
        from app.services.avatar_service import avatar_url

        return cls(
            id=user.id, tenant_id=user.tenant_id, email=user.email,
            full_name=user.full_name, role=user.role, skill_tier=user.skill_tier,
            avatar_url=avatar_url(user.avatar_path),
            is_platform_admin=user.is_platform_admin,
        )
