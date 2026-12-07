"""Add versioned textbook volumes, page provenance, and curriculum concepts.

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-12-07
"""

from alembic import op
import sqlalchemy as sa


revision = "e1f2a3b4c5d6"
down_revision = "d0e1f2a3b4c5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "textbook_volumes",
        sa.Column("subject_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("edition", sa.String(length=100), nullable=False),
        sa.Column("volume_part", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("publisher", sa.String(length=100), nullable=False),
        sa.Column("publication_year", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("local_file_path", sa.String(length=500), nullable=True),
        sa.Column("document_sha256", sa.String(length=64), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("page_count >= 1", name="chk_textbook_page_count_positive"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_sha256", name="uq_textbook_volume_sha256"),
    )
    op.create_index("ix_textbook_volumes_subject_id", "textbook_volumes", ["subject_id"])
    op.create_index("ix_textbook_volumes_document_sha256", "textbook_volumes", ["document_sha256"])

    op.create_table(
        "textbook_pages",
        sa.Column("textbook_id", sa.String(length=36), nullable=False),
        sa.Column("chapter_id", sa.String(length=36), nullable=True),
        sa.Column("topic_id", sa.String(length=36), nullable=True),
        sa.Column("pdf_page_number", sa.Integer(), nullable=False),
        sa.Column("printed_page_number", sa.Integer(), nullable=True),
        sa.Column("page_classification", sa.String(length=40), nullable=False),
        sa.Column("extraction_method", sa.String(length=40), nullable=False),
        sa.Column("verification_status", sa.String(length=40), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("cleaned_text", sa.Text(), nullable=False),
        sa.Column("has_math_regions", sa.Boolean(), nullable=False),
        sa.Column("has_diagrams", sa.Boolean(), nullable=False),
        sa.Column("has_tables", sa.Boolean(), nullable=False),
        sa.Column("figure_count", sa.Integer(), nullable=False),
        sa.Column("table_count", sa.Integer(), nullable=False),
        sa.Column("example_count", sa.Integer(), nullable=False),
        sa.Column("exercise_count", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("pdf_page_number >= 1", name="chk_textbook_pdf_page_positive"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["textbook_id"], ["textbook_volumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("textbook_id", "pdf_page_number", name="uq_textbook_page_num"),
    )
    op.create_index("ix_textbook_pages_textbook_id", "textbook_pages", ["textbook_id"])
    op.create_index("ix_textbook_pages_chapter_id", "textbook_pages", ["chapter_id"])
    op.create_index("ix_textbook_pages_topic_id", "textbook_pages", ["topic_id"])

    op.create_table(
        "curriculum_concepts",
        sa.Column("topic_id", sa.String(length=36), nullable=False),
        sa.Column("textbook_id", sa.String(length=36), nullable=True),
        sa.Column("concept_code", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("learning_objective", sa.Text(), nullable=True),
        sa.Column("page_reference", sa.String(length=64), nullable=True),
        sa.Column("math_expressions_json", sa.JSON(), nullable=True),
        sa.Column("diagram_references_json", sa.JSON(), nullable=True),
        sa.Column("verification_status", sa.String(length=40), nullable=False),
        sa.Column("source_provenance_json", sa.JSON(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["textbook_id"], ["textbook_volumes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("topic_id", "title", name="uq_concept_topic_title"),
    )
    op.create_index("ix_curriculum_concepts_topic_id", "curriculum_concepts", ["topic_id"])
    op.create_index("ix_curriculum_concepts_textbook_id", "curriculum_concepts", ["textbook_id"])


def downgrade() -> None:
    op.drop_index("ix_curriculum_concepts_textbook_id", table_name="curriculum_concepts")
    op.drop_index("ix_curriculum_concepts_topic_id", table_name="curriculum_concepts")
    op.drop_table("curriculum_concepts")

    op.drop_index("ix_textbook_pages_topic_id", table_name="textbook_pages")
    op.drop_index("ix_textbook_pages_chapter_id", table_name="textbook_pages")
    op.drop_index("ix_textbook_pages_textbook_id", table_name="textbook_pages")
    op.drop_table("textbook_pages")

    op.drop_index("ix_textbook_volumes_document_sha256", table_name="textbook_volumes")
    op.drop_index("ix_textbook_volumes_subject_id", table_name="textbook_volumes")
    op.drop_table("textbook_volumes")
