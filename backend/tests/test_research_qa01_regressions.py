"""Focused regression tests for RESEARCH-QA-01 methodological, privacy, and metric hardening."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.app.domain.prediction.horizon_research_contract import PredictionContractType
from backend.app.domain.prediction.prospective_validation import (
    audit_prospective_feature_integrity,
    compare_revision_policies,
    compute_validation_metrics,
    evaluate_activation_gate,
    evaluate_dataset_eligibility,
    evaluate_subgroup_performance,
)
from backend.app.domain.prediction.research_export_validator import (
    contains_nested_pii,
    pseudonymize_student_id,
    validate_consent_and_minor_safeguards,
    validate_export_row_allowlist,
)


def test_target_leakage_prefixes_and_val_test_inversion_detected() -> None:
    now = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
    records = [
        {
            "learner_research_id": "l1",
            "split": "train",
            "prediction_timestamp": now,
            "feature_timestamps": {"f": None},
        },
        {
            "learner_research_id": "l2",
            "split": "val",
            "prediction_timestamp": now - timedelta(hours=2),
            "feature_timestamps": {"f": now - timedelta(hours=3)},
        },
    ]
    res = audit_prospective_feature_integrity(
        feature_names=["prior_skill_accuracy", "target_next", "r4_score", "future_gap"],
        records=records,
        contract_type=PredictionContractType.PROSPECTIVE_HORIZON,
        enforce_temporal_split=True,
    )
    assert res.valid is False
    assert set(res.leaky_columns) == {"future_gap", "r4_score", "target_next"}
    assert res.temporal_violations == 1
    assert res.split_temporal_violations == 1


def test_privacy_allowlist_nested_pii_and_hmac_pseudonymization() -> None:
    with pytest.raises(ValueError):
        pseudonymize_student_id("stu_1", "short")
    with pytest.raises(ValueError):
        pseudonymize_student_id("stu_1", "edunavika_research_v1")

    pid = pseudonymize_student_id("stu_1", "strong_research_hmac_secret_key_2027")
    assert len(pid) == 24
    assert "stu_1" not in pid

    assert contains_nested_pii({"nested": {"contact": "student@example.com"}}) is True
    assert contains_nested_pii({"nested": [{"student_id": "123"}]}) is True

    with pytest.raises(ValueError):
        validate_export_row_allowlist({"learner_research_id": pid, "unexpected_col": 1})


def test_missing_consent_metadata_fails_closed() -> None:
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    res = validate_consent_and_minor_safeguards(
        {
            "consent_status": "CONSENTED",
            "is_minor": False,
            "institutional_approval_verified": True,
        },
        now,
    )
    assert res.eligible is False
    assert "MISSING_CONSENT_VERSION" in res.reason_codes
    assert "MISSING_INSTITUTIONAL_APPROVAL_REF" in res.reason_codes
    assert "MISSING_CONSENT_EXPIRY" in res.reason_codes
    assert "MISSING_APPROVAL_EXPIRY" in res.reason_codes


def test_metrics_edge_cases_small_subgroups_and_observational_policy_guard() -> None:
    with pytest.raises(ValueError):
        compute_validation_metrics([], [])
    with pytest.raises(ValueError):
        compute_validation_metrics([1, 0], [0.5, float("nan")])

    single_class = compute_validation_metrics([1, 1, 1], [0.8, 0.7, 0.9])
    assert single_class["single_class"] is True
    assert single_class["roc_auc"] is None

    subgroups = evaluate_subgroup_performance(
        [{"subject": "Physics", "y_true": 1, "y_prob": 0.9}, {"subject": "Physics", "y_true": 0, "y_prob": 0.1}],
        group_key="subject",
        min_subgroup_n=30,
    )
    assert subgroups["Physics"]["insufficient_sample"] is True

    now = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
    eligibility = evaluate_dataset_eligibility(
        [
            {
                "consented": True,
                "is_synthetic": False,
                "has_baseline_mastery": True,
                "horizon_hours": 72.0,
                "censoring_status": "OBSERVED",
                "intervening_practice_count": 2,
                "y_true": 0,
            }
        ],
        min_required_observations=1,
    )
    assert eligibility.intervening_practice_excluded == 1
    assert eligibility.eligible_observed == 0

    integrity = audit_prospective_feature_integrity(
        feature_names=["prior_skill_accuracy"],
        records=[{"learner_research_id": "a", "split": "test", "prediction_timestamp": now}],
    )
    gate = evaluate_activation_gate(
        eligibility=eligibility,
        integrity=integrity,
        metrics={"roc_auc": 0.75, "ece10": 0.01},
        baseline_roc_auc=0.65,
        subgroup_metrics=subgroups,
    )
    assert gate["approved_for_shadow_or_trial"] is False
    assert any("insufficient sample size" in r for r in gate["blocking_reasons"])

    obs_cmp = compare_revision_policies(
        baseline_records=[{"recall_failed": 1, "completed": 1, "study_minutes": 40.0}],
        candidate_records=[{"recall_failed": 0, "completed": 1, "study_minutes": 30.0}],
    )
    assert obs_cmp["is_causal_evidence"] is False
    assert "OBSERVATIONAL_COMPARISON_NOT_CAUSAL" in obs_cmp["methodological_warning"]
