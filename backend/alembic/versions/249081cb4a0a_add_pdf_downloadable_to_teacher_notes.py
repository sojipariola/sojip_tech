"""add_pdf_downloadable_to_teacher_notes

Revision ID: 249081cb4a0a
Revises: 38e554b550e0
Create Date: 2026-09-27 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "249081cb4a0a"
down_revision: Union[str, None] = "38e554b550e0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "teacher_notes",
        sa.Column("pdf_downloadable", sa.Boolean(), nullable=False, server_default="true"),
    )


def downgrade() -> None:
    op.drop_column("teacher_notes", "pdf_downloadable")
