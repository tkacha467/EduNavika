"""Add region-level scientific content recovery and quality contract.

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-07
"""

from alembic import op
import sqlalchemy as sa


revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "textbook_regions",
        sa.Column("textbook_id", sa.String(length=36), nullable=False),
        sa.Column("textbook_page_id", sa.String(length=36), nullable=False),
        sa.Column("region_index", sa.Integer(), nullable=False),
        sa.Column("pdf_page_number", sa.Integer(), nullable=False),
        sa.Column("printed_page_number", sa.Integer(), nullable=True),
        sa.Column("bbox_json", sa.JSON(), nullable=True),
        sa.Column("region_type", sa.String(length=40), nullable=False),
        sa.Column("original_representation", sa.Text(), nullable=False),
        sa.Column("recovery_method", sa.String(length=64), nullable=False),
        sa.Column("recovered_representation", sa.Text(), nullable=True),
        sa.Column("verification_evidence_json", sa.JSON(), nullable=True),
        sa.Column("processing_status", sa.String(length=40), nullable=False),
        sa.Column("error_reason", sa.Text(), nullable=True),
        sa.Column("processing_version", sa.String(length=32), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["textbook_id"], ["textbook_volumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["textbook_page_id"], ["textbook_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("textbook_page_id", "region_index", name="uq_textbook_region_idx"),
    )
    op.create_index("ix_textbook_regions_textbook_id", "textbook_regions", ["textbook_id"])
    op.create_index("ix_textbook_regions_textbook_page_id", "textbook_regions", ["textbook_page_id"])


def downgrade() -> None:
    op.drop_index("ix_textbook_regions_textbook_page_id", table_name="textbook_regions")
    op.drop_index("ix_textbook_regions_textbook_id", table_name="textbook_regions")
    op.drop_table("textbook_regions")
