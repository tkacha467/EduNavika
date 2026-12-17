"""Add institutional foundation and cohort management tables (Sprint 7B)

Revision ID: i5d6e7f8a9b0
Revises: h4c5d6e7f8a9
Create Date: 2026-12-17 16:35:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "i5d6e7f8a9b0"
down_revision = "h4c5d6e7f8a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "institutions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("board", sa.String(length=60), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_institutions_code"),
    )
    op.create_index("ix_institutions_id", "institutions", ["id"])
    op.create_index("ix_institutions_code", "institutions", ["code"])

    op.create_table(
        "academic_years",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institution_id", sa.String(length=36), nullable=False),
        sa.Column("label", sa.String(length=32), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("institution_id", "label", name="uq_academic_year_inst_label"),
    )
    op.create_index("ix_academic_years_id", "academic_years", ["id"])
    op.create_index("ix_academic_years_institution_id", "academic_years", ["institution_id"])

    op.create_table(
        "class_sections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institution_id", sa.String(length=36), nullable=False),
        sa.Column("academic_year_id", sa.String(length=36), nullable=False),
        sa.Column("standard_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("stream", sa.String(length=40), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["academic_year_id"], ["academic_years.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["standard_id"], ["standards.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("academic_year_id", "standard_id", "name", name="uq_section_year_std_name"),
    )
    op.create_index("ix_class_sections_id", "class_sections", ["id"])
    op.create_index("ix_class_sections_institution_id", "class_sections", ["institution_id"])
    op.create_index("ix_class_sections_academic_year_id", "class_sections", ["academic_year_id"])
    op.create_index("ix_class_sections_standard_id", "class_sections", ["standard_id"])

    op.create_table(
        "teacher_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institution_id", sa.String(length=36), nullable=False),
        sa.Column("teacher_id", sa.String(length=36), nullable=False),
        sa.Column("section_id", sa.String(length=36), nullable=False),
        sa.Column("subject_id", sa.String(length=36), nullable=False),
        sa.Column("assignment_role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["section_id"], ["class_sections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("teacher_id", "section_id", "subject_id", name="uq_teacher_section_subject"),
    )
    op.create_index("ix_teacher_assignments_id", "teacher_assignments", ["id"])
    op.create_index("ix_teacher_assignments_institution_id", "teacher_assignments", ["institution_id"])
    op.create_index("ix_teacher_assignments_teacher_id", "teacher_assignments", ["teacher_id"])
    op.create_index("ix_teacher_assignments_section_id", "teacher_assignments", ["section_id"])
    op.create_index("ix_teacher_assignments_subject_id", "teacher_assignments", ["subject_id"])

    op.create_table(
        "student_enrollments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institution_id", sa.String(length=36), nullable=False),
        sa.Column("academic_year_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("section_id", sa.String(length=36), nullable=False),
        sa.Column("roll_number", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["academic_year_id"], ["academic_years.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["section_id"], ["class_sections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "section_id", name="uq_student_section"),
    )
    op.create_index("ix_student_enrollments_id", "student_enrollments", ["id"])
    op.create_index("ix_student_enrollments_institution_id", "student_enrollments", ["institution_id"])
    op.create_index("ix_student_enrollments_academic_year_id", "student_enrollments", ["academic_year_id"])
    op.create_index("ix_student_enrollments_student_id", "student_enrollments", ["student_id"])
    op.create_index("ix_student_enrollments_section_id", "student_enrollments", ["section_id"])
    op.create_index("ix_student_enrollments_status", "student_enrollments", ["status"])
    op.create_index(
        "ix_student_active_enrollment_per_year",
        "student_enrollments",
        ["student_id", "academic_year_id"],
        unique=True,
        sqlite_where=sa.text("status = 'ACTIVE'"),
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )

    op.create_table(
        "institution_memberships",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institution_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("institutional_role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("institution_id", "user_id", name="uq_institution_user"),
    )
    op.create_index("ix_institution_memberships_id", "institution_memberships", ["id"])
    op.create_index("ix_institution_memberships_institution_id", "institution_memberships", ["institution_id"])
    op.create_index("ix_institution_memberships_user_id", "institution_memberships", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_institution_memberships_user_id", table_name="institution_memberships")
    op.drop_index("ix_institution_memberships_institution_id", table_name="institution_memberships")
    op.drop_index("ix_institution_memberships_id", table_name="institution_memberships")
    op.drop_table("institution_memberships")

    op.drop_index("ix_student_active_enrollment_per_year", table_name="student_enrollments")
    op.drop_index("ix_student_enrollments_status", table_name="student_enrollments")
    op.drop_index("ix_student_enrollments_section_id", table_name="student_enrollments")
    op.drop_index("ix_student_enrollments_student_id", table_name="student_enrollments")
    op.drop_index("ix_student_enrollments_academic_year_id", table_name="student_enrollments")
    op.drop_index("ix_student_enrollments_institution_id", table_name="student_enrollments")
    op.drop_index("ix_student_enrollments_id", table_name="student_enrollments")
    op.drop_table("student_enrollments")

    op.drop_index("ix_teacher_assignments_subject_id", table_name="teacher_assignments")
    op.drop_index("ix_teacher_assignments_section_id", table_name="teacher_assignments")
    op.drop_index("ix_teacher_assignments_teacher_id", table_name="teacher_assignments")
    op.drop_index("ix_teacher_assignments_institution_id", table_name="teacher_assignments")
    op.drop_index("ix_teacher_assignments_id", table_name="teacher_assignments")
    op.drop_table("teacher_assignments")

    op.drop_index("ix_class_sections_standard_id", table_name="class_sections")
    op.drop_index("ix_class_sections_academic_year_id", table_name="class_sections")
    op.drop_index("ix_class_sections_institution_id", table_name="class_sections")
    op.drop_index("ix_class_sections_id", table_name="class_sections")
    op.drop_table("class_sections")

    op.drop_index("ix_academic_years_institution_id", table_name="academic_years")
    op.drop_index("ix_academic_years_id", table_name="academic_years")
    op.drop_table("academic_years")

    op.drop_index("ix_institutions_code", table_name="institutions")
    op.drop_index("ix_institutions_id", table_name="institutions")
    op.drop_table("institutions")
