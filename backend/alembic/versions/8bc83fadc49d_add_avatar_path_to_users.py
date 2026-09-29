"""add_avatar_path_to_users

Revision ID: 8bc83fadc49d
Revises: 99c4f5df2cbe
Create Date: 2026-09-28 00:05:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "8bc83fadc49d"
down_revision: Union[str, None] = "99c4f5df2cbe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("avatar_path", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "avatar_path")
