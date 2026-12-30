"""Tests for ED-ADAPT-01 adaptive revision decision engine, gated API, and optional PDF boundary."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.core.optional_deps import PdfDependencyUnavailableError, require_pymupdf
from backend.app.core.security import get_current_user
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    DecisionStatus,
    LearnerTopicState,
    PredictionMode,
)
from backend.app.main import app


def _make_state(
    topic_id: str = "topic_phy_1",
    attempts: int = 6,
    correct: int = 4,
    accuracy_ewma: float = 0.70,
    mastery: str = "DEVELOPING",
) -> LearnerTopicState:
    cutoff = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    return LearnerTopicState(
        learner_ref="anon_learner_1",
        topic_id=topic_id,
        topic_title=f"Topic {topic_id}",
        completed_attempts=attempts,
        correct_attempts=correct,
        incorrect_attempts=attempts - correct,
        recent_incorrect_count=1,
        ewma_accuracy=accuracy_ewma,
        consecutive_correct=2,
        hint_count=1,
        mean_response_time_ms=9500.0,
        last_completed_at=cutoff - timedelta(hours=2),
        last_success_at=cutoff - timedelta(hours=2),
        first_completed_at=cutoff - timedelta(days=5),
        prediction_cutoff_at=cutoff,
        mean_gap_hours=24.0,
        gap_std_hours=6.0,
        global_attempts=25,
        global_accuracy=0.68,
        intervening_other_attempts=3,
        is_same_item_as_last=0,
        heuristic_mastery_level=mastery,
    )


@pytest.mark.local_model
def test_mode_separation_and_shadow_isolation():
    engine = AdaptiveRevisionDecisionEngine()
    st = _make_state(mastery="DEVELOPING")

    h_dec = engine.evaluate_decision(st, mode=PredictionMode.HEURISTIC_ONLY)
    assert h_dec.decision_status == DecisionStatus.HEURISTIC_FALLBACK
    assert h_dec.recommended_action == "PRACTICE"
    assert h_dec.horizon_curve == []

    u_dec = engine.evaluate_decision(st, mode=PredictionMode.MODEL_UNAVAILABLE)
    assert u_dec.decision_status == DecisionStatus.MODEL_UNAVAILABLE
    assert u_dec.recommended_action == "PRACTICE"

    sh_dec = engine.evaluate_decision(st, mode=PredictionMode.RESEARCH_SHADOW)
    assert sh_dec.decision_status == DecisionStatus.AVAILABLE_RESEARCH_ONLY
    assert sh_dec.recommended_action == "PRACTICE"
    assert len(sh_dec.horizon_curve) == 7


def test_abstention_insufficient_history_unsupported_ood_and_horizon():
    engine = AdaptiveRevisionDecisionEngine()

    low = _make_state(attempts=1, correct=1)
    assert engine.evaluate_decision(low, mode=PredictionMode.RESEARCH_SIMULATION).decision_status == DecisionStatus.INSUFFICIENT_HISTORY

    missing = _make_state()
    missing.last_completed_at = None
    assert engine.evaluate_decision(missing, mode=PredictionMode.RESEARCH_SIMULATION).decision_status == DecisionStatus.UNSUPPORTED_FEATURES

    bad_h = _make_state()
    assert engine.evaluate_decision(bad_h, mode=PredictionMode.RESEARCH_SIMULATION, horizons_hours=[5000.0]).decision_status == DecisionStatus.HORIZON_UNSUPPORTED

    ood = _make_state()
    ood.last_completed_at = ood.prediction_cutoff_at - timedelta(hours=2100)
    assert engine.evaluate_decision(ood, mode=PredictionMode.RESEARCH_SIMULATION, horizons_hours=[168.0]).decision_status == DecisionStatus.OUT_OF_DISTRIBUTION


@pytest.mark.local_model
def test_research_simulation_and_policy_comparison():
    engine = AdaptiveRevisionDecisionEngine()
    s1 = _make_state(topic_id="t1", attempts=6, correct=2, accuracy_ewma=0.35, mastery="NOVICE")
    s2 = _make_state(topic_id="t2", attempts=10, correct=9, accuracy_ewma=0.92, mastery="MASTERED")

    dec1 = engine.evaluate_decision(s1, mode=PredictionMode.RESEARCH_SIMULATION, risk_threshold=0.35)
    assert dec1.decision_status == DecisionStatus.AVAILABLE_RESEARCH_ONLY
    assert dec1.research_only is True
    assert dec1.top_shap_features is not None and len(dec1.top_shap_features) > 0

    policies = engine.rank_and_compare_policies([s1, s2], risk_threshold=0.35)
    assert len(policies) == 4
    assert policies["experimental_ml_risk_threshold"][0]["topic_id"] == "t1"


def test_optional_pymupdf_dependency_boundary(monkeypatch):
    import importlib
    def _raise_blocked(name):
        raise ImportError("DLL load failed while importing _extra: An Application Control policy has blocked this file.")
    monkeypatch.setattr(importlib, "import_module", _raise_blocked)
    with pytest.raises(PdfDependencyUnavailableError):
        require_pymupdf()


@pytest.mark.local_model
def test_research_adaptive_api_disabled_by_default_and_role_gated(monkeypatch):
    from backend.app.api.v1.endpoints import research_adaptive

    assert settings.ENABLE_RESEARCH_ADAPTIVE_API is False

    # Include router on an isolated FastAPI app or test the dependency guard directly
    client = TestClient(app)
    resp_unauth = client.post("/api/v1/research-adaptive/evaluate", json={})
    assert resp_unauth.status_code in (401, 404)

    # Test dependency guard directly with STUDENT vs ADMIN
    monkeypatch.setattr(settings, "ENABLE_RESEARCH_ADAPTIVE_API", True)
    student_user = SimpleNamespace(role="STUDENT")
    with pytest.raises(Exception) as exc_info:
        research_adaptive.require_research_authorized_user(student_user)
    assert exc_info.value.status_code == 403

    admin_user = SimpleNamespace(role="ADMIN")
    assert research_adaptive.require_research_authorized_user(admin_user) is admin_user

    payload = research_adaptive.EvaluateRequest(
        state=research_adaptive.TopicStateInput(
            learner_ref="l1",
            topic_id="t1",
            topic_title="Electrostatics",
            completed_attempts=6,
            correct_attempts=4,
            incorrect_attempts=2,
            ewma_accuracy=0.70,
            last_completed_at=datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc),
            last_success_at=datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc),
            prediction_cutoff_at=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc),
            global_attempts=20,
            global_accuracy=0.70,
        ),
        mode=PredictionMode.RESEARCH_SIMULATION,
    )
    res = research_adaptive.evaluate_research_revision(payload, admin_user)
    assert res["research_only"] is True
    assert res["decision_status"] == "AVAILABLE_RESEARCH_ONLY"
    assert len(res["horizon_curve"]) == 7
