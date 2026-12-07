"""Add publication_stage lifecycle column to textbook_volumes.

Revision ID: g3b4c5d6e7f8
Revises: f2a3b4c5d6e7
Create Date: 2026-12-07
"""

from alembic import op
import sqlalchemy as sa


revision = "g3b4c5d6e7f8"
down_revision = "f2a3b4c5d6e7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "textbook_volumes",
        sa.Column("publication_stage", sa.String(length=40), nullable=False, server_default="EXTRACTED"),
    )


def downgrade() -> None:
    with op.batch_alter_table("textbook_volumes") as batch_op:
        batch_op.drop_column("publication_stage")
