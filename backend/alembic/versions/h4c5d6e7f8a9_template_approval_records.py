"""Add persistent version-bound template_approval_records table (Sprint 5 Batch 4)

Revision ID: h4c5d6e7f8a9
Revises: g3b4c5d6e7f8
Create Date: 2026-12-16 16:25:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "h4c5d6e7f8a9"
down_revision = "g3b4c5d6e7f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "template_approval_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("template_id", sa.String(length=100), nullable=False),
        sa.Column("template_version", sa.String(length=64), nullable=False),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=64), nullable=False),
        sa.Column("review_status", sa.String(length=64), nullable=False),
        sa.Column("reviewer_id", sa.String(length=36), nullable=True),
        sa.Column("notes", sa.String(length=2000), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("audit_history", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id", "template_version", "purpose", name="uq_template_version_purpose"),
    )
    op.create_index("ix_template_approval_records_id", "template_approval_records", ["id"])
    op.create_index("ix_template_approval_records_template_id", "template_approval_records", ["template_id"])
    op.create_index("ix_template_approval_records_reviewer_id", "template_approval_records", ["reviewer_id"])


def downgrade() -> None:
    op.drop_index("ix_template_approval_records_reviewer_id", table_name="template_approval_records")
    op.drop_index("ix_template_approval_records_template_id", table_name="template_approval_records")
    op.drop_index("ix_template_approval_records_id", table_name="template_approval_records")
    op.drop_table("template_approval_records")
