"""add_notifications_and_note_targeting

Revision ID: 9d4f7a1c2e83
Revises: 7a2c6e9f1b3d
Create Date: 2026-09-30 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "9d4f7a1c2e83"
down_revision: Union[str, None] = "7a2c6e9f1b3d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- Teacher Notes: publishing no longer implies visible-to-everyone ---
    op.add_column(
        "teacher_notes",
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "teacher_notes",
        sa.Column("recipient_user_ids", postgresql.JSONB(), nullable=True),
    )
    # Backfill: every note already published before this migration keeps
    # behaving exactly as it did — visible to the whole class — rather
    # than silently vanishing from every student's workspace the moment
    # this ships. recipient_user_ids stays NULL, which already means
    # "everyone" once sent_at is set.
    op.execute(
        "UPDATE teacher_notes SET sent_at = created_at WHERE is_published = true"
    )

    # --- Notifications ---
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("link", sa.String(length=500), nullable=True),
        sa.Column("kind", sa.String(length=50), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_notifications_tenant_id", "notifications", ["tenant_id"])
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    # The notification bell always queries "my unread, newest first" —
    # index for exactly that rather than a generic single-column index.
    op.create_index(
        "ix_notifications_user_unread",
        "notifications",
        ["user_id", "is_read", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_user_unread", table_name="notifications")
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_index("ix_notifications_tenant_id", table_name="notifications")
    op.drop_table("notifications")
    op.execute("ALTER TABLE teacher_notes DROP COLUMN IF EXISTS recipient_user_ids")
    op.execute("ALTER TABLE teacher_notes DROP COLUMN IF EXISTS sent_at")
