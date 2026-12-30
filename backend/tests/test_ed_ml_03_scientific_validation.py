import pytest
"""Tests for ED-ML-03 isolated ResearchInferenceService, OOD, schema, and checksum guards."""

import math
from dataclasses import replace

from backend.app.domain.prediction.research_inference_service import (
    MODEL_A_FEATURES,
    RESEARCH_MODEL_REGISTRY,
    ApplicabilityState,
    ResearchInferenceService,
)
from backend.app.domain.prediction.temporal_retention_adapter import MODEL_B_ALL_FEATURES


def _valid_model_a_features():
    return {
        "prior_skill_attempts": 5.0,
        "prior_skill_correct": 4.0,
        "prior_skill_incorrect": 1.0,
        "prior_skill_accuracy": 0.8,
        "prior_skill_accuracy_is_missing": 0.0,
        "prior_skill_ewma_accuracy": 0.82,
        "prior_skill_hint_count": 0.0,
        "prior_skill_hint_rate": 0.0,
        "prior_mean_response_time_ms": 8000.0,
        "prior_rt_is_missing": 0.0,
        "steps_since_last_skill_practice": 2.0,
        "prior_global_attempts": 20.0,
        "prior_global_accuracy": 0.78,
    }


def _valid_model_b_features():
    return {
        "prior_skill_attempts": 6.0,
        "prior_skill_correct": 4.0,
        "prior_skill_incorrect": 2.0,
        "prior_skill_accuracy": 0.67,
        "prior_skill_ewma_accuracy": 0.70,
        "prior_skill_consecutive_correct": 2.0,
        "prior_skill_hint_rate": 0.17,
        "prior_mean_response_time_ms": 10000.0,
        "prior_rt_is_missing": 0.0,
        "prior_global_attempts": 25.0,
        "prior_global_accuracy": 0.68,
        "intervening_other_attempts": 3.0,
        "is_same_item_as_last_skill": 0.0,
        "prior_skill_practice_frequency_per_day": 1.5,
        "elapsed_hours_since_last_skill": 24.0,
        "log1p_elapsed_hours_since_last_skill": math.log1p(24.0),
        "elapsed_hours_since_last_skill_correct": 24.0,
        "log1p_elapsed_hours_since_last_skill_correct": math.log1p(24.0),
        "prior_mean_gap_hours": 18.0,
        "prior_gap_std_hours": 6.0,
    }


@pytest.mark.local_model
def test_model_a_and_b_research_inference_with_explanations():
    svc = ResearchInferenceService()

    res_a = svc.predict("model_a_lightgbm_v1", _valid_model_a_features(), include_explanation=True)
    assert res_a.applicability_status == ApplicabilityState.RESEARCH_ONLY
    assert res_a.research_only is True
    assert 0.0 <= res_a.probability_incorrect <= 1.0
    assert res_a.explanation_top_features is not None and len(res_a.explanation_top_features) == 5

    res_b = svc.predict("model_b_lightgbm_v1", _valid_model_b_features(), include_explanation=True)
    assert res_b.applicability_status == ApplicabilityState.RESEARCH_ONLY
    assert res_b.supported_horizon_hours == 2160.0
    assert 0.0 <= res_b.probability_incorrect <= 1.0
    assert res_b.explanation_top_features is not None and len(res_b.explanation_top_features) == 5


def test_schema_missing_and_non_finite_feature_rejection():
    svc = ResearchInferenceService()
    feats = _valid_model_b_features()
    del feats[MODEL_B_ALL_FEATURES[-1]]
    assert svc.predict("model_b_lightgbm_v1", feats).applicability_status == ApplicabilityState.UNSUPPORTED_FEATURES

    feats2 = _valid_model_b_features()
    feats2["prior_skill_accuracy"] = float("nan")
    assert svc.predict("model_b_lightgbm_v1", feats2).applicability_status == ApplicabilityState.UNSUPPORTED_FEATURES

    assert (
        svc.predict("model_b_lightgbm_v1", _valid_model_b_features(), schema_version="9.9.9").applicability_status
        == ApplicabilityState.UNSUPPORTED_FEATURES
    )


def test_insufficient_history_and_ood_detection():
    svc = ResearchInferenceService()
    low_hist = _valid_model_b_features()
    low_hist["prior_skill_attempts"] = 1.0
    assert svc.predict("model_b_lightgbm_v1", low_hist).applicability_status == ApplicabilityState.INSUFFICIENT_HISTORY

    ood_hi = _valid_model_b_features()
    ood_hi["elapsed_hours_since_last_skill"] = 5000.0
    assert svc.predict("model_b_lightgbm_v1", ood_hi).applicability_status == ApplicabilityState.OUT_OF_DISTRIBUTION

    ood_lo = _valid_model_b_features()
    ood_lo["elapsed_hours_since_last_skill"] = 0.25
    assert svc.predict("model_b_lightgbm_v1", ood_lo).applicability_status == ApplicabilityState.OUT_OF_DISTRIBUTION


def test_checksum_mismatch_refuses_model_load(monkeypatch):
    svc = ResearchInferenceService()
    bad_spec = replace(RESEARCH_MODEL_REGISTRY["model_a_lightgbm_v1"], expected_sha256="0" * 64)
    monkeypatch.setitem(RESEARCH_MODEL_REGISTRY, "model_a_lightgbm_v1", bad_spec)
    res = svc.predict("model_a_lightgbm_v1", _valid_model_a_features())
    assert res.applicability_status == ApplicabilityState.MODEL_UNAVAILABLE
    assert res.probability_incorrect is None
