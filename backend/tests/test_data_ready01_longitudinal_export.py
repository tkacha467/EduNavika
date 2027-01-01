"""Focused tests for DATA-READY-01 longitudinal export, deduplication, censoring, and privacy."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.domain.prediction.research_export_validator import (
    PII_FORBIDDEN_EXPORT_KEYS,
    export_pseudonymized_prospective_records,
    validate_and_deduplicate_event_sequence,
    validate_consent_and_minor_safeguards,
)


def test_consent_and_minor_safeguards_rejects_unapproved_and_synthetic() -> None:
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)

    unconsented = validate_consent_and_minor_safeguards(
        {
            "consent_status": "NOT_ASKED",
            "is_minor": True,
            "guardian_authorization_status": "PENDING",
            "minor_assent_status": "PENDING",
            "institutional_approval_verified": False,
        },
        now,
    )
    assert unconsented.eligible is False
    assert "MISSING_OR_REVOKED_CONSENT" in unconsented.reason_codes
    assert "GUARDIAN_AUTHORIZATION_REQUIRED" in unconsented.reason_codes
    assert "MINOR_ASSENT_REQUIRED" in unconsented.reason_codes
    assert "INSTITUTIONAL_APPROVAL_UNVERIFIED" in unconsented.reason_codes

    synthetic = validate_consent_and_minor_safeguards(
        {
            "is_synthetic": True,
            "consent_status": "CONSENTED",
            "is_minor": False,
            "institutional_approval_verified": True,
        },
        now,
    )
    assert synthetic.eligible is False
    assert "SYNTHETIC_RECORD_EXCLUDED" in synthetic.reason_codes


def test_event_sequence_deduplicates_and_flags_anomalies() -> None:
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    events = [
        {
            "student_id": "stu_1",
            "topic_id": "top_1",
            "event_type": "PRACTICE",
            "timestamp": now - timedelta(days=2),
            "attempt_id": "att_1",
            "idempotency_key": "idem-1",
            "correctness": True,
            "response_time_ms": 12000,
        },
        {
            "student_id": "stu_1",
            "topic_id": "top_1",
            "event_type": "PRACTICE",
            "timestamp": now - timedelta(days=2),
            "attempt_id": "att_1",
            "idempotency_key": "idem-1",
            "correctness": True,
            "response_time_ms": 12000,
        },
        {
            "student_id": "stu_1",
            "topic_id": "top_1",
            "event_type": "PRACTICE",
            "timestamp": now + timedelta(hours=1),
            "attempt_id": "att_future",
            "correctness": False,
        },
        {
            "student_id": "stu_1",
            "topic_id": "top_1",
            "event_type": "PRACTICE",
            "timestamp": now - timedelta(days=1),
            "attempt_id": "att_bad_rt",
            "correctness": True,
            "response_time_ms": -50,
        },
    ]

    audit = validate_and_deduplicate_event_sequence(events, now)
    assert len(audit.clean_events) == 1
    assert audit.duplicate_count == 1
    assert audit.temporal_anomaly_count == 1
    assert audit.invalid_outcome_count == 1


def test_pseudonymized_export_connects_to_ml_ready_contracts() -> None:
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    t0_train = now - timedelta(days=10)
    t0_test = now - timedelta(days=5)

    governance = {
        "stu_real_1": {
            "pseudonym_id": "pid_alpha_001",
            "consent_status": "CONSENTED",
            "consent_version": "v1.0",
            "institutional_approval_ref": "IRB-2027-01",
            "is_minor": True,
            "guardian_authorization_status": "AUTHORIZED",
            "minor_assent_status": "ASSENTED",
            "institutional_approval_verified": True,
            "consent_expires_at": now + timedelta(days=90),
            "approval_expires_at": now + timedelta(days=90),
            "is_synthetic": False,
        },
        "stu_real_2": {
            "pseudonym_id": "pid_beta_002",
            "consent_status": "CONSENTED",
            "consent_version": "v1.0",
            "institutional_approval_ref": "IRB-2027-01",
            "is_minor": True,
            "guardian_authorization_status": "AUTHORIZED",
            "minor_assent_status": "ASSENTED",
            "institutional_approval_verified": True,
            "consent_expires_at": now + timedelta(days=90),
            "approval_expires_at": now + timedelta(days=90),
            "is_synthetic": False,
        },
        "stu_withdrawn": {
            "consent_status": "CONSENTED",
            "withdrawn_at": now - timedelta(days=1),
            "is_minor": False,
            "institutional_approval_verified": True,
        },
    }

    events = [
        {
            "student_id": "stu_real_1",
            "topic_id": "phy_kinematics",
            "event_type": "PRACTICE",
            "timestamp": t0_train - timedelta(hours=2),
            "attempt_id": "a1",
            "correctness": True,
            "response_time_ms": 15000,
        },
        {
            "student_id": "stu_real_1",
            "topic_id": "phy_kinematics",
            "event_type": "DELAYED_RECALL",
            "timestamp": t0_train + timedelta(days=3),
            "attempt_id": "a2_post_t0",
            "correctness": False,
            "response_time_ms": 20000,
        },
        {
            "student_id": "stu_real_2",
            "topic_id": "chem_bonding",
            "event_type": "PRACTICE",
            "timestamp": t0_test - timedelta(hours=1),
            "attempt_id": "b1",
            "correctness": True,
            "response_time_ms": 10000,
        },
    ]

    episodes = [
        {
            "student_id": "stu_real_1",
            "topic_id": "phy_kinematics",
            "split": "train",
            "prediction_timestamp": t0_train,
            "assessment_timestamp": t0_train + timedelta(days=3),
            "has_baseline_mastery": True,
            "horizon_hours": 72.0,
            "censoring_status": "OBSERVED",
            "y_true": 1,
        },
        {
            "student_id": "stu_real_2",
            "topic_id": "chem_bonding",
            "split": "test",
            "prediction_timestamp": t0_test,
            "assessment_timestamp": None,
            "has_baseline_mastery": True,
            "horizon_hours": 168.0,
            "censoring_status": "RIGHT_CENSORED",
            "y_true": None,
        },
        {
            "student_id": "stu_withdrawn",
            "topic_id": "math_calc",
            "split": "test",
            "prediction_timestamp": t0_test,
            "assessment_timestamp": t0_test + timedelta(days=7),
            "has_baseline_mastery": True,
            "horizon_hours": 168.0,
            "censoring_status": "OBSERVED",
            "y_true": 0,
        },
    ]

    bundle = export_pseudonymized_prospective_records(
        episodes=episodes,
        governance_by_student=governance,
        events=events,
        reference_time_utc=now,
        min_required_observations=1,
    )

    assert len(bundle.exported_rows) == 2
    assert len(bundle.excluded_episodes) == 1
    assert "CONSENT_WITHDRAWN" in bundle.excluded_episodes[0]["reason_codes"]

    for row in bundle.exported_rows:
        assert PII_FORBIDDEN_EXPORT_KEYS.isdisjoint(row.keys())
    assert bundle.exported_rows[0]["prior_skill_attempts"] == 1
    assert bundle.exported_rows[0]["prior_skill_correct"] == 1
    assert bundle.feature_integrity.valid is True
    assert bundle.eligibility_summary.eligible_observed == 1
    assert bundle.eligibility_summary.right_censored == 1
    assert bundle.eligibility_summary.sufficient_for_scientific_validation is True
