"""
KI-05 Synthetic Behavior, Horizon Contract, and Production Isolation Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.core.config import settings
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    DecisionStatus,
    LearnerTopicState,
    PredictionMode,
)
from backend.app.domain.prediction.horizon_research_contract import (
    HORIZON_CONTRACT_VERSION,
    HorizonPredictionStatus,
    HorizonRiskRequest,
    validate_horizon_risk_request,
)
from backend.app.domain.prediction.research_inference_service import (
    ApplicabilityState,
    ResearchInferenceService,
)


T0 = datetime(2026, 2, 1, 10, 0, 0, tzinfo=timezone.utc)


def test_horizon_contract_rejects_future_information():
    req = HorizonRiskRequest(
        model_id="xgb_ki05",
        model_version="1.0.0",
        prediction_cutoff_utc=T0,
        skill_id="skill_1",
        proposed_horizon_hours=24.0,
        prior_skill_attempts=5,
        prior_skill_correct=4,
        last_completed_at_utc=T0 + timedelta(minutes=1),
    )
    resp = validate_horizon_risk_request(req)
    assert resp is not None
    assert resp.prediction_status == HorizonPredictionStatus.INVALID_FEATURES
    assert resp.predicted_failure_probability is None
    assert resp.contract_version == HORIZON_CONTRACT_VERSION


def test_horizon_contract_rejects_unsupported_horizons():
    for bad_h in (0.5, -10.0, 3000.0):
        req = HorizonRiskRequest(
            model_id="xgb_ki05",
            model_version="1.0.0",
            prediction_cutoff_utc=T0,
            skill_id="skill_1",
            proposed_horizon_hours=bad_h,
            prior_skill_attempts=5,
            prior_skill_correct=4,
            last_completed_at_utc=T0 - timedelta(hours=1),
        )
        resp = validate_horizon_risk_request(req)
        assert resp is not None
        assert resp.prediction_status == HorizonPredictionStatus.UNSUPPORTED_HORIZON
        assert resp.predicted_failure_probability is None


def test_horizon_contract_cold_start_and_valid_request():
    cold = HorizonRiskRequest(
        model_id="xgb_ki05",
        model_version="1.0.0",
        prediction_cutoff_utc=T0,
        skill_id="skill_1",
        proposed_horizon_hours=72.0,
        prior_skill_attempts=0,
        prior_skill_correct=0,
    )
    resp_cold = validate_horizon_risk_request(cold)
    assert resp_cold is not None
    assert resp_cold.prediction_status == HorizonPredictionStatus.INSUFFICIENT_HISTORY

    valid = HorizonRiskRequest(
        model_id="xgb_ki05",
        model_version="1.0.0",
        prediction_cutoff_utc=T0,
        skill_id="skill_1",
        proposed_horizon_hours=72.0,
        prior_skill_attempts=5,
        prior_skill_correct=4,
        last_completed_at_utc=T0 - timedelta(hours=2),
    )
    assert validate_horizon_risk_request(valid) is None


def test_production_isolation_and_unknown_model_fail_closed():
    assert settings.ENABLE_RESEARCH_ADAPTIVE_API is False
    svc = ResearchInferenceService()
    resp = svc.predict(model_id="nonexistent_ki05_model", features={})
    assert resp.applicability_status == ApplicabilityState.UNSUPPORTED_FEATURES
    assert resp.probability_incorrect is None

    engine = AdaptiveRevisionDecisionEngine(inference_service=svc)
    state = LearnerTopicState(
        learner_ref="stu_1",
        topic_id="top_1",
        topic_title="Kinematics",
        completed_attempts=5,
        correct_attempts=4,
        incorrect_attempts=1,
        ewma_accuracy=0.8,
        last_completed_at=T0,
        last_success_at=T0,
        prediction_cutoff_at=T0 + timedelta(hours=1),
        global_attempts=10,
        global_accuracy=0.8,
        heuristic_mastery_level="PROFICIENT",
    )
    dec = engine.evaluate_decision(state, mode=PredictionMode.HEURISTIC_ONLY)
    assert dec.decision_status == DecisionStatus.HEURISTIC_FALLBACK
    assert dec.current_risk_estimate is None
