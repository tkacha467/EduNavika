"""Add durable unique idempotency_key column to learning_events (EI-6S).

Revision ID: n0c1d2e3f4a5
Revises: m9b0c1d2e3f4
Create Date: 2026-12-23 10:28:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "n0c1d2e3f4a5"
down_revision: Union[str, None] = "m9b0c1d2e3f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "learning_events",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "uq_learning_events_idempotency_key",
        "learning_events",
        ["idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_learning_events_idempotency_key", table_name="learning_events")
    op.drop_column("learning_events", "idempotency_key")
