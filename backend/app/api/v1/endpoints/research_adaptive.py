"""
Gated Research-Only Adaptive Revision API (ED-ADAPT-01 Workstream L).

Disabled by default (`settings.ENABLE_RESEARCH_ADAPTIVE_API = False`) and
strictly restricted to REVIEWER or ADMIN roles (never STUDENT).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.core.security import get_current_user
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    LearnerTopicState,
    PredictionMode,
)
from backend.app.models.core_models import User


router = APIRouter(prefix="/research-adaptive", tags=["Research Adaptive Intelligence"])


def require_research_authorized_user(current_user: User = Depends(get_current_user)) -> User:
    if not settings.ENABLE_RESEARCH_ADAPTIVE_API:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Research adaptive API is disabled by configuration.",
        )
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() not in ("ADMIN", "REVIEWER"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or reviewer authorization required for research adaptive endpoints.",
        )
    return current_user


class TopicStateInput(BaseModel):
    learner_ref: str = Field(..., min_length=1, max_length=64)
    topic_id: str = Field(..., min_length=1, max_length=64)
    topic_title: str = Field(..., min_length=1, max_length=200)
    completed_attempts: int = Field(..., ge=0, le=100000)
    correct_attempts: int = Field(..., ge=0, le=100000)
    incorrect_attempts: int = Field(..., ge=0, le=100000)
    recent_incorrect_count: int = Field(default=0, ge=0, le=1000)
    ewma_accuracy: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    consecutive_correct: int = Field(default=0, ge=0, le=10000)
    hint_count: int = Field(default=0, ge=0, le=100000)
    mean_response_time_ms: Optional[float] = Field(default=None, ge=0.0, le=3600000.0)
    last_completed_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    first_completed_at: Optional[datetime] = None
    prediction_cutoff_at: Optional[datetime] = None
    mean_gap_hours: Optional[float] = Field(default=None, ge=-1.0, le=50000.0)
    gap_std_hours: float = Field(default=0.0, ge=0.0, le=50000.0)
    global_attempts: Optional[int] = Field(default=None, ge=0, le=1000000)
    global_accuracy: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    intervening_other_attempts: int = Field(default=0, ge=0, le=100000)
    is_same_item_as_last: int = Field(default=0, ge=0, le=1)
    heuristic_mastery_level: str = Field(default="UNASSESSED", max_length=32)
    heuristic_due_at: Optional[datetime] = None
    exam_relevance: float = Field(default=1.0, ge=0.0, le=5.0)


class EvaluateRequest(BaseModel):
    state: TopicStateInput
    mode: PredictionMode = PredictionMode.RESEARCH_SIMULATION
    model_id: str = Field(default="model_b_xgboost_v1", max_length=64)
    risk_threshold: float = Field(default=0.35, gt=0.0, lt=1.0)
    horizons_hours: Optional[List[float]] = None


class ComparePoliciesRequest(BaseModel):
    states: List[TopicStateInput] = Field(..., min_length=1, max_length=50)
    model_id: str = Field(default="model_b_xgboost_v1", max_length=64)
    risk_threshold: float = Field(default=0.35, gt=0.0, lt=1.0)


def _to_domain_state(s: TopicStateInput) -> LearnerTopicState:
    return LearnerTopicState(**s.model_dump())


@router.post("/evaluate")
def evaluate_research_revision(
    payload: EvaluateRequest,
    _user: User = Depends(require_research_authorized_user),
) -> Dict[str, Any]:
    engine = AdaptiveRevisionDecisionEngine()
    decision = engine.evaluate_decision(
        state=_to_domain_state(payload.state),
        mode=payload.mode,
        model_id=payload.model_id,
        risk_threshold=payload.risk_threshold,
        horizons_hours=payload.horizons_hours,
    )
    return {
        "topic_id": decision.topic_id,
        "topic_title": decision.topic_title,
        "mode": decision.mode.value,
        "decision_status": decision.decision_status.value,
        "recommended_action": decision.recommended_action,
        "experimental_threshold": decision.experimental_threshold,
        "experimental_crossing_hours": decision.experimental_crossing_hours,
        "already_high_risk": decision.already_high_risk,
        "non_monotonic_detected": decision.non_monotonic_detected,
        "multiple_crossings_detected": decision.multiple_crossings_detected,
        "current_risk_estimate": decision.current_risk_estimate,
        "horizon_curve": [
            {
                "horizon_hours": pt.horizon_hours,
                "probability_incorrect": pt.probability_incorrect,
                "prediction_task": pt.prediction_task,
                "applicability_status": pt.applicability_status.value,
                "model_id": pt.model_id,
                "limitations": pt.limitations,
            }
            for pt in decision.horizon_curve
        ],
        "explanations": decision.explanations,
        "top_shap_features": decision.top_shap_features,
        "heuristic_fallback_reason": decision.heuristic_fallback_reason,
        "research_only": decision.research_only,
    }


@router.post("/compare-policies")
def compare_research_policies(
    payload: ComparePoliciesRequest,
    _user: User = Depends(require_research_authorized_user),
) -> Dict[str, Any]:
    engine = AdaptiveRevisionDecisionEngine()
    return {
        "research_only": True,
        "policies": engine.rank_and_compare_policies(
            states=[_to_domain_state(s) for s in payload.states],
            risk_threshold=payload.risk_threshold,
            model_id=payload.model_id,
        ),
    }
