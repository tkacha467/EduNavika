"""Add minor assent, consent/approval expiry, and protocol version fields to research_pseudonyms (Sprint 8C).

Revision ID: k7f8a9b0c1d2
Revises: j6e7f8a9b0c1
Create Date: 2026-12-17 20:28:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "k7f8a9b0c1d2"
down_revision: Union[str, None] = "j6e7f8a9b0c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("research_pseudonyms") as batch_op:
        batch_op.add_column(sa.Column("minor_assent_status", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("authorized_protocol_version", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("consent_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("approval_expires_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("research_pseudonyms") as batch_op:
        batch_op.drop_column("approval_expires_at")
        batch_op.drop_column("consent_expires_at")
        batch_op.drop_column("authorized_protocol_version")
        batch_op.drop_column("minor_assent_status")
