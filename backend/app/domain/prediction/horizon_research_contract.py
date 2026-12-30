"""
KI-05 Versioned Internal Research Output Contract for Horizon-Conditioned
Delayed-Response Risk Estimation.

Strictly internal to research/offline evaluation (`ENABLE_RESEARCH_ADAPTIVE_API=False`).
Does NOT modify student-facing production schemas or expose estimated days until forgetting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple


HORIZON_CONTRACT_VERSION = "1.0.0"
SUPPORTED_HORIZON_RANGE_HOURS: Tuple[float, float] = (1.0, 2160.0)


class HorizonPredictionStatus(str, Enum):
    AVAILABLE_RESEARCH_ONLY = "AVAILABLE_RESEARCH_ONLY"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    UNSUPPORTED_HORIZON = "UNSUPPORTED_HORIZON"
    INVALID_FEATURES = "INVALID_FEATURES"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"


@dataclass(frozen=True)
class HorizonRiskRequest:
    model_id: str
    model_version: str
    prediction_cutoff_utc: datetime
    skill_id: str
    proposed_horizon_hours: float
    prior_skill_attempts: int
    prior_skill_correct: int
    last_completed_at_utc: Optional[datetime] = None


@dataclass(frozen=True)
class HorizonRiskResponse:
    contract_version: str
    model_id: str
    model_version: str
    prediction_cutoff_utc: datetime
    skill_id: str
    proposed_horizon_hours: float
    predicted_failure_probability: Optional[float]
    supported_horizon_range_hours: Tuple[float, float]
    evidence_available: bool
    feature_valid: bool
    uncertainty_status: str
    prediction_status: HorizonPredictionStatus
    reason_unavailable: Optional[str] = None
    population_limitations: List[str] = field(default_factory=list)


def validate_horizon_risk_request(req: HorizonRiskRequest) -> Optional[HorizonRiskResponse]:
    """Fail-closed validation for horizon-conditioned research requests."""
    base_limits = [
        "RESEARCH_ONLY: Trained on ASSISTments 2012-2013; not validated on EduNavika Std 11-12 learners.",
        "Estimates observational delayed-response failure probability, not latent forgetting time.",
    ]

    if req.last_completed_at_utc is not None and req.last_completed_at_utc > req.prediction_cutoff_utc:
        return HorizonRiskResponse(
            contract_version=HORIZON_CONTRACT_VERSION,
            model_id=req.model_id,
            model_version=req.model_version,
            prediction_cutoff_utc=req.prediction_cutoff_utc,
            skill_id=req.skill_id,
            proposed_horizon_hours=req.proposed_horizon_hours,
            predicted_failure_probability=None,
            supported_horizon_range_hours=SUPPORTED_HORIZON_RANGE_HOURS,
            evidence_available=False,
            feature_valid=False,
            uncertainty_status="UNAVAILABLE",
            prediction_status=HorizonPredictionStatus.INVALID_FEATURES,
            reason_unavailable="FUTURE_INFORMATION_REJECTED: last_completed_at_utc exceeds prediction_cutoff_utc.",
            population_limitations=base_limits,
        )

    min_h, max_h = SUPPORTED_HORIZON_RANGE_HOURS
    if req.proposed_horizon_hours < min_h or req.proposed_horizon_hours > max_h:
        return HorizonRiskResponse(
            contract_version=HORIZON_CONTRACT_VERSION,
            model_id=req.model_id,
            model_version=req.model_version,
            prediction_cutoff_utc=req.prediction_cutoff_utc,
            skill_id=req.skill_id,
            proposed_horizon_hours=req.proposed_horizon_hours,
            predicted_failure_probability=None,
            supported_horizon_range_hours=SUPPORTED_HORIZON_RANGE_HOURS,
            evidence_available=False,
            feature_valid=True,
            uncertainty_status="UNAVAILABLE",
            prediction_status=HorizonPredictionStatus.UNSUPPORTED_HORIZON,
            reason_unavailable=f"UNSUPPORTED_HORIZON: {req.proposed_horizon_hours}h outside [{min_h}, {max_h}]h.",
            population_limitations=base_limits,
        )

    if req.prior_skill_attempts < 2 or req.prior_skill_correct < 1:
        return HorizonRiskResponse(
            contract_version=HORIZON_CONTRACT_VERSION,
            model_id=req.model_id,
            model_version=req.model_version,
            prediction_cutoff_utc=req.prediction_cutoff_utc,
            skill_id=req.skill_id,
            proposed_horizon_hours=req.proposed_horizon_hours,
            predicted_failure_probability=None,
            supported_horizon_range_hours=SUPPORTED_HORIZON_RANGE_HOURS,
            evidence_available=False,
            feature_valid=True,
            uncertainty_status="UNAVAILABLE",
            prediction_status=HorizonPredictionStatus.INSUFFICIENT_HISTORY,
            reason_unavailable="INSUFFICIENT_HISTORY: requires prior_skill_attempts >= 2 and prior_skill_correct >= 1.",
            population_limitations=base_limits,
        )

    return None
