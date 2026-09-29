from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.user import User


class GameScore(Base, UUIDMixin, TimestampMixin):
    """
    One completed round of a game (currently just Phase Rush).

    Scoring happens server-side in app.core.phase_rush from the question
    bank in app.core.game_questions — the client only ever sends back
    question ids and chosen option indices, never a claimed score.
    """
    __tablename__ = "game_scores"

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    game: Mapped[str] = mapped_column(
        String(50), nullable=False, default="phase_rush", server_default="phase_rush"
    )
    phase: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    tenant: Mapped["Tenant"] = relationship("Tenant")
    user: Mapped["User"] = relationship("User")

    def __repr__(self) -> str:
        return f"<GameScore {self.game}/{self.phase} score={self.score} user={self.user_id}>"
