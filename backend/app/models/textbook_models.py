"""
Versioned Textbook, Page-Level Provenance, and Concept Models (Phase CE.2).

Extends the curriculum hierarchy non-destructively without altering existing
Grade 10 or GSEB curriculum identifiers.
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.app.core.database import Base
from backend.app.models.core_models import BaseModelMixin


class TextbookVolume(BaseModelMixin, Base):
    """Edition- and volume-aware textbook source record."""

    __tablename__ = "textbook_volumes"
    __table_args__ = (
        UniqueConstraint("document_sha256", name="uq_textbook_volume_sha256"),
        CheckConstraint("page_count >= 1", name="chk_textbook_page_count_positive"),
    )

    subject_id = Column(String(36), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    edition = Column(String(100), nullable=False)
    volume_part = Column(String(64), nullable=False, default="Combined")
    language = Column(String(16), nullable=False, default="en")
    publisher = Column(String(100), nullable=False, default="NCERT")
    publication_year = Column(Integer, nullable=True)
    source_url = Column(String(500), nullable=True)
    local_file_path = Column(String(500), nullable=True)
    document_sha256 = Column(String(64), nullable=False, index=True)
    page_count = Column(Integer, nullable=False)
    publication_stage = Column(String(40), nullable=False, default="EXTRACTED")
    is_active = Column(Boolean, default=True, nullable=False)

    subject = relationship("Subject")
    pages = relationship("TextbookPageRecord", back_populates="textbook", cascade="all, delete-orphan")
    concepts = relationship("CurriculumConcept", back_populates="textbook")


class TextbookPageRecord(BaseModelMixin, Base):
    """Idempotent page-level extraction & verification record."""

    __tablename__ = "textbook_pages"
    __table_args__ = (
        UniqueConstraint("textbook_id", "pdf_page_number", name="uq_textbook_page_num"),
        CheckConstraint("pdf_page_number >= 1", name="chk_textbook_pdf_page_positive"),
    )

    textbook_id = Column(String(36), ForeignKey("textbook_volumes.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id = Column(String(36), ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True, index=True)
    topic_id = Column(String(36), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    pdf_page_number = Column(Integer, nullable=False)
    printed_page_number = Column(Integer, nullable=True)
    page_classification = Column(String(40), nullable=False)
    extraction_method = Column(String(40), nullable=False, default="pypdf")
    verification_status = Column(String(40), nullable=False, default="VERIFIED")
    raw_text = Column(Text, nullable=False, default="")
    cleaned_text = Column(Text, nullable=False, default="")
    has_math_regions = Column(Boolean, default=False, nullable=False)
    has_diagrams = Column(Boolean, default=False, nullable=False)
    has_tables = Column(Boolean, default=False, nullable=False)
    figure_count = Column(Integer, default=0, nullable=False)
    table_count = Column(Integer, default=0, nullable=False)
    example_count = Column(Integer, default=0, nullable=False)
    exercise_count = Column(Integer, default=0, nullable=False)
    content_sha256 = Column(String(64), nullable=False)

    textbook = relationship("TextbookVolume", back_populates="pages")


class CurriculumConcept(BaseModelMixin, Base):
    """Concept, learning objective, formula & diagram provenance linked to a Topic."""

    __tablename__ = "curriculum_concepts"
    __table_args__ = (
        UniqueConstraint("topic_id", "title", name="uq_concept_topic_title"),
    )

    topic_id = Column(String(36), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    textbook_id = Column(String(36), ForeignKey("textbook_volumes.id", ondelete="SET NULL"), nullable=True, index=True)
    concept_code = Column(String(64), nullable=True)
    title = Column(String(255), nullable=False)
    learning_objective = Column(Text, nullable=True)
    page_reference = Column(String(64), nullable=True)
    math_expressions_json = Column(JSON, nullable=True)
    diagram_references_json = Column(JSON, nullable=True)
    verification_status = Column(String(40), nullable=False, default="NEEDS_REVIEW")
    source_provenance_json = Column(JSON, nullable=True)

    textbook = relationship("TextbookVolume", back_populates="concepts")


class RegionType:
    TEXT = "TEXT"
    HEADING = "HEADING"
    MATHEMATICAL_EXPRESSION = "MATHEMATICAL_EXPRESSION"
    CHEMICAL_EXPRESSION = "CHEMICAL_EXPRESSION"
    TABLE = "TABLE"
    DIAGRAM = "DIAGRAM"
    GRAPH = "GRAPH"
    CAPTION = "CAPTION"


class RegionProcessingStatus:
    EXTRACTED = "EXTRACTED"
    RECOVERED_UNVERIFIED = "RECOVERED_UNVERIFIED"
    AUTOMATICALLY_VALIDATED = "AUTOMATICALLY_VALIDATED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    QUARANTINED = "QUARANTINED"
    FAILED = "FAILED"


class TextbookRegionRecord(BaseModelMixin, Base):
    """Region-level scientific content recovery and quality provenance."""

    __tablename__ = "textbook_regions"
    __table_args__ = (
        UniqueConstraint("textbook_page_id", "region_index", name="uq_textbook_region_idx"),
    )

    textbook_id = Column(String(36), ForeignKey("textbook_volumes.id", ondelete="CASCADE"), nullable=False, index=True)
    textbook_page_id = Column(String(36), ForeignKey("textbook_pages.id", ondelete="CASCADE"), nullable=False, index=True)
    region_index = Column(Integer, nullable=False)
    pdf_page_number = Column(Integer, nullable=False)
    printed_page_number = Column(Integer, nullable=True)
    bbox_json = Column(JSON, nullable=True)
    region_type = Column(String(40), nullable=False)
    original_representation = Column(Text, nullable=False, default="")
    recovery_method = Column(String(64), nullable=False, default="none")
    recovered_representation = Column(Text, nullable=True)
    verification_evidence_json = Column(JSON, nullable=True)
    processing_status = Column(String(40), nullable=False, default=RegionProcessingStatus.EXTRACTED)
    error_reason = Column(Text, nullable=True)
    processing_version = Column(String(32), nullable=False, default="ce2r-v1.0")
