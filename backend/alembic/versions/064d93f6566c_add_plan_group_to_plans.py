"""add_plan_group_to_plans

Revision ID: 064d93f6566c
Revises: 405d081be16b
Create Date: 2026-09-28 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "064d93f6566c"
down_revision: Union[str, None] = "405d081be16b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Nullable first — existing rows (free/pro/institution) need a value
    # before we can enforce NOT NULL. Each existing slug becomes its own
    # group (a plan with no interval-variants yet is a group of one).
    op.add_column("plans", sa.Column("plan_group", sa.String(length=50), nullable=True))
    op.execute("UPDATE plans SET plan_group = slug WHERE plan_group IS NULL")
    op.alter_column("plans", "plan_group", nullable=False)
    op.create_index("ix_plans_plan_group", "plans", ["plan_group"])


def downgrade() -> None:
    op.drop_index("ix_plans_plan_group", table_name="plans")
    op.drop_column("plans", "plan_group")
