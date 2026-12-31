"""Stage 1.7.21A / SYNC-03: Persistent versioned examination syllabus tables.

Revision ID: p1q2r3s4t5u6
Revises: n0c1d2e3f4a5
Create Date: 2026-12-31 14:30:00.000000

Adds SQLite- and PostgreSQL-compatible tables:
  - syllabus_versions
  - syllabus_units
  - syllabus_curriculum_mappings
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "p1q2r3s4t5u6"
down_revision: Union[str, None] = "n0c1d2e3f4a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "syllabus_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exam_code", sa.String(length=32), nullable=False),
        sa.Column("effective_year", sa.Integer(), nullable=False),
        sa.Column("version_label", sa.String(length=128), nullable=False),
        sa.Column("source_asset_id", sa.String(length=64), nullable=False),
        sa.Column("issuing_authority", sa.String(length=255), nullable=False),
        sa.Column("official_source_url", sa.Text(), nullable=True),
        sa.Column("publication_date", sa.String(length=32), nullable=True),
        sa.Column("verification_status", sa.String(length=64), nullable=False, server_default="UNVERIFIED"),
        sa.Column("lifecycle_status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "exam_code",
            "effective_year",
            "version_label",
            name="uq_syllabus_version_identity",
        ),
    )
    op.create_index(
        "ix_syllabus_versions_exam_year",
        "syllabus_versions",
        ["exam_code", "effective_year"],
        unique=False,
    )

    op.create_table(
        "syllabus_units",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("parent_unit_id", sa.String(length=36), nullable=True),
        sa.Column("official_subject", sa.String(length=64), nullable=False),
        sa.Column("unit_title", sa.String(length=255), nullable=False),
        sa.Column("topic_title", sa.Text(), nullable=False),
        sa.Column("normalized_topic", sa.Text(), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("evidence_ref", sa.Text(), nullable=True),
        sa.Column("extraction_version", sa.String(length=64), nullable=False, server_default="stage1721a-v1.0"),
        sa.Column("extraction_status", sa.String(length=32), nullable=False, server_default="REVIEW_REQUIRED"),
        sa.ForeignKeyConstraint(["version_id"], ["syllabus_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_unit_id"], ["syllabus_units.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "version_id",
            "official_subject",
            "unit_title",
            "topic_title",
            name="uq_syllabus_unit_identity",
        ),
    )
    op.create_index("ix_syllabus_units_version_id", "syllabus_units", ["version_id"], unique=False)
    op.create_index(
        "ix_syllabus_units_version_subject",
        "syllabus_units",
        ["version_id", "official_subject"],
        unique=False,
    )

    op.create_table(
        "syllabus_curriculum_mappings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("syllabus_unit_id", sa.String(length=36), nullable=False),
        sa.Column("curriculum_topic_id", sa.String(length=36), nullable=True),
        sa.Column("concept_id", sa.String(length=36), nullable=True),
        sa.Column("relationship", sa.String(length=64), nullable=False),
        sa.Column("inclusion_status", sa.String(length=32), nullable=False),
        sa.Column("mapping_method", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=64), nullable=False),
        sa.Column("reviewer_status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("evidence_ref", sa.Text(), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=64), nullable=False, server_default="stage1721-det-v1.0"),
        sa.ForeignKeyConstraint(["syllabus_unit_id"], ["syllabus_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["curriculum_topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "syllabus_unit_id",
            "curriculum_topic_id",
            name="uq_syllabus_unit_curriculum_topic",
        ),
    )
    op.create_index(
        "ix_syllabus_curriculum_mappings_syllabus_unit_id",
        "syllabus_curriculum_mappings",
        ["syllabus_unit_id"],
        unique=False,
    )
    op.create_index("ix_syl_map_topic", "syllabus_curriculum_mappings", ["curriculum_topic_id"], unique=False)
    op.create_index(
        "ix_syl_map_status",
        "syllabus_curriculum_mappings",
        ["inclusion_status", "reviewer_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_syl_map_status", table_name="syllabus_curriculum_mappings")
    op.drop_index("ix_syl_map_topic", table_name="syllabus_curriculum_mappings")
    op.drop_index(
        "ix_syllabus_curriculum_mappings_syllabus_unit_id",
        table_name="syllabus_curriculum_mappings",
    )
    op.drop_table("syllabus_curriculum_mappings")

    op.drop_index("ix_syllabus_units_version_subject", table_name="syllabus_units")
    op.drop_index("ix_syllabus_units_version_id", table_name="syllabus_units")
    op.drop_table("syllabus_units")

    op.drop_index("ix_syllabus_versions_exam_year", table_name="syllabus_versions")
    op.drop_table("syllabus_versions")
