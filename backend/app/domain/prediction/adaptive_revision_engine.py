"""
Adaptive Revision Decision Engine & Research Integration (ED-ADAPT-01).

Provides an explainable, research-only adaptive revision decision architecture
with strict mode separation (HEURISTIC_ONLY production default vs RESEARCH_SHADOW /
RESEARCH_SIMULATION), consistent horizon feature evolution, abstention guards,
and multi-policy comparison against the existing EduNavika heuristic scheduler.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence

from backend.app.domain.prediction.research_inference_service import (
    ApplicabilityState,
    ResearchInferenceService,
)


DEFAULT_SUPPORTED_HORIZONS_HOURS: List[float] = [1.0, 6.0, 24.0, 72.0, 168.0, 336.0, 720.0]
MAX_SUPPORTED_HORIZON_HOURS = 2160.0  # 90 days empirical training support ceiling


class PredictionMode(str, Enum):
    HEURISTIC_ONLY = "HEURISTIC_ONLY"
    RESEARCH_SHADOW = "RESEARCH_SHADOW"
    RESEARCH_SIMULATION = "RESEARCH_SIMULATION"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"


class DecisionStatus(str, Enum):
    AVAILABLE_RESEARCH_ONLY = "AVAILABLE_RESEARCH_ONLY"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    UNSUPPORTED_FEATURES = "UNSUPPORTED_FEATURES"
    OUT_OF_DISTRIBUTION = "OUT_OF_DISTRIBUTION"
    HORIZON_UNSUPPORTED = "HORIZON_UNSUPPORTED"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    HEURISTIC_FALLBACK = "HEURISTIC_FALLBACK"


@dataclass
class LearnerTopicState:
    learner_ref: str
    topic_id: str
    topic_title: str
    # Observed learner behavior
    completed_attempts: int
    correct_attempts: int
    incorrect_attempts: int
    recent_incorrect_count: int = 0
    ewma_accuracy: Optional[float] = None
    consecutive_correct: int = 0
    hint_count: int = 0
    mean_response_time_ms: Optional[float] = None
    last_completed_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    first_completed_at: Optional[datetime] = None
    prediction_cutoff_at: Optional[datetime] = None
    mean_gap_hours: Optional[float] = None
    gap_std_hours: float = 0.0
    global_attempts: Optional[int] = None
    global_accuracy: Optional[float] = None
    intervening_other_attempts: int = 0
    is_same_item_as_last: int = 0
    # Existing heuristic state
    heuristic_mastery_level: str = "UNASSESSED"
    heuristic_due_at: Optional[datetime] = None
    exam_relevance: float = 1.0

    @property
    def historical_accuracy(self) -> Optional[float]:
        if self.completed_attempts <= 0:
            return None
        return round(self.correct_attempts / self.completed_attempts, 6)

    @property
    def hint_rate(self) -> float:
        if self.completed_attempts <= 0:
            return 0.0
        return round(self.hint_count / self.completed_attempts, 6)


@dataclass
class HorizonRiskPoint:
    horizon_hours: float
    probability_incorrect: Optional[float]
    prediction_task: str
    applicability_status: DecisionStatus
    model_id: str
    limitations: List[str] = field(default_factory=list)


@dataclass
class RevisionDecision:
    topic_id: str
    topic_title: str
    mode: PredictionMode
    decision_status: DecisionStatus
    recommended_action: str
    experimental_threshold: float
    experimental_crossing_hours: Optional[float]
    already_high_risk: bool
    non_monotonic_detected: bool
    multiple_crossings_detected: bool
    current_risk_estimate: Optional[float]
    horizon_curve: List[HorizonRiskPoint]
    explanations: List[str]
    top_shap_features: Optional[List[Dict[str, Any]]]
    heuristic_fallback_reason: Optional[str]
    research_only: bool = True


def check_model_b_compatibility(state: LearnerTopicState) -> Optional[str]:
    """Return None if state has all required causal fields for Model B, else reason string."""
    if state.completed_attempts < 2 or state.correct_attempts < 1:
        return "Requires completed_attempts >= 2 and correct_attempts >= 1."
    missing: List[str] = []
    if state.last_completed_at is None:
        missing.append("last_completed_at")
    if state.last_success_at is None:
        missing.append("last_success_at")
    if state.prediction_cutoff_at is None:
        missing.append("prediction_cutoff_at")
    if state.global_attempts is None or state.global_accuracy is None:
        missing.append("global_attempts/global_accuracy")
    if state.ewma_accuracy is None:
        missing.append("ewma_accuracy")
    if missing:
        return f"Missing required causal Model B fields: {', '.join(missing)}"
    if state.last_completed_at > state.prediction_cutoff_at or state.last_success_at > state.prediction_cutoff_at:
        return "Point-in-time violation: historical timestamp exceeds prediction_cutoff_at."
    return None


def _build_model_b_features_at_horizon(
    state: LearnerTopicState,
    horizon_hours: float,
) -> Dict[str, float]:
    """
    Construct a consistent 20-feature Model B vector at `horizon_hours`
    under the explicit no-intervening-practice assumption.
    """
    assert state.last_completed_at is not None
    assert state.last_success_at is not None
    assert state.prediction_cutoff_at is not None
    assert state.global_attempts is not None
    assert state.global_accuracy is not None
    assert state.ewma_accuracy is not None

    base_gap_h = max(0.0, (state.prediction_cutoff_at - state.last_completed_at).total_seconds() / 3600.0)
    base_cor_gap_h = max(0.0, (state.prediction_cutoff_at - state.last_success_at).total_seconds() / 3600.0)
    eff_gap_h = base_gap_h + horizon_hours
    eff_cor_gap_h = base_cor_gap_h + horizon_hours

    first_at = state.first_completed_at or state.last_completed_at
    span_days = max(1.0 / 24.0, ((state.prediction_cutoff_at - first_at).total_seconds() / 86400.0) + (horizon_hours / 24.0))
    freq_per_day = state.completed_attempts / span_days

    rt_missing = 0.0 if (state.mean_response_time_ms is not None and state.mean_response_time_ms >= 0) else 1.0
    rt_val = float(state.mean_response_time_ms) if rt_missing == 0.0 else -1.0

    return {
        "prior_skill_attempts": float(state.completed_attempts),
        "prior_skill_correct": float(state.correct_attempts),
        "prior_skill_incorrect": float(state.incorrect_attempts),
        "prior_skill_accuracy": float(state.historical_accuracy or 0.0),
        "prior_skill_ewma_accuracy": float(state.ewma_accuracy),
        "prior_skill_consecutive_correct": float(state.consecutive_correct),
        "prior_skill_hint_rate": float(state.hint_rate),
        "prior_mean_response_time_ms": rt_val,
        "prior_rt_is_missing": rt_missing,
        "prior_global_attempts": float(state.global_attempts),
        "prior_global_accuracy": float(state.global_accuracy),
        "intervening_other_attempts": float(state.intervening_other_attempts),
        "is_same_item_as_last_skill": float(state.is_same_item_as_last),
        "prior_skill_practice_frequency_per_day": round(freq_per_day, 6),
        "elapsed_hours_since_last_skill": round(eff_gap_h, 6),
        "log1p_elapsed_hours_since_last_skill": round(math.log1p(eff_gap_h), 6),
        "elapsed_hours_since_last_skill_correct": round(eff_cor_gap_h, 6),
        "log1p_elapsed_hours_since_last_skill_correct": round(math.log1p(eff_cor_gap_h), 6),
        "prior_mean_gap_hours": float(state.mean_gap_hours if state.mean_gap_hours is not None else -1.0),
        "prior_gap_std_hours": float(state.gap_std_hours),
    }


def _heuristic_action(state: LearnerTopicState) -> str:
    now = state.prediction_cutoff_at or datetime.now(timezone.utc)
    if state.heuristic_due_at is not None and state.heuristic_due_at <= now:
        return "REVISION"
    if state.heuristic_mastery_level in ("NOVICE", "DEVELOPING"):
        return "PRACTICE"
    if state.heuristic_mastery_level == "UNASSESSED":
        return "PRACTICE"
    return "REVIEW"


class AdaptiveRevisionDecisionEngine:
    """Research-only adaptive revision decision engine with heuristic fallback."""

    def __init__(self, inference_service: Optional[ResearchInferenceService] = None) -> None:
        self.inference_service = inference_service or ResearchInferenceService()

    def evaluate_decision(
        self,
        state: LearnerTopicState,
        mode: PredictionMode = PredictionMode.HEURISTIC_ONLY,
        model_id: str = "model_b_xgboost_v1",
        risk_threshold: float = 0.35,
        horizons_hours: Optional[Sequence[float]] = None,
    ) -> RevisionDecision:
        horizons = list(horizons_hours or DEFAULT_SUPPORTED_HORIZONS_HOURS)
        heuristic_act = _heuristic_action(state)

        if mode == PredictionMode.HEURISTIC_ONLY:
            return RevisionDecision(
                topic_id=state.topic_id,
                topic_title=state.topic_title,
                mode=mode,
                decision_status=DecisionStatus.HEURISTIC_FALLBACK,
                recommended_action=heuristic_act,
                experimental_threshold=risk_threshold,
                experimental_crossing_hours=None,
                already_high_risk=False,
                non_monotonic_detected=False,
                multiple_crossings_detected=False,
                current_risk_estimate=None,
                horizon_curve=[],
                explanations=[
                    f"Heuristic mode active: mastery={state.heuristic_mastery_level}, action={heuristic_act}."
                ],
                top_shap_features=None,
                heuristic_fallback_reason="Mode is HEURISTIC_ONLY (production-safe default).",
            )

        if mode == PredictionMode.MODEL_UNAVAILABLE:
            return RevisionDecision(
                topic_id=state.topic_id,
                topic_title=state.topic_title,
                mode=mode,
                decision_status=DecisionStatus.MODEL_UNAVAILABLE,
                recommended_action=heuristic_act,
                experimental_threshold=risk_threshold,
                experimental_crossing_hours=None,
                already_high_risk=False,
                non_monotonic_detected=False,
                multiple_crossings_detected=False,
                current_risk_estimate=None,
                horizon_curve=[],
                explanations=["Research model unavailable; falling back to heuristic scheduler."],
                top_shap_features=None,
                heuristic_fallback_reason="MODEL_UNAVAILABLE mode specified.",
            )

        if state.completed_attempts < 2 or state.correct_attempts < 1:
            return RevisionDecision(
                topic_id=state.topic_id,
                topic_title=state.topic_title,
                mode=mode,
                decision_status=DecisionStatus.INSUFFICIENT_HISTORY,
                recommended_action=heuristic_act,
                experimental_threshold=risk_threshold,
                experimental_crossing_hours=None,
                already_high_risk=False,
                non_monotonic_detected=False,
                multiple_crossings_detected=False,
                current_risk_estimate=None,
                horizon_curve=[],
                explanations=[
                    f"Insufficient learning history ({state.completed_attempts} attempts, {state.correct_attempts} correct); heuristic fallback."
                ],
                top_shap_features=None,
                heuristic_fallback_reason="INSUFFICIENT_HISTORY",
            )

        compat_err = check_model_b_compatibility(state)
        if compat_err is not None:
            return RevisionDecision(
                topic_id=state.topic_id,
                topic_title=state.topic_title,
                mode=mode,
                decision_status=DecisionStatus.UNSUPPORTED_FEATURES,
                recommended_action=heuristic_act,
                experimental_threshold=risk_threshold,
                experimental_crossing_hours=None,
                already_high_risk=False,
                non_monotonic_detected=False,
                multiple_crossings_detected=False,
                current_risk_estimate=None,
                horizon_curve=[],
                explanations=[compat_err],
                top_shap_features=None,
                heuristic_fallback_reason=compat_err,
            )

        if not horizons or any(h < 1.0 or h > MAX_SUPPORTED_HORIZON_HOURS for h in horizons):
            return RevisionDecision(
                topic_id=state.topic_id,
                topic_title=state.topic_title,
                mode=mode,
                decision_status=DecisionStatus.HORIZON_UNSUPPORTED,
                recommended_action=heuristic_act,
                experimental_threshold=risk_threshold,
                experimental_crossing_hours=None,
                already_high_risk=False,
                non_monotonic_detected=False,
                multiple_crossings_detected=False,
                current_risk_estimate=None,
                horizon_curve=[],
                explanations=[f"Requested horizons must lie within [1.0, {MAX_SUPPORTED_HORIZON_HOURS}] hours."],
                top_shap_features=None,
                heuristic_fallback_reason="HORIZON_UNSUPPORTED",
            )

        curve: List[HorizonRiskPoint] = []
        top_shap: Optional[List[Dict[str, Any]]] = None
        for idx, hr in enumerate(sorted(horizons)):
            feats = _build_model_b_features_at_horizon(state, hr)
            pred = self.inference_service.predict(
                model_id=model_id,
                features=feats,
                include_explanation=(idx == 0),
            )
            if pred.applicability_status == ApplicabilityState.OUT_OF_DISTRIBUTION:
                return RevisionDecision(
                    topic_id=state.topic_id,
                    topic_title=state.topic_title,
                    mode=mode,
                    decision_status=DecisionStatus.OUT_OF_DISTRIBUTION,
                    recommended_action=heuristic_act,
                    experimental_threshold=risk_threshold,
                    experimental_crossing_hours=None,
                    already_high_risk=False,
                    non_monotonic_detected=False,
                    multiple_crossings_detected=False,
                    current_risk_estimate=None,
                    horizon_curve=curve,
                    explanations=pred.limitations,
                    top_shap_features=None,
                    heuristic_fallback_reason="OUT_OF_DISTRIBUTION",
                )
            if pred.applicability_status == ApplicabilityState.MODEL_UNAVAILABLE:
                return RevisionDecision(
                    topic_id=state.topic_id,
                    topic_title=state.topic_title,
                    mode=mode,
                    decision_status=DecisionStatus.MODEL_UNAVAILABLE,
                    recommended_action=heuristic_act,
                    experimental_threshold=risk_threshold,
                    experimental_crossing_hours=None,
                    already_high_risk=False,
                    non_monotonic_detected=False,
                    multiple_crossings_detected=False,
                    current_risk_estimate=None,
                    horizon_curve=curve,
                    explanations=pred.limitations,
                    top_shap_features=None,
                    heuristic_fallback_reason="MODEL_UNAVAILABLE",
                )
            if idx == 0:
                top_shap = pred.explanation_top_features
            curve.append(
                HorizonRiskPoint(
                    horizon_hours=hr,
                    probability_incorrect=pred.probability_incorrect,
                    prediction_task=pred.prediction_task,
                    applicability_status=DecisionStatus.AVAILABLE_RESEARCH_ONLY,
                    model_id=pred.model_id,
                    limitations=pred.limitations,
                )
            )

        probs = [pt.probability_incorrect or 0.0 for pt in curve]
        non_monotonic = any(probs[i] < probs[i - 1] - 1e-4 for i in range(1, len(probs)))
        crossings = [
            curve[i].horizon_hours
            for i in range(len(curve))
            if probs[i] >= risk_threshold and (i == 0 or probs[i - 1] < risk_threshold)
        ]
        already_high = probs[0] >= risk_threshold
        first_cross = crossings[0] if crossings else None
        multi_cross = len(crossings) > 1

        exp_action = "REVISION" if (already_high or (first_cross is not None and first_cross <= 72.0)) else heuristic_act
        if mode == PredictionMode.RESEARCH_SHADOW:
            final_action = heuristic_act
        else:
            final_action = exp_action

        explanations = [
            f"Historical accuracy={state.historical_accuracy:.2f} over {state.completed_attempts} attempts (recent incorrects={state.recent_incorrect_count}).",
            f"Heuristic mastery={state.heuristic_mastery_level}; experimental earliest threshold ({risk_threshold:.2f}) crossing={first_cross}h.",
        ]
        if non_monotonic:
            explanations.append("Non-monotonic unconstrained GBDT risk curve observed across horizons (preserved without smoothing).")

        return RevisionDecision(
            topic_id=state.topic_id,
            topic_title=state.topic_title,
            mode=mode,
            decision_status=DecisionStatus.AVAILABLE_RESEARCH_ONLY,
            recommended_action=final_action,
            experimental_threshold=risk_threshold,
            experimental_crossing_hours=first_cross,
            already_high_risk=already_high,
            non_monotonic_detected=non_monotonic,
            multiple_crossings_detected=multi_cross,
            current_risk_estimate=probs[0],
            horizon_curve=curve,
            explanations=explanations,
            top_shap_features=top_shap,
            heuristic_fallback_reason=None,
        )

    def rank_and_compare_policies(
        self,
        states: Sequence[LearnerTopicState],
        risk_threshold: float = 0.35,
        model_id: str = "model_b_xgboost_v1",
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Compare 4 prioritization policies with deterministic tie-breaking."""
        now = datetime.now(timezone.utc)
        decisions = {
            s.topic_id: self.evaluate_decision(
                s, mode=PredictionMode.RESEARCH_SIMULATION, model_id=model_id, risk_threshold=risk_threshold
            )
            for s in states
        }

        def _hours_since(s: LearnerTopicState) -> float:
            if s.last_completed_at is None:
                return 1e6
            ref = s.prediction_cutoff_at or now
            return max(0.0, (ref - s.last_completed_at).total_seconds() / 3600.0)

        mastery_rank = {"UNASSESSED": 0, "NOVICE": 1, "DEVELOPING": 2, "PROFICIENT": 3, "MASTERED": 4}

        heuristic_order = sorted(
            states,
            key=lambda s: (
                0 if (s.heuristic_due_at and s.heuristic_due_at <= (s.prediction_cutoff_at or now)) else 1,
                mastery_rank.get(s.heuristic_mastery_level, 2),
                -s.exam_relevance,
                s.topic_id,
            ),
        )
        fixed_interval_order = sorted(
            states,
            key=lambda s: (-1 if _hours_since(s) >= 72.0 else 0, -_hours_since(s), s.topic_id),
        )
        hist_perf_order = sorted(
            states,
            key=lambda s: (
                s.historical_accuracy if s.historical_accuracy is not None else 0.0,
                -s.recent_incorrect_count,
                s.topic_id,
            ),
        )
        ml_order = sorted(
            states,
            key=lambda s: (
                0 if decisions[s.topic_id].decision_status == DecisionStatus.AVAILABLE_RESEARCH_ONLY else 1,
                decisions[s.topic_id].experimental_crossing_hours
                if decisions[s.topic_id].experimental_crossing_hours is not None
                else 1e9,
                -(decisions[s.topic_id].current_risk_estimate or 0.0),
                s.topic_id,
            ),
        )

        def _fmt(seq: Sequence[LearnerTopicState], policy_name: str) -> List[Dict[str, Any]]:
            return [
                {
                    "rank": idx + 1,
                    "topic_id": s.topic_id,
                    "topic_title": s.topic_title,
                    "policy": policy_name,
                    "heuristic_mastery": s.heuristic_mastery_level,
                    "historical_accuracy": s.historical_accuracy,
                    "decision_status": decisions[s.topic_id].decision_status.value,
                    "current_risk_estimate": decisions[s.topic_id].current_risk_estimate,
                    "experimental_crossing_hours": decisions[s.topic_id].experimental_crossing_hours,
                }
                for idx, s in enumerate(seq)
            ]

        return {
            "edunavika_heuristic_scheduler": _fmt(heuristic_order, "edunavika_heuristic_scheduler"),
            "fixed_interval_72h_baseline": _fmt(fixed_interval_order, "fixed_interval_72h_baseline"),
            "historical_performance_priority": _fmt(hist_perf_order, "historical_performance_priority"),
            "experimental_ml_risk_threshold": _fmt(ml_order, "experimental_ml_risk_threshold"),
        }
