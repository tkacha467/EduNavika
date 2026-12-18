"""Add version-bound research_approval_records table (Sprint 8E).

Revision ID: l8a9b0c1d2e3
Revises: k7f8a9b0c1d2
Create Date: 2026-12-17 21:25:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "l8a9b0c1d2e3"
down_revision: Union[str, None] = "k7f8a9b0c1d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "research_approval_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approval_ref", sa.String(length=120), nullable=False),
        sa.Column("protocol_version", sa.String(length=50), nullable=False),
        sa.Column("institution_id", sa.String(length=36), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verification_status", sa.String(length=24), server_default="PENDING", nullable=False),
        sa.Column("verified_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("approval_ref", "protocol_version", name="uq_research_approval_ref_protocol"),
    )
    op.create_index("ix_research_approval_ref", "research_approval_records", ["approval_ref"])
    op.create_index("ix_research_approval_status", "research_approval_records", ["verification_status"])


def downgrade() -> None:
    op.drop_index("ix_research_approval_status", table_name="research_approval_records")
    op.drop_index("ix_research_approval_ref", table_name="research_approval_records")
    op.drop_table("research_approval_records")
