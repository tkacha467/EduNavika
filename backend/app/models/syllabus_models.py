"""
Stage 1.7.21A: Persistent Versioned Examination Syllabus ORM Models.

SQLite- and PostgreSQL-compatible SQLAlchemy models extending EduNavika's
curriculum architecture without replacing `exam_topics`:
  - `syllabus_versions`
  - `syllabus_units`
  - `syllabus_curriculum_mappings`
"""

from __future__ import annotations

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from backend.app.core.database import Base
from backend.app.models.core_models import BaseModelMixin


class SyllabusVersionRecord(BaseModelMixin, Base):
    __tablename__ = "syllabus_versions"
    __table_args__ = (
        UniqueConstraint(
            "exam_code",
            "effective_year",
            "version_label",
            name="uq_syllabus_version_identity",
        ),
        Index("ix_syllabus_versions_exam_year", "exam_code", "effective_year"),
    )

    exam_code = Column(String(32), nullable=False)
    effective_year = Column(Integer, nullable=False)
    version_label = Column(String(128), nullable=False)
    source_asset_id = Column(String(64), nullable=False)
    issuing_authority = Column(String(255), nullable=False)
    official_source_url = Column(Text, nullable=True)
    publication_date = Column(String(32), nullable=True)
    verification_status = Column(String(64), nullable=False, default="UNVERIFIED")
    lifecycle_status = Column(String(32), nullable=False, default="ACTIVE")


class SyllabusUnitRecord(BaseModelMixin, Base):
    __tablename__ = "syllabus_units"
    __table_args__ = (
        UniqueConstraint(
            "version_id",
            "official_subject",
            "unit_title",
            "topic_title",
            name="uq_syllabus_unit_identity",
        ),
        Index("ix_syllabus_units_version_subject", "version_id", "official_subject"),
    )

    version_id = Column(
        String(36),
        ForeignKey("syllabus_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_unit_id = Column(
        String(36),
        ForeignKey("syllabus_units.id", ondelete="SET NULL"),
        nullable=True,
    )
    official_subject = Column(String(64), nullable=False)
    unit_title = Column(String(255), nullable=False)
    topic_title = Column(Text, nullable=False)
    normalized_topic = Column(Text, nullable=False)
    source_page = Column(Integer, nullable=True)
    evidence_ref = Column(Text, nullable=True)
    extraction_version = Column(String(64), nullable=False, default="stage1721a-v1.0")
    extraction_status = Column(String(32), nullable=False, default="REVIEW_REQUIRED")


class SyllabusCurriculumMappingRecord(BaseModelMixin, Base):
    __tablename__ = "syllabus_curriculum_mappings"
    __table_args__ = (
        UniqueConstraint(
            "syllabus_unit_id",
            "curriculum_topic_id",
            name="uq_syllabus_unit_curriculum_topic",
        ),
        Index("ix_syl_map_topic", "curriculum_topic_id"),
        Index("ix_syl_map_status", "inclusion_status", "reviewer_status"),
    )

    syllabus_unit_id = Column(
        String(36),
        ForeignKey("syllabus_units.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    curriculum_topic_id = Column(
        String(36),
        ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=True,
    )
    concept_id = Column(String(36), nullable=True)
    relationship = Column(String(64), nullable=False)
    inclusion_status = Column(String(32), nullable=False)
    mapping_method = Column(String(64), nullable=False)
    verification_status = Column(String(64), nullable=False)
    reviewer_status = Column(String(32), nullable=False, default="PENDING")
    evidence_ref = Column(Text, nullable=True)
    rationale = Column(Text, nullable=False)
    algorithm_version = Column(String(64), nullable=False, default="stage1721-det-v1.0")
