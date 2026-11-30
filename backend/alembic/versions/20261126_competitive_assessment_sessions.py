"""persist competitive assessment sessions

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-11-26 23:20:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "competitive_assessment_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("exam_code", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("chapter_id", sa.String(length=36), nullable=True),
        sa.Column("paper_id", sa.String(length=36), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("question_snapshot", sa.JSON(), nullable=False),
        sa.Column("submission_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("duration_seconds > 0", name="chk_competitive_session_duration_positive"),
        sa.CheckConstraint("status IN ('IN_PROGRESS', 'SUBMITTED', 'EXPIRED')", name="chk_competitive_session_status"),
    )
    op.create_index("ix_competitive_session_student_id", "competitive_assessment_sessions", ["student_id"])
    op.create_index("ix_competitive_session_exam_code", "competitive_assessment_sessions", ["exam_code"])
    op.create_index("ix_competitive_session_status", "competitive_assessment_sessions", ["status"])
    op.create_index("ix_competitive_session_started_at", "competitive_assessment_sessions", ["started_at"])
    op.create_table(
        "competitive_assessment_responses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("session_id", sa.String(length=36), sa.ForeignKey("competitive_assessment_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_id", sa.String(length=36), nullable=False),
        sa.Column("question_order", sa.Integer(), nullable=False),
        sa.Column("selected_option", sa.String(length=16), nullable=True),
        sa.Column("selected_options", sa.JSON(), nullable=False),
        sa.Column("numerical_value", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="UNANSWERED"),
        sa.Column("time_spent_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "question_id", name="uq_competitive_session_question"),
        sa.CheckConstraint("time_spent_seconds >= 0", name="chk_competitive_response_time_non_negative"),
    )
    op.create_index("ix_competitive_response_session_id", "competitive_assessment_responses", ["session_id"])
    op.create_index("ix_competitive_response_question_id", "competitive_assessment_responses", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_competitive_response_question_id", table_name="competitive_assessment_responses")
    op.drop_index("ix_competitive_response_session_id", table_name="competitive_assessment_responses")
    op.drop_table("competitive_assessment_responses")
    op.drop_index("ix_competitive_session_started_at", table_name="competitive_assessment_sessions")
    op.drop_index("ix_competitive_session_status", table_name="competitive_assessment_sessions")
    op.drop_index("ix_competitive_session_exam_code", table_name="competitive_assessment_sessions")
    op.drop_index("ix_competitive_session_student_id", table_name="competitive_assessment_sessions")
    op.drop_table("competitive_assessment_sessions")
