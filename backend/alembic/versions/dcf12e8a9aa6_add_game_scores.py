"""add_game_scores

Revision ID: dcf12e8a9aa6
Revises: b2c3d4e5f6a7
Create Date: 2026-09-25 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "dcf12e8a9aa6"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "game_scores",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "game",
            sa.String(length=50),
            nullable=False,
            server_default="phase_rush",
        ),
        sa.Column("phase", sa.String(length=50), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_game_scores_tenant_id", "game_scores", ["tenant_id"])
    op.create_index("ix_game_scores_user_id", "game_scores", ["user_id"])
    op.create_index("ix_game_scores_phase", "game_scores", ["phase"])
    op.create_index("ix_game_scores_score", "game_scores", ["score"])


def downgrade() -> None:
    op.drop_index("ix_game_scores_score", table_name="game_scores")
    op.drop_index("ix_game_scores_phase", table_name="game_scores")
    op.drop_index("ix_game_scores_user_id", table_name="game_scores")
    op.drop_index("ix_game_scores_tenant_id", table_name="game_scores")
    op.drop_table("game_scores")
