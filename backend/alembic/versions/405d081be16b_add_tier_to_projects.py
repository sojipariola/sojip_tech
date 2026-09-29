"""add_tier_to_projects

Revision ID: 405d081be16b
Revises: 249081cb4a0a
Create Date: 2026-09-27 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "405d081be16b"
down_revision: Union[str, None] = "249081cb4a0a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("tier", sa.String(length=50), nullable=False, server_default="beginner"),
    )
    op.create_index("ix_projects_tier", "projects", ["tier"])


def downgrade() -> None:
    op.drop_index("ix_projects_tier", table_name="projects")
    op.drop_column("projects", "tier")
