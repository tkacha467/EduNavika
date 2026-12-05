"""Add research quality, language, review, and formal eligibility fields to mcq_questions (Phase E.5).

Revision ID: d0e1f2a3b4c5
Revises: c9d0e1f2a3b4
Create Date: 2026-12-06 00:05:00.000000+00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "d0e1f2a3b4c5"
down_revision = "c9d0e1f2a3b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("mcq_questions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("language", sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column("learning_objective", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("reviewer_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("formal_assessment_eligible", sa.Boolean(), server_default="0", nullable=False)
        )
        batch_op.create_foreign_key(
            "fk_mcq_questions_reviewer_id_users",
            "users",
            ["reviewer_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_mcq_questions_language", ["language"], unique=False)
        batch_op.create_index("ix_mcq_questions_reviewer_id", ["reviewer_id"], unique=False)
        batch_op.create_index(
            "ix_mcq_questions_formal_assessment_eligible",
            ["formal_assessment_eligible"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("mcq_questions", schema=None) as batch_op:
        batch_op.drop_index("ix_mcq_questions_formal_assessment_eligible")
        batch_op.drop_index("ix_mcq_questions_reviewer_id")
        batch_op.drop_index("ix_mcq_questions_language")
        batch_op.drop_constraint("fk_mcq_questions_reviewer_id_users", type_="foreignkey")
        batch_op.drop_column("formal_assessment_eligible")
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("reviewer_id")
        batch_op.drop_column("learning_objective")
        batch_op.drop_column("language")
