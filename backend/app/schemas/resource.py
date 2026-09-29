from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RESOURCE_TYPES = {"curriculum_pdf", "guide", "external_link"}
LEVELS = {"basics", "intermediate", "advanced"}


class ResourceCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=150, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    description: str = Field(..., min_length=10)
    category: str = Field(..., min_length=2, max_length=100)
    resource_type: str = "curriculum_pdf"
    levels: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    external_url: str | None = None
    is_published: bool = True
    sort_order: int = 0


class ResourceUpdate(BaseModel):
    title: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, min_length=10)
    category: str | None = Field(None, min_length=2, max_length=100)
    levels: list[str] | None = None
    topics: list[str] | None = None
    external_url: str | None = None
    is_published: bool | None = None
    sort_order: int | None = None


class ResourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    slug: str
    description: str
    category: str
    resource_type: str
    levels: list[str]
    topics: list[str]
    external_url: str | None
    is_published: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime
