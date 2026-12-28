"""
Isolated Research-Only ML Inference Service (ED-ML-03 Workstream O).

Strictly isolated from active EduNavika student endpoints. Validates artifact
SHA-256 checksums, feature schema ordering, applicability/OOD bounds, and
probability bounds before returning structured research-only predictions.
"""

from __future__ import annotations

import hashlib
import math
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from backend.app.domain.prediction.temporal_retention_adapter import MODEL_B_ALL_FEATURES


MODEL_A_FEATURES = [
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


class ApplicabilityState(str, Enum):
    AVAILABLE = "AVAILABLE"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    UNSUPPORTED_FEATURES = "UNSUPPORTED_FEATURES"
    OUT_OF_DISTRIBUTION = "OUT_OF_DISTRIBUTION"
    RESEARCH_ONLY = "RESEARCH_ONLY"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"


@dataclass(frozen=True)
class RegisteredModelSpec:
    model_id: str
    task_name: str
    schema_version: str
    artifact_rel_path: str
    expected_sha256: str
    required_features: List[str]
    max_supported_elapsed_hours: Optional[float] = None


RESEARCH_MODEL_REGISTRY: Dict[str, RegisteredModelSpec] = {
    "model_a_lightgbm_v1": RegisteredModelSpec(
        model_id="model_a_lightgbm_v1",
        task_name="sequential_unsuccessful_response_prediction",
        schema_version="1.0.0",
        artifact_rel_path="data/research/models/ed_ml_02/model_a_lightgbm_protocol_b.joblib",
        expected_sha256="4bf55b91bf4690209e905d5d0659eecebde3518be11acee11400281eae2ae66c",
        required_features=MODEL_A_FEATURES,
    ),
    "model_b_lightgbm_v1": RegisteredModelSpec(
        model_id="model_b_lightgbm_v1",
        task_name="delayed_assessment_unsuccessful_response_prediction",
        schema_version="1.0.0",
        artifact_rel_path="data/research/models/ed_ml_02/model_b_lightgbm_b2.joblib",
        expected_sha256="760805a7efdbf027a0e204a8b8f9931c0d0fa970b656162520a4fe21448fd668",
        required_features=MODEL_B_ALL_FEATURES,
        max_supported_elapsed_hours=2160.0,  # 90 days empirical support ceiling
    ),
    "model_b_xgboost_v1": RegisteredModelSpec(
        model_id="model_b_xgboost_v1",
        task_name="delayed_assessment_unsuccessful_response_prediction",
        schema_version="1.0.0",
        artifact_rel_path="data/research/models/ed_ml_02/model_b_xgboost_b2.joblib",
        expected_sha256="190c11674f21b383dec9f9d96f2ef54d2544e1bbb04ddec3d64eb0a53294368a",
        required_features=MODEL_B_ALL_FEATURES,
        max_supported_elapsed_hours=2160.0,
    ),
}


@dataclass
class ResearchPredictionResponse:
    prediction_id: str
    model_id: str
    schema_version: str
    prediction_task: str
    applicability_status: ApplicabilityState
    probability_incorrect: Optional[float]
    supported_horizon_hours: Optional[float]
    explanation_top_features: Optional[List[Dict[str, Any]]] = None
    research_only: bool = True
    limitations: List[str] = field(default_factory=list)


class ResearchInferenceService:
    """Checksum-verified, schema-enforced research inference wrapper."""

    def __init__(self, repo_root: Path | None = None) -> None:
        self.repo_root = repo_root or Path(__file__).resolve().parents[4]
        self._loaded_models: Dict[str, Any] = {}

    def _load_verified_model(self, spec: RegisteredModelSpec) -> Any:
        if spec.model_id in self._loaded_models:
            return self._loaded_models[spec.model_id]
        artifact_path = self.repo_root / spec.artifact_rel_path
        if not artifact_path.exists():
            return None
        actual_sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        if actual_sha != spec.expected_sha256:
            return None
        try:
            import joblib
        except ImportError:
            return None
        model = joblib.load(artifact_path)
        self._loaded_models[spec.model_id] = model
        return model

    def predict(
        self,
        model_id: str,
        features: Dict[str, Any],
        schema_version: str = "1.0.0",
        include_explanation: bool = False,
    ) -> ResearchPredictionResponse:
        pred_id = str(uuid.uuid4())
        base_limitations = [
            "RESEARCH_ONLY: Trained on external ASSISTments data; not validated on EduNavika Std 11-12 learners.",
            "Predicts observational unsuccessful-response probability, not latent cognitive forgetting.",
        ]

        spec = RESEARCH_MODEL_REGISTRY.get(model_id)
        if spec is None or schema_version != spec.schema_version:
            return ResearchPredictionResponse(
                prediction_id=pred_id,
                model_id=model_id,
                schema_version=schema_version,
                prediction_task="unknown",
                applicability_status=ApplicabilityState.UNSUPPORTED_FEATURES,
                probability_incorrect=None,
                supported_horizon_hours=None,
                limitations=base_limitations + ["Unknown model_id or schema_version mismatch."],
            )

        # Validate required feature names & finite numeric values
        vec: List[float] = []
        for fname in spec.required_features:
            if fname not in features:
                return ResearchPredictionResponse(
                    prediction_id=pred_id,
                    model_id=spec.model_id,
                    schema_version=spec.schema_version,
                    prediction_task=spec.task_name,
                    applicability_status=ApplicabilityState.UNSUPPORTED_FEATURES,
                    probability_incorrect=None,
                    supported_horizon_hours=spec.max_supported_elapsed_hours,
                    limitations=base_limitations + [f"Missing required feature: {fname}"],
                )
            val = features[fname]
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                return ResearchPredictionResponse(
                    prediction_id=pred_id,
                    model_id=spec.model_id,
                    schema_version=spec.schema_version,
                    prediction_task=spec.task_name,
                    applicability_status=ApplicabilityState.UNSUPPORTED_FEATURES,
                    probability_incorrect=None,
                    supported_horizon_hours=spec.max_supported_elapsed_hours,
                    limitations=base_limitations + [f"Non-numeric or non-finite feature: {fname}"],
                )
            vec.append(float(val))

        # History sufficiency check
        if features["prior_skill_attempts"] < 2 or features["prior_skill_correct"] < 1:
            return ResearchPredictionResponse(
                prediction_id=pred_id,
                model_id=spec.model_id,
                schema_version=spec.schema_version,
                prediction_task=spec.task_name,
                applicability_status=ApplicabilityState.INSUFFICIENT_HISTORY,
                probability_incorrect=None,
                supported_horizon_hours=spec.max_supported_elapsed_hours,
                limitations=base_limitations + ["Requires prior_skill_attempts >= 2 and prior_skill_correct >= 1."],
            )

        # OOD check for Model B elapsed hours
        if spec.max_supported_elapsed_hours is not None:
            eh = float(features["elapsed_hours_since_last_skill"])
            if eh < 1.0 or eh > spec.max_supported_elapsed_hours:
                return ResearchPredictionResponse(
                    prediction_id=pred_id,
                    model_id=spec.model_id,
                    schema_version=spec.schema_version,
                    prediction_task=spec.task_name,
                    applicability_status=ApplicabilityState.OUT_OF_DISTRIBUTION,
                    probability_incorrect=None,
                    supported_horizon_hours=spec.max_supported_elapsed_hours,
                    limitations=base_limitations + [f"elapsed_hours_since_last_skill={eh} outside [1.0, {spec.max_supported_elapsed_hours}]."],
                )

        model = self._load_verified_model(spec)
        if model is None:
            return ResearchPredictionResponse(
                prediction_id=pred_id,
                model_id=spec.model_id,
                schema_version=spec.schema_version,
                prediction_task=spec.task_name,
                applicability_status=ApplicabilityState.MODEL_UNAVAILABLE,
                probability_incorrect=None,
                supported_horizon_hours=spec.max_supported_elapsed_hours,
                limitations=base_limitations + ["Verified model artifact missing or SHA-256 mismatch."],
            )

        X = np.array([vec], dtype=np.float32)
        prob = float(model.predict_proba(X)[0, 1])
        prob = min(1.0, max(0.0, prob))

        top_exp = None
        if include_explanation:
            try:
                if hasattr(model, "get_booster"):
                    import xgboost as xgb

                    contribs = model.get_booster().predict(xgb.DMatrix(X), pred_contribs=True)[0, :-1]
                elif hasattr(model, "predict"):
                    contribs = model.predict(X, pred_contrib=True)[0, :-1]
                else:
                    contribs = None
                if contribs is not None:
                    pairs = sorted(zip(spec.required_features, contribs), key=lambda kv: -abs(float(kv[1])))[:5]
                    top_exp = [{"feature": k, "shap_logit": round(float(v), 4)} for k, v in pairs]
            except Exception:
                top_exp = None

        return ResearchPredictionResponse(
            prediction_id=pred_id,
            model_id=spec.model_id,
            schema_version=spec.schema_version,
            prediction_task=spec.task_name,
            applicability_status=ApplicabilityState.RESEARCH_ONLY,
            probability_incorrect=round(prob, 6),
            supported_horizon_hours=spec.max_supported_elapsed_hours,
            explanation_top_features=top_exp,
            limitations=base_limitations,
        )
