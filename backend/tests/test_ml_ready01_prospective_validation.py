"""Focused engineering tests for ML-READY-01 prospective validation utilities."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.domain.prediction.horizon_research_contract import PredictionContractType
from backend.app.domain.prediction.prospective_validation import (
    audit_prospective_feature_integrity,
    compare_revision_policies,
    compute_validation_metrics,
    evaluate_activation_gate,
    evaluate_dataset_eligibility,
    evaluate_subgroup_performance,
)
from backend.app.domain.prediction.temporal_retention_adapter import MODEL_B_ALL_FEATURES


def test_prospective_feature_integrity_rejects_post_cutoff_and_leakage() -> None:
    now = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
    records = [
        {
            "learner_research_id": "lrn_1",
            "split": "train",
            "prediction_timestamp": now,
            "assessment_timestamp": now + timedelta(days=3),
            "feature_timestamps": {"prior_skill_accuracy": now - timedelta(hours=1)},
        },
        {
            "learner_research_id": "lrn_1",
            "split": "test",
            "prediction_timestamp": now - timedelta(days=1),
            "assessment_timestamp": now + timedelta(days=1),
            "feature_timestamps": {"prior_skill_accuracy": now},
        },
    ]

    result = audit_prospective_feature_integrity(
        feature_names=MODEL_B_ALL_FEATURES,
        records=records,
        contract_type=PredictionContractType.PROSPECTIVE_HORIZON,
        enforce_temporal_split=True,
    )
    assert result.valid is False
    assert set(result.disallowed_features) == {
        "intervening_other_attempts",
        "is_same_item_as_last_skill",
    }
    assert result.temporal_violations == 1
    assert result.learner_overlap_count == 1
    assert result.split_temporal_violations == 1


def test_prospective_feature_integrity_passes_clean_18f_disjoint_records() -> None:
    now = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
    clean_features = [
        f
        for f in MODEL_B_ALL_FEATURES
        if f not in {"intervening_other_attempts", "is_same_item_as_last_skill"}
    ]
    records = [
        {
            "learner_research_id": "lrn_a",
            "split": "train",
            "prediction_timestamp": now,
            "assessment_timestamp": now + timedelta(days=7),
            "feature_timestamps": {"prior_skill_accuracy": now},
        },
        {
            "learner_research_id": "lrn_b",
            "split": "test",
            "prediction_timestamp": now + timedelta(days=1),
            "assessment_timestamp": now + timedelta(days=8),
            "feature_timestamps": {"prior_skill_accuracy": now + timedelta(days=1)},
        },
    ]

    result = audit_prospective_feature_integrity(
        feature_names=clean_features,
        records=records,
        contract_type=PredictionContractType.PROSPECTIVE_HORIZON,
        enforce_temporal_split=True,
    )
    assert result.valid is True
    assert result.errors == ()


def test_dataset_eligibility_handles_censoring_and_synthetic_exclusion() -> None:
    synthetic_only = [
        {
            "consented": True,
            "is_synthetic": True,
            "has_baseline_mastery": True,
            "horizon_hours": 72.0,
            "censoring_status": "OBSERVED",
            "y_true": 1,
        }
    ]
    summary = evaluate_dataset_eligibility(synthetic_only, min_required_observations=1)
    assert summary.unconsented_excluded == 1
    assert summary.eligible_observed == 0
    assert summary.sufficient_for_scientific_validation is False

    mixed = [
        {
            "consented": True,
            "is_synthetic": False,
            "has_baseline_mastery": True,
            "horizon_hours": 72.0,
            "censoring_status": "OBSERVED",
            "y_true": 0,
        },
        {
            "consented": True,
            "is_synthetic": False,
            "has_baseline_mastery": True,
            "horizon_hours": 168.0,
            "censoring_status": "RIGHT_CENSORED",
            "y_true": None,
        },
        {
            "consented": True,
            "is_synthetic": False,
            "has_baseline_mastery": True,
            "horizon_hours": 168.0,
            "censoring_status": "INTERVENING_PRACTICE",
            "y_true": 0,
        },
    ]
    mixed_summary = evaluate_dataset_eligibility(mixed, min_required_observations=1)
    assert mixed_summary.eligible_observed == 1
    assert mixed_summary.right_censored == 1
    assert mixed_summary.intervening_practice_excluded == 1
    assert mixed_summary.sufficient_for_scientific_validation is True


def test_metrics_subgroups_policy_comparison_and_activation_gate() -> None:
    records = [
        {"subject": "Physics", "y_true": 1, "y_prob": 0.85},
        {"subject": "Physics", "y_true": 0, "y_prob": 0.15},
        {"subject": "Chemistry", "y_true": 1, "y_prob": 0.75},
        {"subject": "Chemistry", "y_true": 0, "y_prob": 0.25},
    ]
    overall = compute_validation_metrics(
        [r["y_true"] for r in records],
        [r["y_prob"] for r in records],
    )
    assert overall["roc_auc"] == 1.0
    assert overall["brier"] < 0.05

    subgroups = evaluate_subgroup_performance(records, "subject")
    assert set(subgroups.keys()) == {"Chemistry", "Physics"}
    assert subgroups["Physics"]["roc_auc"] == 1.0

    policy_cmp = compare_revision_policies(
        baseline_records=[{"recall_failed": 1, "completed": 1, "study_minutes": 45.0}],
        candidate_records=[{"recall_failed": 0, "completed": 1, "study_minutes": 30.0}],
    )
    assert policy_cmp["failure_rate_delta"] == -1.0
    assert policy_cmp["mean_minutes_delta"] == -15.0

    now = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
    clean_features = [
        f
        for f in MODEL_B_ALL_FEATURES
        if f not in {"intervening_other_attempts", "is_same_item_as_last_skill"}
    ]
    integrity = audit_prospective_feature_integrity(
        feature_names=clean_features,
        records=[{"learner_research_id": "a", "split": "test", "prediction_timestamp": now}],
    )
    blocked_eligibility = evaluate_dataset_eligibility([], min_required_observations=200)
    gate = evaluate_activation_gate(
        eligibility=blocked_eligibility,
        integrity=integrity,
        metrics=overall,
        baseline_roc_auc=0.65,
        subgroup_metrics=subgroups,
    )
    assert gate["approved_for_shadow_or_trial"] is False
    assert any("Insufficient consented longitudinal observations" in r for r in gate["blocking_reasons"])
