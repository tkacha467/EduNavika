"""
Institutional & Cohort Management ORM Models (Sprint 7B):
Institution -> AcademicYear -> ClassSection -> TeacherAssignment / StudentEnrollment / InstitutionMembership.
"""

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import relationship

from backend.app.core.database import Base
from backend.app.models.core_models import BaseModelMixin, get_utc_now

__all__ = [
    "Institution",
    "AcademicYear",
    "ClassSection",
    "TeacherAssignment",
    "StudentEnrollment",
    "InstitutionMembership",
]


class Institution(BaseModelMixin, Base):
    """Educational institution tenant."""

    __tablename__ = "institutions"

    code = Column(String(40), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    board = Column(String(60), nullable=False, default="GSEB")
    is_active = Column(Boolean, default=True, nullable=False)

    academic_years = relationship("AcademicYear", back_populates="institution", cascade="all, delete-orphan")
    sections = relationship("ClassSection", back_populates="institution", cascade="all, delete-orphan")
    memberships = relationship("InstitutionMembership", back_populates="institution", cascade="all, delete-orphan")


class AcademicYear(BaseModelMixin, Base):
    """Academic year scoped to a single institution."""

    __tablename__ = "academic_years"
    __table_args__ = (
        UniqueConstraint("institution_id", "label", name="uq_academic_year_inst_label"),
    )

    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    label = Column(String(32), nullable=False)
    starts_on = Column(Date, nullable=False)
    ends_on = Column(Date, nullable=False)
    is_current = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    institution = relationship("Institution", back_populates="academic_years")
    sections = relationship("ClassSection", back_populates="academic_year", cascade="all, delete-orphan")


class ClassSection(BaseModelMixin, Base):
    """Class and section (e.g., Grade 11 Section A) within an academic year."""

    __tablename__ = "class_sections"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "standard_id", "name", name="uq_section_year_std_name"),
    )

    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    academic_year_id = Column(
        String(36), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False, index=True
    )
    standard_id = Column(String(36), ForeignKey("standards.id", ondelete="RESTRICT"), nullable=False, index=True)
    name = Column(String(64), nullable=False)
    stream = Column(String(40), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    institution = relationship("Institution", back_populates="sections")
    academic_year = relationship("AcademicYear", back_populates="sections")
    teacher_assignments = relationship("TeacherAssignment", back_populates="section", cascade="all, delete-orphan")
    student_enrollments = relationship("StudentEnrollment", back_populates="section", cascade="all, delete-orphan")


class TeacherAssignment(BaseModelMixin, Base):
    """Subject-scoped teacher assignment to a class section."""

    __tablename__ = "teacher_assignments"
    __table_args__ = (
        UniqueConstraint("teacher_id", "section_id", "subject_id", name="uq_teacher_section_subject"),
    )

    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    teacher_id = Column(String(36), ForeignKey("teacher_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id = Column(String(36), ForeignKey("class_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False, index=True)
    assignment_role = Column(String(32), default="PRIMARY", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    section = relationship("ClassSection", back_populates="teacher_assignments")


class StudentEnrollment(BaseModelMixin, Base):
    """Student section enrollment with transfer/withdrawal lifecycle history."""

    __tablename__ = "student_enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "section_id", name="uq_student_section"),
        Index(
            "ix_student_active_enrollment_per_year",
            "student_id",
            "academic_year_id",
            unique=True,
            sqlite_where=text("status = 'ACTIVE'"),
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )

    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    academic_year_id = Column(
        String(36), ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = Column(String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id = Column(String(36), ForeignKey("class_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    roll_number = Column(String(40), nullable=True)
    status = Column(String(24), default="ACTIVE", nullable=False, index=True)
    enrolled_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    section = relationship("ClassSection", back_populates="student_enrollments")


class InstitutionMembership(BaseModelMixin, Base):
    """Multi-institution role membership (supports teachers in multiple institutions)."""

    __tablename__ = "institution_memberships"
    __table_args__ = (
        UniqueConstraint("institution_id", "user_id", name="uq_institution_user"),
    )

    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    institutional_role = Column(String(32), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    institution = relationship("Institution", back_populates="memberships")
