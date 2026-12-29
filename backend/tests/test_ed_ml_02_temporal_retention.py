"""Tests for ED-ML-02 temporal retention adapter, leakage prevention, and saved models."""

from pathlib import Path

import numpy as np
import pytest

joblib = pytest.importorskip("joblib", reason="Optional research ML dependency; install via requirements-research.txt")

from backend.app.domain.prediction.temporal_retention_adapter import (
    EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS,
    MODEL_B_ALL_FEATURES,
    MODEL_B_BEHAVIOR_FEATURES,
    MODEL_B_TIME_FEATURES,
    TimestampedInteraction,
    assign_learner_split,
    build_causal_temporal_features,
    parse_timestamp_epoch,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = REPO_ROOT / "data" / "research" / "models" / "ed_ml_02"


def test_model_b_feature_allowlist_and_leakage_exclusion():
    assert len(MODEL_B_BEHAVIOR_FEATURES) == 14
    assert len(MODEL_B_TIME_FEATURES) == 6
    assert len(MODEL_B_ALL_FEATURES) == 20
    assert set(MODEL_B_ALL_FEATURES).isdisjoint(EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS)


def test_overlapping_events_do_not_leak_before_end_time():
    # Event 1 starts at t=0, ends at t=120 (correct=1)
    # Event 2 overlaps: starts at t=60, ends at t=90 (correct=0) -> must NOT see Event 1!
    # Event 3 starts at t=4000 (> 1h after t=90) -> MUST see both Event 1 and Event 2!
    t0 = parse_timestamp_epoch("2013-01-01 10:00:00")
    assert t0 is not None
    evs = [
        TimestampedInteraction("L1", "e1", "p1", "s1", t0, t0 + 120.0, 1, 5000.0, True, 0),
        TimestampedInteraction("L1", "e2", "p2", "s1", t0 + 60.0, t0 + 90.0, 0, 4000.0, True, 1),
        TimestampedInteraction("L1", "e3", "p3", "s1", t0 + 4000.0, t0 + 4020.0, 1, 3000.0, True, 0),
    ]
    recs, stats = build_causal_temporal_features(evs, min_elapsed_hours=1.0)
    # Event 2 had no completed prior correct, so only Event 3 is delayed-eligible
    assert stats["delayed_eligible_rows"] == 1
    assert len(recs) == 1
    r = recs[0]
    assert r["prior_skill_attempts"] == 2
    assert r["prior_skill_correct"] == 1
    assert r["prior_skill_incorrect"] == 1
    assert r["target_incorrect"] == 0


def test_learner_grouped_split_determinism_and_disjointness():
    lids = [f"learner_{i}" for i in range(200)]
    s1 = {lid: assign_learner_split(lid) for lid in lids}
    s2 = {lid: assign_learner_split(lid) for lid in lids}
    assert s1 == s2
    train_set = {k for k, v in s1.items() if v == "train"}
    val_set = {k for k, v in s1.items() if v == "val"}
    test_set = {k for k, v in s1.items() if v == "test"}
    assert train_set.isdisjoint(val_set)
    assert train_set.isdisjoint(test_set)
    assert val_set.isdisjoint(test_set)


@pytest.mark.parametrize(
    "artifact_name,n_features",
    [
        ("model_a_xgboost_protocol_b.joblib", 13),
        ("model_a_lightgbm_protocol_b.joblib", 13),
        ("model_b_logistic_regression_b2.joblib", 20),
        ("model_b_random_forest_b2.joblib", 20),
        ("model_b_xgboost_b2.joblib", 20),
        ("model_b_lightgbm_b2.joblib", 20),
    ],
)
def test_saved_ed_ml_02_models_load_and_predict_deterministically(artifact_name: str, n_features: int):
    path = MODELS_DIR / artifact_name
    assert path.exists(), f"Missing artifact: {path}"
    model = joblib.load(path)
    x = np.ones((2, n_features), dtype=np.float32)
    x[1, :] = 0.5
    p1 = model.predict_proba(x)[:, 1]
    p2 = model.predict_proba(x)[:, 1]
    np.testing.assert_allclose(p1, p2, rtol=0.0, atol=1e-7)
    assert np.all((p1 >= 0.0) & (p1 <= 1.0))
