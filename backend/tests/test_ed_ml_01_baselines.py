"""Tests for ED-ML-01 leakage-safe sequential performance prediction baselines (Model A)."""

from pathlib import Path

import numpy as np
import pytest

joblib = pytest.importorskip("joblib", reason="Optional research ML dependency; install via requirements-research.txt")


REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = REPO_ROOT / "data" / "research" / "models" / "ed_ml_01"

ALLOWLIST_FEATURES = [
    "prior_skill_attempts",
    "prior_skill_correct",
    "prior_skill_incorrect",
    "prior_skill_accuracy",
    "prior_skill_accuracy_is_missing",
    "prior_skill_ewma_accuracy",
    "prior_skill_hint_count",
    "prior_skill_hint_rate",
    "prior_mean_response_time_ms",
    "prior_rt_is_missing",
    "steps_since_last_skill_practice",
    "prior_global_attempts",
    "prior_global_accuracy",
]

FORBIDDEN_LEAKY_FEATURES = {
    "correct",
    "target_incorrect",
    "ms_first_response",
    "hint_count",
    "attempt_count",
    "bottom_hint",
    "first_action",
    "overlap_time",
    "post_attempt_correct",
    "elapsed_hours_since_last_skill_practice",
}


def test_allowlist_excludes_all_post_cutoff_and_time_features():
    assert len(ALLOWLIST_FEATURES) == 13
    assert set(ALLOWLIST_FEATURES).isdisjoint(FORBIDDEN_LEAKY_FEATURES)


@pytest.mark.parametrize(
    "artifact_name",
    [
        "logistic_regression_protocol_b.joblib",
        "random_forest_protocol_b.joblib",
    ],
)
def test_saved_protocol_b_model_loads_and_predicts_deterministically(artifact_name: str):
    artifact_path = MODELS_DIR / artifact_name
    assert artifact_path.exists(), f"Missing model artifact: {artifact_path}"

    model = joblib.load(artifact_path)
    assert model.n_features_in_ == len(ALLOWLIST_FEATURES)

    # Two synthetic pre-cutoff feature vectors: struggling learner vs strong learner
    x_sample = np.array(
        [
            [5.0, 1.0, 4.0, 0.20, 0.0, 0.25, 3.0, 0.60, 18000.0, 0.0, 4.0, 15.0, 0.30],
            [12.0, 11.0, 1.0, 0.92, 0.0, 0.94, 0.0, 0.00, 6500.0, 0.0, 1.0, 40.0, 0.90],
        ],
        dtype=np.float64,
    )

    probs_1 = model.predict_proba(x_sample)[:, 1]
    probs_2 = model.predict_proba(x_sample)[:, 1]

    np.testing.assert_allclose(probs_1, probs_2, rtol=0.0, atol=1e-12)
    assert np.all((probs_1 >= 0.0) & (probs_1 <= 1.0))
    # Struggling learner should have higher predicted unsuccessful-response probability
    assert probs_1[0] > probs_1[1]
