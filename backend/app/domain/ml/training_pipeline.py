"""
Core ML Training, Evaluation & Artifact Governance Infrastructure (Sprint 3 — Batch 5).

Strictly enforces:
- Phase F MODEL_FEATURE_COLUMNS allowlist & leakage prevention
- Training-partition-only imputation/scaling (zero test-partition leakage)
- Explicit handling of empty & single-class evaluation partitions (no fabricated metrics)
- Safe JSON-only model serialization with SHA-256 verification (no untrusted pickle)
- Hard deployment-eligibility block for synthetic fixture models
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from backend.app.domain.prediction.longitudinal_contracts import (
    DATASET_SCHEMA_VERSION,
    FEATURE_SPEC_VERSION,
    MODEL_FEATURE_COLUMNS,
    TARGET_DEFINITION_VERSION,
)


FORBIDDEN_LEAKAGE_COLUMNS = frozenset(
    {
        "student_id",
        "student_pseudonym",
        "topic_id",
        "cycle_id",
        "actual_r4_elapsed_delay_hours",
        "actual_r4_target_utc",
        "r4_continuous_score",
        "r4_score_delta_from_r3",
        "r5_consolidation_failure",
        "r5_continuous_score",
        "r4_delayed_recall_failure",
    }
)


class DeploymentEligibility(str, Enum):
    TEST_ONLY = "TEST_ONLY"
    EXPERIMENTAL = "EXPERIMENTAL"
    VALIDATED = "VALIDATED"
    DEPLOYMENT_ELIGIBLE = "DEPLOYMENT_ELIGIBLE"


class TrainingDataClassification(str, Enum):
    SYNTHETIC_SOFTWARE_FIXTURE = "SYNTHETIC_SOFTWARE_FIXTURE"
    AUTHORIZED_PILOT_RESEARCH = "AUTHORIZED_PILOT_RESEARCH"


class EmptyAuthorizedDatasetError(RuntimeError):
    """Raised fail-closed when the authorized research dataset has zero usable observations."""


def assert_no_leakage_columns(feature_columns: Sequence[str]) -> None:
    bad = [c for c in feature_columns if c in FORBIDDEN_LEAKAGE_COLUMNS or c not in MODEL_FEATURE_COLUMNS]
    if bad:
        raise ValueError(f"Forbidden or unallowlisted feature columns detected: {bad}")


def verify_dataset_schema(
    rows: Sequence[Dict[str, Any]],
    *,
    feature_columns: Sequence[str] = MODEL_FEATURE_COLUMNS,
    target_col: str = "r4_delayed_recall_failure",
) -> Tuple[np.ndarray, np.ndarray]:
    if not rows:
        raise EmptyAuthorizedDatasetError(
            "Authorized research dataset is empty (0 observations). SCIENTIFIC_MODEL_TRAINING: NOT_READY."
        )
    assert_no_leakage_columns(feature_columns)
    X_list: List[List[float]] = []
    y_list: List[int] = []
    for idx, row in enumerate(rows):
        if target_col not in row or row[target_col] is None:
            raise ValueError(f"Row {idx} is missing required target '{target_col}'.")
        vec: List[float] = []
        for col in feature_columns:
            if col not in row:
                raise ValueError(f"Row {idx} is missing required feature '{col}'.")
            val = row[col]
            vec.append(float("nan") if val is None else float(val))
        X_list.append(vec)
        y_list.append(int(row[target_col]))
    return np.asarray(X_list, dtype=np.float64), np.asarray(y_list, dtype=np.int64)


class MedianStandardScaler:
    """Fits median imputation + z-score scaling strictly on training data."""

    def __init__(self) -> None:
        self.medians_: Optional[np.ndarray] = None
        self.means_: Optional[np.ndarray] = None
        self.stds_: Optional[np.ndarray] = None

    def fit(self, X: np.ndarray) -> "MedianStandardScaler":
        self.medians_ = np.nanmedian(X, axis=0)
        self.medians_ = np.where(np.isnan(self.medians_), 0.0, self.medians_)
        X_imp = np.where(np.isnan(X), self.medians_, X)
        self.means_ = np.mean(X_imp, axis=0)
        stds = np.std(X_imp, axis=0)
        self.stds_ = np.where(stds < 1e-8, 1.0, stds)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.medians_ is None or self.means_ is None or self.stds_ is None:
            raise RuntimeError("MedianStandardScaler must be fit before transform.")
        X_imp = np.where(np.isnan(X), self.medians_, X)
        return (X_imp - self.means_) / self.stds_

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        return self.fit(X).transform(X)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "medians": self.medians_.tolist() if self.medians_ is not None else [],
            "means": self.means_.tolist() if self.means_ is not None else [],
            "stds": self.stds_.tolist() if self.stds_ is not None else [],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MedianStandardScaler":
        sc = cls()
        sc.medians_ = np.asarray(data["medians"], dtype=np.float64)
        sc.means_ = np.asarray(data["means"], dtype=np.float64)
        sc.stds_ = np.asarray(data["stds"], dtype=np.float64)
        return sc


class MajorityDummyClassifier:
    """Baseline 1: Empirical base-rate dummy classifier."""

    model_name = "DummyClassifier"

    def __init__(self) -> None:
        self.pos_rate_: float = 0.5

    def fit(self, X: np.ndarray, y: np.ndarray) -> "MajorityDummyClassifier":
        self.pos_rate_ = float(np.mean(y)) if len(y) > 0 else 0.5
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        p1 = np.full(len(X), self.pos_rate_, dtype=np.float64)
        return np.column_stack([1.0 - p1, p1])

    def predict(self, X: np.ndarray) -> np.ndarray:
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(np.int64)

    def to_dict(self) -> Dict[str, Any]:
        return {"pos_rate": self.pos_rate_}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MajorityDummyClassifier":
        m = cls()
        m.pos_rate_ = float(data["pos_rate"])
        return m


class LogisticRegressionBaseline:
    """Baseline 2: L2-regularized Logistic Regression in pure NumPy."""

    model_name = "LogisticRegression"

    def __init__(self, *, lr: float = 0.1, l2_reg: float = 1.0, max_iter: int = 300) -> None:
        self.lr = lr
        self.l2_reg = l2_reg
        self.max_iter = max_iter
        self.weights_: Optional[np.ndarray] = None
        self.bias_: float = 0.0

    @staticmethod
    def _sigmoid(z: np.ndarray) -> np.ndarray:
        z_clip = np.clip(z, -30.0, 30.0)
        return 1.0 / (1.0 + np.exp(-z_clip))

    def fit(self, X: np.ndarray, y: np.ndarray) -> "LogisticRegressionBaseline":
        n, d = X.shape
        self.weights_ = np.zeros(d, dtype=np.float64)
        self.bias_ = 0.0
        if n == 0:
            return self
        for _ in range(self.max_iter):
            probs = self._sigmoid(X @ self.weights_ + self.bias_)
            err = probs - y
            grad_w = (X.T @ err) / n + (self.l2_reg / n) * self.weights_
            grad_b = float(np.mean(err))
            self.weights_ -= self.lr * grad_w
            self.bias_ -= self.lr * grad_b
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        if self.weights_ is None:
            raise RuntimeError("LogisticRegressionBaseline must be fit before predict_proba.")
        p1 = self._sigmoid(X @ self.weights_ + self.bias_)
        return np.column_stack([1.0 - p1, p1])

    def predict(self, X: np.ndarray) -> np.ndarray:
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(np.int64)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lr": self.lr,
            "l2_reg": self.l2_reg,
            "max_iter": self.max_iter,
            "weights": self.weights_.tolist() if self.weights_ is not None else [],
            "bias": self.bias_,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LogisticRegressionBaseline":
        m = cls(lr=data["lr"], l2_reg=data["l2_reg"], max_iter=data["max_iter"])
        m.weights_ = np.asarray(data["weights"], dtype=np.float64)
        m.bias_ = float(data["bias"])
        return m


class DeterministicDecayBaseline:
    """
    Baseline 3: Non-fitted heuristic decay baseline for comparison against ML models.
    Uses raw r3_immediate_accuracy and scheduled_r4_target_delay_hours (not personalized).
    """

    model_name = "DeterministicDecayBaseline"

    def __init__(self, feature_columns: Sequence[str] = MODEL_FEATURE_COLUMNS) -> None:
        self.feature_columns = list(feature_columns)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "DeterministicDecayBaseline":
        return self

    def predict_proba(self, X_raw: np.ndarray) -> np.ndarray:
        r3_idx = self.feature_columns.index("r3_immediate_accuracy")
        delay_idx = self.feature_columns.index("scheduled_r4_target_delay_hours")
        probs = []
        for row in X_raw:
            r3 = 0.5 if np.isnan(row[r3_idx]) else float(np.clip(row[r3_idx], 0.0, 1.0))
            delay_days = (168.0 if np.isnan(row[delay_idx]) else float(row[delay_idx])) / 24.0
            # Heuristic uncalibrated retention decay: R = r3 * exp(-0.04 * delay_days)
            p_recall = float(np.clip(r3 * np.exp(-0.04 * max(0.0, delay_days)), 0.01, 0.99))
            probs.append(1.0 - p_recall)
        p1 = np.asarray(probs, dtype=np.float64)
        return np.column_stack([1.0 - p1, p1])

    def predict(self, X_raw: np.ndarray) -> np.ndarray:
        return (self.predict_proba(X_raw)[:, 1] >= 0.5).astype(np.int64)


def _compute_roc_auc(y_true: np.ndarray, y_prob: np.ndarray) -> Optional[float]:
    pos = y_true == 1
    neg = y_true == 0
    n_pos = int(np.sum(pos))
    n_neg = int(np.sum(neg))
    if n_pos == 0 or n_neg == 0:
        return None
    order = np.argsort(-y_prob)
    y_sorted = y_true[order]
    tp = np.cumsum(y_sorted == 1)
    fp = np.cumsum(y_sorted == 0)
    tpr = np.concatenate([[0.0], tp / n_pos])
    fpr = np.concatenate([[0.0], fp / n_neg])
    return float(np.sum((fpr[1:] - fpr[:-1]) * (tpr[1:] + tpr[:-1]) * 0.5))


def _compute_pr_auc(y_true: np.ndarray, y_prob: np.ndarray) -> Optional[float]:
    n_pos = int(np.sum(y_true == 1))
    if n_pos == 0 or int(np.sum(y_true == 0)) == 0:
        return None
    order = np.argsort(-y_prob)
    y_sorted = y_true[order]
    tp = np.cumsum(y_sorted == 1)
    prec = tp / np.arange(1, len(y_sorted) + 1)
    rec = tp / n_pos
    rec_prev = np.concatenate([[0.0], rec[:-1]])
    return float(np.sum((rec - rec_prev) * prec))


def evaluate_binary_classifier(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    train_duration_ms: float = 0.0,
    inference_duration_ms: float = 0.0,
) -> Dict[str, Any]:
    if len(y_true) == 0:
        return {
            "sample_count": 0,
            "empty_partition": True,
            "single_class": False,
            "accuracy": None,
            "precision": None,
            "recall": None,
            "f1_score": None,
            "roc_auc": None,
            "pr_auc": None,
            "brier_score": None,
            "log_loss": None,
            "calibration_bins": [],
            "train_duration_ms": train_duration_ms,
            "inference_duration_ms": inference_duration_ms,
        }

    unique_classes = np.unique(y_true)
    single_class = len(unique_classes) < 2
    y_pred = (y_prob >= 0.5).astype(np.int64)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))

    acc = float(np.mean(y_true == y_pred))
    prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = float(2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

    p_clip = np.clip(y_prob, 1e-7, 1.0 - 1e-7)
    brier = float(np.mean((y_prob - y_true) ** 2))
    logloss = float(-np.mean(y_true * np.log(p_clip) + (1 - y_true) * np.log(1.0 - p_clip)))

    cal_bins = []
    for b_idx in range(5):
        lo, hi = b_idx * 0.2, (b_idx + 1) * 0.2
        mask = (y_prob >= lo) & (y_prob <= hi if b_idx == 4 else y_prob < hi)
        if np.any(mask):
            cal_bins.append(
                {
                    "bin": f"{lo:.1f}-{hi:.1f}",
                    "count": int(np.sum(mask)),
                    "mean_pred": round(float(np.mean(y_prob[mask])), 4),
                    "observed_rate": round(float(np.mean(y_true[mask])), 4),
                }
            )

    return {
        "sample_count": int(len(y_true)),
        "empty_partition": False,
        "single_class": single_class,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(r, 4) if (r := _compute_roc_auc(y_true, y_prob)) is not None else None,
        "pr_auc": round(pr, 4) if (pr := _compute_pr_auc(y_true, y_prob)) is not None else None,
        "brier_score": round(brier, 4),
        "log_loss": round(logloss, 4),
        "calibration_bins": cal_bins,
        "train_duration_ms": round(train_duration_ms, 3),
        "inference_duration_ms": round(inference_duration_ms, 3),
    }


@dataclass
class ModelArtifactManifest:
    model_id: str
    model_version: str
    model_type: str
    dataset_fingerprint: str
    feature_columns: List[str]
    feature_schema_version: str = FEATURE_SPEC_VERSION
    dataset_schema_version: str = DATASET_SCHEMA_VERSION
    target_definition_version: str = TARGET_DEFINITION_VERSION
    training_cutoff_utc: Optional[str] = None
    evaluation_partition_config: Dict[str, Any] = field(default_factory=dict)
    hyperparameters: Dict[str, Any] = field(default_factory=dict)
    training_data_classification: str = TrainingDataClassification.SYNTHETIC_SOFTWARE_FIXTURE.value
    evaluation_results: Dict[str, Any] = field(default_factory=dict)
    deployment_eligibility: str = DeploymentEligibility.TEST_ONLY.value
    known_limitations: List[str] = field(default_factory=list)
    created_at_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        if self.training_data_classification == TrainingDataClassification.SYNTHETIC_SOFTWARE_FIXTURE.value:
            self.deployment_eligibility = DeploymentEligibility.TEST_ONLY.value


def save_model_artifact(
    output_path: Path,
    *,
    manifest: ModelArtifactManifest,
    scaler: MedianStandardScaler,
    model: LogisticRegressionBaseline | MajorityDummyClassifier,
) -> Path:
    payload = {
        "manifest": asdict(manifest),
        "scaler": scaler.to_dict(),
        "model_state": model.to_dict(),
    }
    raw_json = json.dumps(payload, sort_keys=True)
    digest = hashlib.sha256(raw_json.encode("utf-8")).hexdigest()
    envelope = {"sha256": digest, **payload}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return output_path


def load_model_artifact(artifact_path: Path) -> Dict[str, Any]:
    data = json.loads(artifact_path.read_text(encoding="utf-8"))
    expected_hash = data.get("sha256")
    core = {k: v for k, v in data.items() if k != "sha256"}
    actual_hash = hashlib.sha256(json.dumps(core, sort_keys=True).encode("utf-8")).hexdigest()
    if expected_hash != actual_hash:
        raise ValueError("Model artifact checksum mismatch; refusing to load untrusted artifact.")
    m_type = core["manifest"]["model_type"]
    if m_type == "LogisticRegression":
        model: Any = LogisticRegressionBaseline.from_dict(core["model_state"])
    elif m_type == "DummyClassifier":
        model = MajorityDummyClassifier.from_dict(core["model_state"])
    else:
        raise ValueError(f"Unsupported model_type '{m_type}'.")
    return {
        "manifest": ModelArtifactManifest(**core["manifest"]),
        "scaler": MedianStandardScaler.from_dict(core["scaler"]),
        "model": model,
    }


def run_baseline_experiment(
    *,
    train_rows: Sequence[Dict[str, Any]],
    test_rows: Sequence[Dict[str, Any]],
    data_classification: TrainingDataClassification = TrainingDataClassification.SYNTHETIC_SOFTWARE_FIXTURE,
    feature_columns: Sequence[str] = MODEL_FEATURE_COLUMNS,
) -> Dict[str, Any]:
    X_train_raw, y_train = verify_dataset_schema(train_rows, feature_columns=feature_columns)
    X_test_raw, y_test = (
        verify_dataset_schema(test_rows, feature_columns=feature_columns)
        if test_rows
        else (np.empty((0, len(feature_columns))), np.empty((0,), dtype=np.int64))
    )

    scaler = MedianStandardScaler()
    X_train = scaler.fit_transform(X_train_raw)
    X_test = scaler.transform(X_test_raw) if len(X_test_raw) > 0 else X_test_raw

    results: Dict[str, Any] = {}
    for name, mdl, use_scaled in [
        ("DummyClassifier", MajorityDummyClassifier(), True),
        ("LogisticRegression", LogisticRegressionBaseline(), True),
        ("DeterministicDecayBaseline", DeterministicDecayBaseline(feature_columns), False),
    ]:
        t0 = time.perf_counter()
        mdl.fit(X_train if use_scaled else X_train_raw, y_train)
        train_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        probs = (
            mdl.predict_proba(X_test if use_scaled else X_test_raw)[:, 1]
            if len(X_test_raw) > 0
            else np.empty((0,))
        )
        inf_ms = (time.perf_counter() - t1) * 1000.0
        results[name] = evaluate_binary_classifier(
            y_test,
            probs,
            train_duration_ms=train_ms,
            inference_duration_ms=inf_ms,
        )

    fp = hashlib.sha256(
        json.dumps({"train_n": len(train_rows), "test_n": len(test_rows), "cols": list(feature_columns)}).encode()
    ).hexdigest()
    manifest = ModelArtifactManifest(
        model_id="pkdp-logreg-baseline",
        model_version="0.1.0",
        model_type="LogisticRegression",
        dataset_fingerprint=fp,
        feature_columns=list(feature_columns),
        training_data_classification=data_classification.value,
        evaluation_results=results,
        known_limitations=[
            "Software validation only when trained on synthetic fixtures; SCIENTIFIC_MODEL_TRAINING: NOT_READY."
        ],
    )
    return {"manifest": manifest, "results": results, "scaler": scaler}
