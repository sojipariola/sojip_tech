from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TenantOption(BaseModel):
    """The public login page's Institution picker — deliberately just
    slug and name. Nothing about a tenant's users, plan, or settings
    belongs in an unauthenticated response."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    slug: str
    name: str
    # Lets the register form list only institutions that accept
    # self-registration. Not sensitive: the register endpoint states the
    # same thing to anyone who tries.
    registration_mode: str


class TenantUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: UUID
    email: str
    full_name: str
    role: str
    skill_tier: str
