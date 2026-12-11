"""
Focused tests for Sprint 3 Batch 5 — Core ML Engineering Foundation (Software Validation Only).
"""

from __future__ import annotations

import json
import pytest

from backend.app.domain.ml import (
    DeploymentEligibility,
    EmptyAuthorizedDatasetError,
    LogisticRegressionBaseline,
    MedianStandardScaler,
    ModelArtifactManifest,
    TrainingDataClassification,
    assert_no_leakage_columns,
    evaluate_binary_classifier,
    load_model_artifact,
    run_baseline_experiment,
    save_model_artifact,
    verify_dataset_schema,
)
from backend.app.domain.prediction.longitudinal_contracts import MODEL_FEATURE_COLUMNS


def _make_synthetic_row(idx: int, label: int) -> dict:
    row = {col: 0.0 for col in MODEL_FEATURE_COLUMNS}
    row["r3_immediate_accuracy"] = 0.85 if label == 0 else 0.62
    row["prior_topic_accuracy"] = 0.80 if label == 0 else 0.55
    row["scheduled_r4_target_delay_hours"] = 168.0
    row["r4_delayed_recall_failure"] = label
    return row


def test_fail_closed_empty_dataset_and_leakage_guard():
    with pytest.raises(EmptyAuthorizedDatasetError):
        verify_dataset_schema([])

    with pytest.raises(ValueError, match="Forbidden or unallowlisted"):
        assert_no_leakage_columns(["r3_immediate_accuracy", "actual_r4_elapsed_delay_hours"])

    with pytest.raises(ValueError, match="Forbidden or unallowlisted"):
        assert_no_leakage_columns(["r3_immediate_accuracy", "student_id"])


def test_baseline_pipeline_single_class_and_artifact_governance(tmp_path):
    train_rows = [_make_synthetic_row(i, i % 2) for i in range(20)]
    test_rows = [_make_synthetic_row(i, i % 2) for i in range(10)]

    exp = run_baseline_experiment(
        train_rows=train_rows,
        test_rows=test_rows,
        data_classification=TrainingDataClassification.SYNTHETIC_SOFTWARE_FIXTURE,
    )
    assert set(exp["results"].keys()) == {
        "DummyClassifier",
        "LogisticRegression",
        "DeterministicDecayBaseline",
    }
    lr_metrics = exp["results"]["LogisticRegression"]
    assert lr_metrics["sample_count"] == 10
    assert lr_metrics["roc_auc"] is not None
    assert lr_metrics["brier_score"] is not None

    # Synthetic models can NEVER become DEPLOYMENT_ELIGIBLE
    forced = ModelArtifactManifest(
        model_id="test",
        model_version="0.1",
        model_type="LogisticRegression",
        dataset_fingerprint="abc",
        feature_columns=list(MODEL_FEATURE_COLUMNS),
        training_data_classification=TrainingDataClassification.SYNTHETIC_SOFTWARE_FIXTURE.value,
        deployment_eligibility=DeploymentEligibility.DEPLOYMENT_ELIGIBLE.value,
    )
    assert forced.deployment_eligibility == DeploymentEligibility.TEST_ONLY.value

    # Single-class & empty partition handling without fabricated metrics
    import numpy as np

    sc_eval = evaluate_binary_classifier(np.array([1, 1, 1]), np.array([0.8, 0.7, 0.9]))
    assert sc_eval["single_class"] is True
    assert sc_eval["roc_auc"] is None
    assert sc_eval["pr_auc"] is None

    empty_eval = evaluate_binary_classifier(np.array([]), np.array([]))
    assert empty_eval["empty_partition"] is True
    assert empty_eval["accuracy"] is None

    # Artifact save/load + tamper detection
    X, y = verify_dataset_schema(train_rows)
    scaler = MedianStandardScaler().fit(X)
    mdl = LogisticRegressionBaseline().fit(scaler.transform(X), y)
    art_path = tmp_path / "pkdp_baseline.json"
    save_model_artifact(art_path, manifest=exp["manifest"], scaler=scaler, model=mdl)
    loaded = load_model_artifact(art_path)
    assert loaded["manifest"].model_id == "pkdp-logreg-baseline"

    tampered = json.loads(art_path.read_text(encoding="utf-8"))
    tampered["model_state"]["bias"] = 999.0
    art_path.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        load_model_artifact(art_path)
