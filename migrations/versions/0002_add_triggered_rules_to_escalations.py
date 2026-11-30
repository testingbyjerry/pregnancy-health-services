"""Add triggered_rules JSON column to escalations table.

Revision ID: 0002_add_triggered_rules_to_escalations
Revises: 0001_initial_schema
Create Date: 2026-11-30 15:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_add_triggered_rules"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "escalations",
        sa.Column(
            "triggered_rules",
            sa.JSON(),
            nullable=True,
            comment="Detailed breakdown of all safety rules triggered during evaluation",
        ),
    )


def downgrade() -> None:
    op.drop_column("escalations", "triggered_rules")
