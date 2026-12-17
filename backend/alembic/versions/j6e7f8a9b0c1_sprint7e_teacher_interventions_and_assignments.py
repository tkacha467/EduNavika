"""Add institutional intervention and assignment columns to teacher_actions (Sprint 7E).

Revision ID: j6e7f8a9b0c1
Revises: i5d6e7f8a9b0
Create Date: 2026-12-17 17:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "j6e7f8a9b0c1"
down_revision: Union[str, None] = "i5d6e7f8a9b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("teacher_actions") as batch_op:
        batch_op.add_column(sa.Column("institution_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("academic_year_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("section_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("subject_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("chapter_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("assignment_scope", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("classroom_batch_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("intervention_kind", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("status", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("supporting_evidence", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("due_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("revision_plan_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("completion_evidence", sa.JSON(), nullable=True))

        batch_op.create_foreign_key("fk_ta_institution", "institutions", ["institution_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_ta_academic_year", "academic_years", ["academic_year_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_ta_section", "class_sections", ["section_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_ta_subject", "subjects", ["subject_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_ta_chapter", "chapters", ["chapter_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_ta_revision_plan", "revision_plans", ["revision_plan_id"], ["id"], ondelete="SET NULL")

        batch_op.create_index("ix_teacher_actions_institution_id", ["institution_id"], unique=False)
        batch_op.create_index("ix_teacher_actions_section_id", ["section_id"], unique=False)
        batch_op.create_index("ix_teacher_actions_subject_id", ["subject_id"], unique=False)
        batch_op.create_index("ix_teacher_actions_classroom_batch_id", ["classroom_batch_id"], unique=False)
        batch_op.create_index("ix_teacher_actions_intervention_kind", ["intervention_kind"], unique=False)
        batch_op.create_index("ix_teacher_actions_status", ["status"], unique=False)
        batch_op.create_index("ix_teacher_actions_inst_sec_subj", ["institution_id", "section_id", "subject_id"], unique=False)
        batch_op.create_index("ix_teacher_actions_student_status", ["student_id", "status"], unique=False)

    op.create_index(
        "uq_teacher_actions_active_intervention",
        "teacher_actions",
        ["student_id", "institution_id", "section_id", "subject_id", "topic_id", "intervention_kind"],
        unique=True,
        sqlite_where=sa.text("status IN ('ASSIGNED', 'IN_PROGRESS')"),
        postgresql_where=sa.text("status IN ('ASSIGNED', 'IN_PROGRESS')"),
    )


def downgrade() -> None:
    op.drop_index("uq_teacher_actions_active_intervention", table_name="teacher_actions")
    with op.batch_alter_table("teacher_actions") as batch_op:
        batch_op.drop_index("ix_teacher_actions_student_status")
        batch_op.drop_index("ix_teacher_actions_inst_sec_subj")
        batch_op.drop_index("ix_teacher_actions_status")
        batch_op.drop_index("ix_teacher_actions_intervention_kind")
        batch_op.drop_index("ix_teacher_actions_classroom_batch_id")
        batch_op.drop_index("ix_teacher_actions_subject_id")
        batch_op.drop_index("ix_teacher_actions_section_id")
        batch_op.drop_index("ix_teacher_actions_institution_id")

        batch_op.drop_constraint("fk_ta_revision_plan", type_="foreignkey")
        batch_op.drop_constraint("fk_ta_chapter", type_="foreignkey")
        batch_op.drop_constraint("fk_ta_subject", type_="foreignkey")
        batch_op.drop_constraint("fk_ta_section", type_="foreignkey")
        batch_op.drop_constraint("fk_ta_academic_year", type_="foreignkey")
        batch_op.drop_constraint("fk_ta_institution", type_="foreignkey")

        batch_op.drop_column("completion_evidence")
        batch_op.drop_column("revision_plan_id")
        batch_op.drop_column("cancelled_at")
        batch_op.drop_column("started_at")
        batch_op.drop_column("due_at")
        batch_op.drop_column("supporting_evidence")
        batch_op.drop_column("reason")
        batch_op.drop_column("status")
        batch_op.drop_column("intervention_kind")
        batch_op.drop_column("classroom_batch_id")
        batch_op.drop_column("assignment_scope")
        batch_op.drop_column("chapter_id")
        batch_op.drop_column("subject_id")
        batch_op.drop_column("section_id")
        batch_op.drop_column("academic_year_id")
        batch_op.drop_column("institution_id")
