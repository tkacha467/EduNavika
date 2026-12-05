"""Add longitudinal assessment persistence tables (Phase E.2).

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-12-02 23:30:00.000000+00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "c9d0e1f2a3b4"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assessment_protocols",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("is_immutable_locked", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("r1_item_count", sa.Integer(), server_default="5", nullable=False),
        sa.Column("r3_item_count", sa.Integer(), server_default="5", nullable=False),
        sa.Column("r4_item_count", sa.Integer(), server_default="5", nullable=False),
        sa.Column("r5_item_count", sa.Integer(), server_default="5", nullable=False),
        sa.Column("r2_min_practice_attempts", sa.Integer(), server_default="3", nullable=False),
        sa.Column("r2_require_completed_event", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("r3_mastery_threshold", sa.Float(), server_default="0.6", nullable=False),
        sa.Column("r4_min_delay_hours", sa.Integer(), server_default="120", nullable=False),
        sa.Column("r4_target_delay_hours", sa.Integer(), server_default="168", nullable=False),
        sa.Column("r4_max_delay_hours", sa.Integer(), server_default="240", nullable=False),
        sa.Column("r5_min_delay_hours", sa.Integer(), server_default="432", nullable=False),
        sa.Column("r5_target_delay_hours", sa.Integer(), server_default="504", nullable=False),
        sa.Column("r5_max_delay_hours", sa.Integer(), server_default="672", nullable=False),
        sa.Column(
            "question_selection_policy",
            sa.String(length=64),
            server_default="DISJOINT_UNSEEN_FIRST",
            nullable=False,
        ),
        sa.Column(
            "scoring_policy",
            sa.String(length=64),
            server_default="NORMALIZED_BINARY_NO_NEGATIVE",
            nullable=False,
        ),
        sa.Column("config_digest", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version", name="uq_assessment_protocol_version"),
        sa.CheckConstraint("r1_item_count > 0", name="ck_protocol_r1_items_pos"),
        sa.CheckConstraint("r3_item_count > 0", name="ck_protocol_r3_items_pos"),
        sa.CheckConstraint("r4_item_count > 0", name="ck_protocol_r4_items_pos"),
        sa.CheckConstraint("r5_item_count > 0", name="ck_protocol_r5_items_pos"),
        sa.CheckConstraint("r2_min_practice_attempts >= 1", name="ck_protocol_r2_min_attempts"),
        sa.CheckConstraint(
            "r3_mastery_threshold >= 0.0 AND r3_mastery_threshold <= 1.0",
            name="ck_protocol_r3_threshold_range",
        ),
        sa.CheckConstraint(
            "r4_min_delay_hours > 0 AND r4_min_delay_hours <= r4_target_delay_hours AND r4_target_delay_hours <= r4_max_delay_hours",
            name="ck_protocol_r4_window_order",
        ),
        sa.CheckConstraint(
            "r5_min_delay_hours > 0 AND r5_min_delay_hours <= r5_target_delay_hours AND r5_target_delay_hours <= r5_max_delay_hours",
            name="ck_protocol_r5_window_order",
        ),
        sa.CheckConstraint("r4_max_delay_hours <= r5_min_delay_hours", name="ck_protocol_r4_before_r5"),
    )
    op.create_index("ix_assessment_protocols_id", "assessment_protocols", ["id"], unique=False)

    op.create_table(
        "longitudinal_cycles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=36), nullable=False),
        sa.Column("protocol_id", sa.String(length=36), nullable=False),
        sa.Column("lifecycle_state", sa.String(length=32), server_default="NOT_STARTED", nullable=False),
        sa.Column("current_round", sa.Integer(), server_default="1", nullable=False),
        sa.Column("active_lock_key", sa.String(length=80), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("r3_prediction_cutoff_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawal_reason", sa.String(length=255), nullable=True),
        sa.Column("research_eligible", sa.Boolean(), nullable=True),
        sa.Column("research_eligibility_reason", sa.String(length=120), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["protocol_id"], ["assessment_protocols.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("active_lock_key", name="uq_longitudinal_cycle_active_lock"),
        sa.CheckConstraint("current_round >= 1 AND current_round <= 5", name="ck_cycle_current_round_range"),
    )
    op.create_index("ix_longitudinal_cycles_id", "longitudinal_cycles", ["id"], unique=False)
    op.create_index("ix_longitudinal_cycles_student_id", "longitudinal_cycles", ["student_id"], unique=False)
    op.create_index("ix_longitudinal_cycles_topic_id", "longitudinal_cycles", ["topic_id"], unique=False)
    op.create_index("ix_longitudinal_cycles_protocol_id", "longitudinal_cycles", ["protocol_id"], unique=False)
    op.create_index(
        "ix_longitudinal_cycles_student_topic_state",
        "longitudinal_cycles",
        ["student_id", "topic_id", "lifecycle_state"],
        unique=False,
    )

    op.create_table(
        "longitudinal_round_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cycle_id", sa.String(length=36), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("round_type", sa.String(length=32), nullable=False),
        sa.Column("lifecycle_state", sa.String(length=32), server_default="NOT_STARTED", nullable=False),
        sa.Column("observation_validity", sa.String(length=32), server_default="PENDING", nullable=False),
        sa.Column("outcome_available", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("eligibility_reason_code", sa.String(length=120), nullable=True),
        sa.Column("scheduled_delay_hours", sa.Float(), nullable=True),
        sa.Column("actual_delay_hours", sa.Float(), nullable=True),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assessment_duration_seconds", sa.Integer(), nullable=True),
        sa.Column("active_practice_duration_seconds", sa.Integer(), nullable=True),
        sa.Column("expected_item_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("observed_item_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("correct_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("normalized_score", sa.Float(), nullable=True),
        sa.Column("intervening_practice_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("intervening_revision_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("r4_retrieval_occurred", sa.Boolean(), nullable=True),
        sa.Column("submission_idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["cycle_id"], ["longitudinal_cycles.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("cycle_id", "round_number", name="uq_round_record_cycle_round"),
        sa.CheckConstraint("round_number >= 1 AND round_number <= 5", name="ck_round_number_range"),
        sa.CheckConstraint("expected_item_count >= 0", name="ck_round_expected_items_nonneg"),
        sa.CheckConstraint("observed_item_count >= 0", name="ck_round_observed_items_nonneg"),
        sa.CheckConstraint("correct_count >= 0", name="ck_round_correct_count_nonneg"),
        sa.CheckConstraint(
            "normalized_score IS NULL OR (normalized_score >= 0.0 AND normalized_score <= 1.0)",
            name="ck_round_normalized_score_range",
        ),
        sa.CheckConstraint(
            "assessment_duration_seconds IS NULL OR assessment_duration_seconds >= 0",
            name="ck_round_assess_duration_nonneg",
        ),
        sa.CheckConstraint(
            "active_practice_duration_seconds IS NULL OR active_practice_duration_seconds >= 0",
            name="ck_round_practice_duration_nonneg",
        ),
    )
    op.create_index("ix_longitudinal_round_records_id", "longitudinal_round_records", ["id"], unique=False)
    op.create_index("ix_longitudinal_round_records_cycle_id", "longitudinal_round_records", ["cycle_id"], unique=False)
    op.create_index(
        "ix_round_records_schedule_lookup",
        "longitudinal_round_records",
        ["lifecycle_state", "available_at", "expires_at"],
        unique=False,
    )

    op.create_table(
        "round_item_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("round_record_id", sa.String(length=36), nullable=False),
        sa.Column("question_id", sa.String(length=36), nullable=False),
        sa.Column("question_version", sa.String(length=64), nullable=False),
        sa.Column("content_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("scoring_version", sa.String(length=32), server_default="v1_binary", nullable=False),
        sa.Column("item_order", sa.Integer(), nullable=False),
        sa.Column("prior_exposure_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("selected_option", sa.String(length=1), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("score_awarded", sa.Float(), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column("hint_used", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("exposure_metadata_json", sa.JSON(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_locked", sa.Boolean(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["round_record_id"], ["longitudinal_round_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["mcq_questions.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("round_record_id", "question_id", name="uq_round_item_question"),
        sa.UniqueConstraint("round_record_id", "item_order", name="uq_round_item_order"),
        sa.CheckConstraint("item_order >= 1", name="ck_round_item_order_pos"),
        sa.CheckConstraint("prior_exposure_count >= 0", name="ck_round_item_prior_exp_nonneg"),
        sa.CheckConstraint(
            "response_time_ms IS NULL OR response_time_ms >= 0",
            name="ck_round_item_rt_nonneg",
        ),
    )
    op.create_index("ix_round_item_assignments_id", "round_item_assignments", ["id"], unique=False)
    op.create_index(
        "ix_round_item_assignments_round_record_id", "round_item_assignments", ["round_record_id"], unique=False
    )
    op.create_index(
        "ix_round_item_question_lookup", "round_item_assignments", ["question_id", "assigned_at"], unique=False
    )

    op.create_table(
        "intervention_exposures",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cycle_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=36), nullable=False),
        sa.Column("intervention_type", sa.String(length=40), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learning_event_id", sa.String(length=36), nullable=True),
        sa.Column("source_system", sa.String(length=64), nullable=False),
        sa.Column("source_reference_id", sa.String(length=128), nullable=True),
        sa.Column("dedup_key", sa.String(length=160), nullable=False),
        sa.Column("exposure_details_json", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["cycle_id"], ["longitudinal_cycles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["learning_event_id"], ["learning_events.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("dedup_key", name="uq_intervention_exposure_dedup"),
    )
    op.create_index("ix_intervention_exposures_id", "intervention_exposures", ["id"], unique=False)
    op.create_index("ix_intervention_exposures_cycle_id", "intervention_exposures", ["cycle_id"], unique=False)
    op.create_index("ix_intervention_exposures_student_id", "intervention_exposures", ["student_id"], unique=False)
    op.create_index("ix_intervention_exposures_topic_id", "intervention_exposures", ["topic_id"], unique=False)
    op.create_index("ix_intervention_cycle_time", "intervention_exposures", ["cycle_id", "occurred_at"], unique=False)

    op.create_table(
        "research_pseudonyms",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("pseudonym_id", sa.String(length=36), nullable=False),
        sa.Column("consent_status", sa.String(length=24), server_default="NOT_ASKED", nullable=False),
        sa.Column("consent_version", sa.String(length=32), nullable=True),
        sa.Column(
            "guardian_authorization_status",
            sa.String(length=32),
            server_default="NOT_REQUIRED_OR_PENDING",
            nullable=False,
        ),
        sa.Column("institutional_approval_ref", sa.String(length=120), nullable=True),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("student_id", name="uq_research_pseudonym_student"),
        sa.UniqueConstraint("pseudonym_id", name="uq_research_pseudonym_pid"),
    )
    op.create_index("ix_research_pseudonyms_id", "research_pseudonyms", ["id"], unique=False)
    op.create_index("ix_research_pseudonyms_pid", "research_pseudonyms", ["pseudonym_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_research_pseudonyms_pid", table_name="research_pseudonyms")
    op.drop_index("ix_research_pseudonyms_id", table_name="research_pseudonyms")
    op.drop_table("research_pseudonyms")

    op.drop_index("ix_intervention_cycle_time", table_name="intervention_exposures")
    op.drop_index("ix_intervention_exposures_topic_id", table_name="intervention_exposures")
    op.drop_index("ix_intervention_exposures_student_id", table_name="intervention_exposures")
    op.drop_index("ix_intervention_exposures_cycle_id", table_name="intervention_exposures")
    op.drop_index("ix_intervention_exposures_id", table_name="intervention_exposures")
    op.drop_table("intervention_exposures")

    op.drop_index("ix_round_item_question_lookup", table_name="round_item_assignments")
    op.drop_index("ix_round_item_assignments_round_record_id", table_name="round_item_assignments")
    op.drop_index("ix_round_item_assignments_id", table_name="round_item_assignments")
    op.drop_table("round_item_assignments")

    op.drop_index("ix_round_records_schedule_lookup", table_name="longitudinal_round_records")
    op.drop_index("ix_longitudinal_round_records_cycle_id", table_name="longitudinal_round_records")
    op.drop_index("ix_longitudinal_round_records_id", table_name="longitudinal_round_records")
    op.drop_table("longitudinal_round_records")

    op.drop_index("ix_longitudinal_cycles_student_topic_state", table_name="longitudinal_cycles")
    op.drop_index("ix_longitudinal_cycles_protocol_id", table_name="longitudinal_cycles")
    op.drop_index("ix_longitudinal_cycles_topic_id", table_name="longitudinal_cycles")
    op.drop_index("ix_longitudinal_cycles_student_id", table_name="longitudinal_cycles")
    op.drop_index("ix_longitudinal_cycles_id", table_name="longitudinal_cycles")
    op.drop_table("longitudinal_cycles")

    op.drop_index("ix_assessment_protocols_id", table_name="assessment_protocols")
    op.drop_table("assessment_protocols")
