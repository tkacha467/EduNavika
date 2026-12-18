"""
Longitudinal Five-Round Assessment Persistence Models (Phase E.2).

Separates operational lifecycle state, research observation quality,
intervention exposure tracking, and pseudonymized research identity.
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.app.core.database import Base
from backend.app.models.core_models import BaseModelMixin

__all__ = [
    "AssessmentProtocol",
    "LongitudinalCycle",
    "LongitudinalRoundRecord",
    "RoundItemAssignment",
    "InterventionExposure",
    "ResearchPseudonym",
    "ResearchApprovalRecord",
]


class AssessmentProtocol(BaseModelMixin, Base):
    """Immutable versioned configuration for five-round longitudinal cycles."""

    __tablename__ = "assessment_protocols"
    __table_args__ = (
        UniqueConstraint("version", name="uq_assessment_protocol_version"),
        CheckConstraint("r1_item_count > 0", name="ck_protocol_r1_items_pos"),
        CheckConstraint("r3_item_count > 0", name="ck_protocol_r3_items_pos"),
        CheckConstraint("r4_item_count > 0", name="ck_protocol_r4_items_pos"),
        CheckConstraint("r5_item_count > 0", name="ck_protocol_r5_items_pos"),
        CheckConstraint("r2_min_practice_attempts >= 1", name="ck_protocol_r2_min_attempts"),
        CheckConstraint(
            "r3_mastery_threshold >= 0.0 AND r3_mastery_threshold <= 1.0",
            name="ck_protocol_r3_threshold_range",
        ),
        CheckConstraint(
            "r4_min_delay_hours > 0 AND r4_min_delay_hours <= r4_target_delay_hours AND r4_target_delay_hours <= r4_max_delay_hours",
            name="ck_protocol_r4_window_order",
        ),
        CheckConstraint(
            "r5_min_delay_hours > 0 AND r5_min_delay_hours <= r5_target_delay_hours AND r5_target_delay_hours <= r5_max_delay_hours",
            name="ck_protocol_r5_window_order",
        ),
        CheckConstraint(
            "r4_max_delay_hours <= r5_min_delay_hours",
            name="ck_protocol_r4_before_r5",
        ),
    )

    version = Column(String(50), nullable=False)
    name = Column(String(120), nullable=False)
    is_active = Column(Boolean, default=True, server_default="1", nullable=False)
    is_immutable_locked = Column(Boolean, default=False, server_default="0", nullable=False)

    r1_item_count = Column(Integer, default=5, server_default="5", nullable=False)
    r3_item_count = Column(Integer, default=5, server_default="5", nullable=False)
    r4_item_count = Column(Integer, default=5, server_default="5", nullable=False)
    r5_item_count = Column(Integer, default=5, server_default="5", nullable=False)

    r2_min_practice_attempts = Column(Integer, default=3, server_default="3", nullable=False)
    r2_require_completed_event = Column(Boolean, default=True, server_default="1", nullable=False)

    r3_mastery_threshold = Column(Float, default=0.60, server_default="0.6", nullable=False)

    r4_min_delay_hours = Column(Integer, default=120, server_default="120", nullable=False)
    r4_target_delay_hours = Column(Integer, default=168, server_default="168", nullable=False)
    r4_max_delay_hours = Column(Integer, default=240, server_default="240", nullable=False)

    r5_min_delay_hours = Column(Integer, default=432, server_default="432", nullable=False)
    r5_target_delay_hours = Column(Integer, default=504, server_default="504", nullable=False)
    r5_max_delay_hours = Column(Integer, default=672, server_default="672", nullable=False)

    question_selection_policy = Column(
        String(64), default="DISJOINT_UNSEEN_FIRST", server_default="DISJOINT_UNSEEN_FIRST", nullable=False
    )
    scoring_policy = Column(
        String(64), default="NORMALIZED_BINARY_NO_NEGATIVE", server_default="NORMALIZED_BINARY_NO_NEGATIVE", nullable=False
    )
    config_digest = Column(String(64), nullable=False)

    cycles = relationship("LongitudinalCycle", back_populates="protocol")


class LongitudinalCycle(BaseModelMixin, Base):
    """Student-topic learning episode governed by a specific AssessmentProtocol."""

    __tablename__ = "longitudinal_cycles"
    __table_args__ = (
        UniqueConstraint("active_lock_key", name="uq_longitudinal_cycle_active_lock"),
        CheckConstraint("current_round >= 1 AND current_round <= 5", name="ck_cycle_current_round_range"),
        Index("ix_longitudinal_cycles_student_topic_state", "student_id", "topic_id", "lifecycle_state"),
    )

    student_id = Column(String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(String(36), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    protocol_id = Column(
        String(36), ForeignKey("assessment_protocols.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    lifecycle_state = Column(String(32), default="NOT_STARTED", server_default="NOT_STARTED", nullable=False)
    current_round = Column(Integer, default=1, server_default="1", nullable=False)
    active_lock_key = Column(String(80), nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=True)
    r3_prediction_cutoff_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    withdrawn_at = Column(DateTime(timezone=True), nullable=True)
    withdrawal_reason = Column(String(255), nullable=True)

    research_eligible = Column(Boolean, nullable=True)
    research_eligibility_reason = Column(String(120), nullable=True)
    version = Column(Integer, default=1, server_default="1", nullable=False)

    protocol = relationship("AssessmentProtocol", back_populates="cycles")
    rounds = relationship("LongitudinalRoundRecord", back_populates="cycle", cascade="all, delete-orphan")
    interventions = relationship("InterventionExposure", back_populates="cycle", cascade="all, delete-orphan")


class LongitudinalRoundRecord(BaseModelMixin, Base):
    """Server-authoritative round state, scheduling window, and observation validity."""

    __tablename__ = "longitudinal_round_records"
    __table_args__ = (
        UniqueConstraint("cycle_id", "round_number", name="uq_round_record_cycle_round"),
        CheckConstraint("round_number >= 1 AND round_number <= 5", name="ck_round_number_range"),
        CheckConstraint("expected_item_count >= 0", name="ck_round_expected_items_nonneg"),
        CheckConstraint("observed_item_count >= 0", name="ck_round_observed_items_nonneg"),
        CheckConstraint("correct_count >= 0", name="ck_round_correct_count_nonneg"),
        CheckConstraint(
            "normalized_score IS NULL OR (normalized_score >= 0.0 AND normalized_score <= 1.0)",
            name="ck_round_normalized_score_range",
        ),
        CheckConstraint(
            "assessment_duration_seconds IS NULL OR assessment_duration_seconds >= 0",
            name="ck_round_assess_duration_nonneg",
        ),
        CheckConstraint(
            "active_practice_duration_seconds IS NULL OR active_practice_duration_seconds >= 0",
            name="ck_round_practice_duration_nonneg",
        ),
        Index("ix_round_records_schedule_lookup", "lifecycle_state", "available_at", "expires_at"),
    )

    cycle_id = Column(
        String(36), ForeignKey("longitudinal_cycles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    round_number = Column(Integer, nullable=False)
    round_type = Column(String(32), nullable=False)
    lifecycle_state = Column(String(32), default="NOT_STARTED", server_default="NOT_STARTED", nullable=False)
    observation_validity = Column(String(32), default="PENDING", server_default="PENDING", nullable=False)
    outcome_available = Column(Boolean, default=False, server_default="0", nullable=False)
    eligibility_reason_code = Column(String(120), nullable=True)

    scheduled_delay_hours = Column(Float, nullable=True)
    actual_delay_hours = Column(Float, nullable=True)
    available_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)

    assessment_duration_seconds = Column(Integer, nullable=True)
    active_practice_duration_seconds = Column(Integer, nullable=True)

    expected_item_count = Column(Integer, default=0, server_default="0", nullable=False)
    observed_item_count = Column(Integer, default=0, server_default="0", nullable=False)
    correct_count = Column(Integer, default=0, server_default="0", nullable=False)
    normalized_score = Column(Float, nullable=True)

    intervening_practice_count = Column(Integer, default=0, server_default="0", nullable=False)
    intervening_revision_count = Column(Integer, default=0, server_default="0", nullable=False)
    r4_retrieval_occurred = Column(Boolean, nullable=True)

    submission_idempotency_key = Column(String(128), nullable=True)
    version = Column(Integer, default=1, server_default="1", nullable=False)

    cycle = relationship("LongitudinalCycle", back_populates="rounds")
    item_assignments = relationship(
        "RoundItemAssignment", back_populates="round_record", cascade="all, delete-orphan"
    )


class RoundItemAssignment(BaseModelMixin, Base):
    """Immutable item assignment and response snapshot for reproducible scoring."""

    __tablename__ = "round_item_assignments"
    __table_args__ = (
        UniqueConstraint("round_record_id", "question_id", name="uq_round_item_question"),
        UniqueConstraint("round_record_id", "item_order", name="uq_round_item_order"),
        CheckConstraint("item_order >= 1", name="ck_round_item_order_pos"),
        CheckConstraint("prior_exposure_count >= 0", name="ck_round_item_prior_exp_nonneg"),
        CheckConstraint(
            "response_time_ms IS NULL OR response_time_ms >= 0",
            name="ck_round_item_rt_nonneg",
        ),
        Index("ix_round_item_question_lookup", "question_id", "assigned_at"),
    )

    round_record_id = Column(
        String(36), ForeignKey("longitudinal_round_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id = Column(String(36), ForeignKey("mcq_questions.id", ondelete="RESTRICT"), nullable=False)
    question_version = Column(String(64), nullable=False)
    content_snapshot_json = Column(JSON, nullable=False)
    scoring_version = Column(String(32), default="v1_binary", server_default="v1_binary", nullable=False)

    item_order = Column(Integer, nullable=False)
    prior_exposure_count = Column(Integer, default=0, server_default="0", nullable=False)
    assigned_at = Column(DateTime(timezone=True), nullable=False)

    selected_option = Column(String(1), nullable=True)
    is_correct = Column(Boolean, nullable=True)
    score_awarded = Column(Float, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    hint_used = Column(Boolean, default=False, server_default="0", nullable=False)
    exposure_metadata_json = Column(JSON, nullable=True)
    answered_at = Column(DateTime(timezone=True), nullable=True)
    is_locked = Column(Boolean, default=False, server_default="0", nullable=False)

    round_record = relationship("LongitudinalRoundRecord", back_populates="item_assignments")


class InterventionExposure(BaseModelMixin, Base):
    """Tracks same-topic learning, revision, and retrieval exposures across a cycle."""

    __tablename__ = "intervention_exposures"
    __table_args__ = (
        UniqueConstraint("dedup_key", name="uq_intervention_exposure_dedup"),
        Index("ix_intervention_cycle_time", "cycle_id", "occurred_at"),
    )

    cycle_id = Column(
        String(36), ForeignKey("longitudinal_cycles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = Column(String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(String(36), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)

    intervention_type = Column(String(40), nullable=False)
    occurred_at = Column(DateTime(timezone=True), nullable=False)
    learning_event_id = Column(String(36), ForeignKey("learning_events.id", ondelete="SET NULL"), nullable=True)
    source_system = Column(String(64), nullable=False)
    source_reference_id = Column(String(128), nullable=True)
    dedup_key = Column(String(160), nullable=False)
    exposure_details_json = Column(JSON, nullable=True)

    cycle = relationship("LongitudinalCycle", back_populates="interventions")


class ResearchPseudonym(BaseModelMixin, Base):
    """Restricted operational-to-research identity mapping and consent state."""

    __tablename__ = "research_pseudonyms"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_research_pseudonym_student"),
        UniqueConstraint("pseudonym_id", name="uq_research_pseudonym_pid"),
        Index("ix_research_pseudonyms_pid", "pseudonym_id"),
    )

    student_id = Column(String(36), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False)
    pseudonym_id = Column(String(36), nullable=False)
    consent_status = Column(String(24), default="NOT_ASKED", server_default="NOT_ASKED", nullable=False)
    consent_version = Column(String(32), nullable=True)
    guardian_authorization_status = Column(
        String(32), default="NOT_REQUIRED_OR_PENDING", server_default="NOT_REQUIRED_OR_PENDING", nullable=False
    )
    minor_assent_status = Column(String(32), nullable=True)
    institutional_approval_ref = Column(String(120), nullable=True)
    authorized_protocol_version = Column(String(50), nullable=True)
    consented_at = Column(DateTime(timezone=True), nullable=True)
    consent_expires_at = Column(DateTime(timezone=True), nullable=True)
    approval_expires_at = Column(DateTime(timezone=True), nullable=True)
    withdrawn_at = Column(DateTime(timezone=True), nullable=True)


class ResearchApprovalRecord(BaseModelMixin, Base):
    """Version-bound institutional/ethics research approval record (Sprint 8E)."""

    __tablename__ = "research_approval_records"
    __table_args__ = (
        UniqueConstraint("approval_ref", "protocol_version", name="uq_research_approval_ref_protocol"),
        Index("ix_research_approval_ref", "approval_ref"),
        Index("ix_research_approval_status", "verification_status"),
    )

    approval_ref = Column(String(120), nullable=False)
    protocol_version = Column(String(50), nullable=False)
    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True)
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_until = Column(DateTime(timezone=True), nullable=False)
    verification_status = Column(String(24), default="PENDING", server_default="PENDING", nullable=False)
    verified_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)
