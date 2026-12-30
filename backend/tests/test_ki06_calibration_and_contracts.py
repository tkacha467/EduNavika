"""
KI-06 Calibration, Prospective vs. Assessment-Time Contract & Abstention Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.core.config import settings
from backend.app.domain.prediction.horizon_research_contract import (
    HORIZON_CONTRACT_VERSION,
    HorizonPredictionStatus,
    HorizonRiskRequest,
    PredictionContractType,
    validate_horizon_risk_request,
)


T0 = datetime(2026, 2, 1, 10, 0, 0, tzinfo=timezone.utc)


def test_prospective_contract_rejects_post_cutoff_intervening_and_item_features():
    req = HorizonRiskRequest(
        model_id="xgb_prospective_18_ki06",
        model_version="1.0.0",
        prediction_cutoff_utc=T0,
        skill_id="skill_1",
        proposed_horizon_hours=72.0,
        prior_skill_attempts=5,
        prior_skill_correct=4,
        last_completed_at_utc=T0 - timedelta(hours=1),
        contract_type=PredictionContractType.PROSPECTIVE_HORIZON,
        supplied_feature_names=("prior_skill_attempts", "intervening_other_attempts"),
    )
    resp = validate_horizon_risk_request(req)
    assert resp is not None
    assert resp.prediction_status == HorizonPredictionStatus.INVALID_FEATURES
    assert resp.contract_version == HORIZON_CONTRACT_VERSION
    assert resp.research_only is True

    # Allowed under ASSESSMENT_TIME contract
    req_assess = HorizonRiskRequest(
        model_id="model_b_xgboost_v1",
        model_version="1.0.0",
        prediction_cutoff_utc=T0,
        skill_id="skill_1",
        proposed_horizon_hours=72.0,
        prior_skill_attempts=5,
        prior_skill_correct=4,
        last_completed_at_utc=T0 - timedelta(hours=1),
        contract_type=PredictionContractType.ASSESSMENT_TIME,
        supplied_feature_names=("prior_skill_attempts", "intervening_other_attempts"),
    )
    assert validate_horizon_risk_request(req_assess) is None


def test_target_population_abstention_and_production_flag():
    assert settings.ENABLE_RESEARCH_ADAPTIVE_API is False
    req = HorizonRiskRequest(
        model_id="model_b_xgboost_v1",
        model_version="1.0.0",
        prediction_cutoff_utc=T0,
        skill_id="skill_1",
        proposed_horizon_hours=24.0,
        prior_skill_attempts=5,
        prior_skill_correct=4,
        require_target_population_validation=True,
    )
    resp = validate_horizon_risk_request(req)
    assert resp is not None
    assert resp.prediction_status == HorizonPredictionStatus.TARGET_POPULATION_NOT_VALIDATED
    assert resp.predicted_failure_probability is None
    assert resp.evidence_available is False
