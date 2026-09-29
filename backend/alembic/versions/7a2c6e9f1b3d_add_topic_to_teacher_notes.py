"""add_topic_to_teacher_notes

Revision ID: 7a2c6e9f1b3d
Revises: 211883f748d3
Create Date: 2026-09-29 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "7a2c6e9f1b3d"
down_revision: Union[str, None] = "211883f748d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "teacher_notes",
        sa.Column("topic", sa.String(length=100), nullable=True),
    )
    op.create_index(
        op.f("ix_teacher_notes_topic"), "teacher_notes", ["topic"], unique=False
    )
    # Multiple published notes per phase are now allowed (e.g. one per
    # tech-curriculum topic within a phase), so the old one-published-
    # note-per-phase constraint no longer applies. Guarded with IF EXISTS:
    # some environments' teacher_notes table doesn't actually have this
    # index (e.g. its schema was created directly rather than through the
    # full migration history), so a plain op.drop_index() would fail
    # there even though there is nothing to drop.
    op.execute("DROP INDEX IF EXISTS uq_teacher_notes_tenant_phase_published")


def downgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_teacher_notes_tenant_phase_published "
        "ON teacher_notes (tenant_id, phase) WHERE is_published = true"
    )
    op.execute("DROP INDEX IF EXISTS ix_teacher_notes_topic")
    op.execute("ALTER TABLE teacher_notes DROP COLUMN IF EXISTS topic")
