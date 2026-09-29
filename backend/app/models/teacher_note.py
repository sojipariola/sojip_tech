"""
Teacher notes.

A note is a piece of teaching material — a short lesson, a set of
hints, a list of online resources — anchored to a specific SOJIP
phase, and optionally tagged with a finer-grained topic (e.g. a tech
curriculum unit like "js-react"). Students see every *published* note
for their current phase in the workspace sidebar; several notes can
be published for the same phase at once (e.g. one topic note per
tech stack a class is using).

Notes are per-tenant, not per-project. A teacher writes a note about
the Blueprint phase (or about a specific topic within it) and every
student in their institution sees it once it's published — drafts
stay teacher-only until pushed.
"""
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.user import User


class TeacherNote(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "teacher_notes"

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    phase: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Optional finer-grained tag, e.g. a specific tech-curriculum topic
    # slug ("js-react", "py-django"). Independent of phase: a topic note
    # is still filed under whichever phase it's most relevant to (usually
    # "development" or "scaffold"), but topic lets teachers and students
    # filter within a phase once several notes are published there.
    topic: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    author_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    # [{ "label": "...", "url": "...", "kind": "video|article|tool|docs|example" }]
    links: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )

    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    # Not every note is worth a downloadable PDF (a one-line reminder isn't).
    # Defaults to True; a teacher can turn it off per note. The download
    # endpoint checks this and 404s when it's False, rather than silently
    # generating a PDF nobody asked to make available.
    pdf_downloadable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    tenant: Mapped["Tenant"] = relationship("Tenant")
    author: Mapped["User | None"] = relationship("User")

    def __repr__(self) -> str:
        return f"<TeacherNote {self.phase} '{self.title}'>"
