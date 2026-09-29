"""add_platform_admin_and_registration_mode

Revision ID: f560845c2932
Revises: 8bc83fadc49d
Create Date: 2026-09-28 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f560845c2932"
down_revision: Union[str, None] = "8bc83fadc49d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing users are all ordinary users; existing tenants keep the
    # open registration they have always had (their admins can tighten it).
    op.add_column(
        "users",
        sa.Column("is_platform_admin", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column(
        "tenants",
        sa.Column("registration_mode", sa.String(length=20), nullable=False, server_default="open"),
    )


def downgrade() -> None:
    op.drop_column("tenants", "registration_mode")
    op.drop_column("users", "is_platform_admin")
