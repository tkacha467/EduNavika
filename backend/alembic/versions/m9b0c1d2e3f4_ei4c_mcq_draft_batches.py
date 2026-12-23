"""Add durable mcq_draft_batches table (EI-4C).

Revision ID: m9b0c1d2e3f4
Revises: l8a9b0c1d2e3
Create Date: 2026-12-21 21:12:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "m9b0c1d2e3f4"
down_revision: Union[str, None] = "l8a9b0c1d2e3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mcq_draft_batches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="QUEUED", nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("standard_grade", sa.Integer(), nullable=False),
        sa.Column("subject_code", sa.String(length=32), nullable=False),
        sa.Column("chapter_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=36), nullable=False),
        sa.Column("intended_difficulty", sa.String(length=24), server_default="DEVELOPING", nullable=False),
        sa.Column("question_count", sa.Integer(), server_default="3", nullable=False),
        sa.Column("language", sa.String(length=10), server_default="en", nullable=False),
        sa.Column("edition", sa.String(length=120), nullable=True),
        sa.Column("generation_model", sa.String(length=100), nullable=False),
        sa.Column("generation_version", sa.String(length=50), nullable=False),
        sa.Column("policy", sa.String(length=32), server_default="REVIEWER_DRAFTING", nullable=False),
        sa.Column("max_retries", sa.Integer(), server_default="1", nullable=False),
        sa.Column("retry_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("semantic_similarity_threshold", sa.Float(), server_default="0.75", nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("claimed_by", sa.String(length=64), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("execution_authorized", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("authorized_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("authorized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempted_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("persisted_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("validation_passed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("needs_review_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("validation_failed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("duplicate_skipped_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_question_ids", sa.JSON(), nullable=True),
        sa.Column("errors", sa.JSON(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["authorized_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_mcq_draft_batches_idempotency_key"),
    )
    op.create_index("ix_mcq_draft_batches_idempotency_key", "mcq_draft_batches", ["idempotency_key"])
    op.create_index("ix_mcq_draft_batches_status", "mcq_draft_batches", ["status"])
    op.create_index("ix_mcq_draft_batches_created_by_user_id", "mcq_draft_batches", ["created_by_user_id"])
    op.create_index("ix_mcq_draft_batches_subject_code", "mcq_draft_batches", ["subject_code"])
    op.create_index("ix_mcq_draft_batches_chapter_id", "mcq_draft_batches", ["chapter_id"])
    op.create_index("ix_mcq_draft_batches_topic_id", "mcq_draft_batches", ["topic_id"])
    op.create_index("ix_mcq_draft_batches_lease_expires_at", "mcq_draft_batches", ["lease_expires_at"])

    op.create_table(
        "mcq_draft_batch_slots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("batch_id", sa.String(length=36), nullable=False),
        sa.Column("slot_index", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=36), nullable=False),
        sa.Column("worker_id", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["mcq_draft_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["mcq_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "slot_index", name="uq_mcq_draft_batch_slot"),
    )
    op.create_index("ix_mcq_draft_batch_slots_batch_id", "mcq_draft_batch_slots", ["batch_id"])
    op.create_index("ix_mcq_draft_batch_slots_question_id", "mcq_draft_batch_slots", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_mcq_draft_batch_slots_question_id", table_name="mcq_draft_batch_slots")
    op.drop_index("ix_mcq_draft_batch_slots_batch_id", table_name="mcq_draft_batch_slots")
    op.drop_table("mcq_draft_batch_slots")
    op.drop_index("ix_mcq_draft_batches_lease_expires_at", table_name="mcq_draft_batches")
    op.drop_index("ix_mcq_draft_batches_topic_id", table_name="mcq_draft_batches")
    op.drop_index("ix_mcq_draft_batches_chapter_id", table_name="mcq_draft_batches")
    op.drop_index("ix_mcq_draft_batches_subject_code", table_name="mcq_draft_batches")
    op.drop_index("ix_mcq_draft_batches_created_by_user_id", table_name="mcq_draft_batches")
    op.drop_index("ix_mcq_draft_batches_status", table_name="mcq_draft_batches")
    op.drop_index("ix_mcq_draft_batches_idempotency_key", table_name="mcq_draft_batches")
    op.drop_table("mcq_draft_batches")
