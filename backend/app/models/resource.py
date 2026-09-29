from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.user import User


class Resource(Base, UUIDMixin, TimestampMixin):
    """
    A browsable piece of teaching material — a curriculum PDF, a guide, or
    an external link — surfaced in the Workspace's Resource Library.

    Unlike TeacherNote (exactly one per phase per tenant), a tenant can have
    any number of resources, filterable by category and topic.
    """
    __tablename__ = "resources"

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    created_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="curriculum_pdf", server_default="curriculum_pdf",
    )
    levels: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default="[]")
    topics: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default="[]")
    external_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    tenant: Mapped["Tenant"] = relationship("Tenant")
    author: Mapped["User | None"] = relationship("User")

    def __repr__(self) -> str:
        return f"<Resource {self.category}/{self.slug}>"
