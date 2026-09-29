"""add_terms_acceptance

Revision ID: a816e2a7cf56
Revises: 1d16e17694b9
Create Date: 2026-09-28 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a816e2a7cf56"
down_revision: Union[str, None] = "1d16e17694b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # NULL = the account was created by an institution's admin (or predates
    # this column), so acceptance was not recorded by SOJIP at sign-up.
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("terms_version", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "terms_version")
    op.drop_column("users", "terms_accepted_at")
