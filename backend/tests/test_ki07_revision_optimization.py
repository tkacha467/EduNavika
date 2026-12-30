"""
KI-07 Comprehensive Regression Suite for Capacity-Constrained Revision Optimization.

Covers all 20 required scenarios on isolated in-memory SQLite fixtures.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import Base
from backend.app.domain.enums import (
    EventType,
    MasteryLevel,
    RevisionCompletionState,
    RevisionPriority,
)
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    DecisionStatus,
    LearnerTopicState,
    PredictionMode,
)
from backend.app.domain.prediction.research_inference_service import ResearchInferenceService
from backend.app.models.adaptive_models import LearningEvent, RevisionPlan, TopicPerformance
from backend.app.models.core_models import StudentProfile, User, UserRole
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.revision_planner import RevisionPlannerService


NOW = datetime(2026, 3, 1, 9, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def ki07_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    u1 = User(
        id="usr_ki07",
        email="ki07@example.com",
        hashed_password="hash",
        name="KI07 Student",
        role=UserRole.STUDENT,
        is_active=True,
    )
    std = Standard(id="std_11", name="Standard 11", grade_number=11)
    s_phy = Subject(id="subj_phy", standard_id="std_11", name="Physics", code="PHY11")
    s_che = Subject(id="subj_che", standard_id="std_11", name="Chemistry", code="CHE11")
    s_mat = Subject(id="subj_mat", standard_id="std_11", name="Mathematics", code="MAT11")

    c_phy = Chapter(id="chap_phy", subject_id="subj_phy", chapter_number=1, title="Mechanics")
    c_che = Chapter(id="chap_che", subject_id="subj_che", chapter_number=1, title="Atomic Structure")
    c_mat = Chapter(id="chap_mat", subject_id="subj_mat", chapter_number=1, title="Sets")

    t1 = Topic(id="top_1", chapter_id="chap_phy", topic_order=1, title="Kinematics", is_active=True)
    t2 = Topic(id="top_2", chapter_id="chap_che", topic_order=1, title="Orbitals", is_active=True)
    t3 = Topic(id="top_3", chapter_id="chap_mat", topic_order=1, title="Relations", is_active=True)
    t_inactive = Topic(id="top_inactive", chapter_id="chap_phy", topic_order=2, title="Retired", is_active=False)

    stu = StudentProfile(id="stu_ki07", user_id="usr_ki07", standard_id="std_11")
    db.add_all([u1, std, s_phy, s_che, s_mat, c_phy, c_che, c_mat, t1, t2, t3, t_inactive, stu])
    db.commit()
    try:
        yield db, stu, [t1, t2, t3, t_inactive]
    finally:
        db.close()
        engine.dispose()


def _seed_perf(db, stu_id: str, topic_id: str, acc: float, mastery: MasteryLevel, days_ago: int = 5):
    ts = NOW - timedelta(days=days_ago)
    db.add(
        TopicPerformance(
            student_id=stu_id,
            topic_id=topic_id,
            total_attempts=5,
            correct_attempts=int(round(5 * acc / 100.0)),
            accuracy=acc,
            mastery_state=mastery,
            last_activity_at=ts,
            last_success_at=ts if acc > 0 else None,
        )
    )
    for i in range(5):
        db.add(
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=stu_id,
                topic_id=topic_id,
                event_type=EventType.PRACTICE,
                timestamp=ts - timedelta(minutes=i * 10),
                correctness=(i < int(round(5 * acc / 100.0))),
            )
        )
    db.commit()


def test_01_02_cold_start_and_no_candidates(ki07_db):
    db, stu, _ = ki07_db
    resp = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=45, now=NOW
    )
    assert resp.total_revisions == 0
    assert resp.allocated_study_minutes == 0
    assert resp.unallocated_study_minutes == 45
    assert resp.plan_provenance == "HEURISTIC_ONLY"


def test_03_04_05_06_16_multiple_urgent_zero_and_insufficient_budget(ki07_db):
    db, stu, _ = ki07_db
    _seed_perf(db, stu.id, "top_1", 20.0, MasteryLevel.NOVICE, days_ago=10)
    _seed_perf(db, stu.id, "top_2", 25.0, MasteryLevel.NOVICE, days_ago=8)
    _seed_perf(db, stu.id, "top_3", 85.0, MasteryLevel.PROFICIENT, days_ago=2)

    # Zero budget -> all deferred
    resp_zero = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=0, now=NOW
    )
    assert resp_zero.total_revisions == 3
    assert resp_zero.deferred_count == 3
    assert resp_zero.allocated_study_minutes == 0
    assert all(r.scheduling_status == "DEFERRED" for r in resp_zero.revisions)
    assert all("STUDY_BUDGET_ZERO" in r.reason_codes for r in resp_zero.revisions)

    # Insufficient daily budget (30 min -> fits one 25-min URGENT item, defers others)
    resp_tight = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=30, horizon_days=1, now=NOW
    )
    assert resp_tight.allocated_study_minutes <= 30
    assert resp_tight.deferred_count >= 1
    scheduled = [r for r in resp_tight.revisions if r.scheduling_status == "SCHEDULED"]
    assert len(scheduled) == 1
    assert scheduled[0].topic_id == "top_1"  # lowest accuracy URGENT first
    assert len({r.subject_id for r in resp_tight.revisions}) == 3


def test_07_08_duplicate_candidates_and_overdue(ki07_db):
    db, stu, _ = ki07_db
    _seed_perf(db, stu.id, "top_1", 40.0, MasteryLevel.NOVICE, days_ago=12)
    db.add(
        RevisionPlan(
            student_id=stu.id,
            topic_id="top_1",
            recommended_revision_at=NOW - timedelta(days=3),
            priority=RevisionPriority.HIGH,
            reason="Overdue plan",
            completion_state=RevisionCompletionState.PENDING,
        )
    )
    db.commit()

    resp = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=60, now=NOW
    )
    topic_ids = [r.topic_id for r in resp.revisions]
    assert len(topic_ids) == len(set(topic_ids)) == 1


def test_09_10_completed_and_missed_revision_feedback(ki07_db):
    db, stu, _ = ki07_db
    _seed_perf(db, stu.id, "top_1", 40.0, MasteryLevel.NOVICE, days_ago=6)
    RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=60, now=NOW
    )
    # Missed -> escalates / reschedules
    missed = RevisionPlannerService.record_revision_outcome(db, stu.id, "top_1", completed=False, now=NOW)
    assert missed is not None
    assert missed.completion_state == RevisionCompletionState.PENDING
    assert missed.priority in (RevisionPriority.HIGH, RevisionPriority.URGENT)

    # Completed -> marks COMPLETED
    done = RevisionPlannerService.record_revision_outcome(db, stu.id, "top_1", completed=True, now=NOW)
    assert done is not None
    assert done.completion_state == RevisionCompletionState.COMPLETED


def test_11_13_14_15_preferences_duration_timezone_and_tie_breaking(ki07_db):
    db, stu, _ = ki07_db
    _seed_perf(db, stu.id, "top_1", 20.0, MasteryLevel.NOVICE, days_ago=5)
    _seed_perf(db, stu.id, "top_2", 20.0, MasteryLevel.NOVICE, days_ago=5)

    naive_now = datetime(2026, 3, 1, 9, 0, 0)
    resp1 = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=30, horizon_days=2, now=naive_now, goal_topic_ids={"top_2"}
    )
    resp2 = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=30, horizon_days=2, now=NOW, goal_topic_ids={"top_2"}
    )
    assert [r.topic_id for r in resp1.revisions] == [r.topic_id for r in resp2.revisions]
    assert resp1.revisions[0].topic_id == "top_2"  # goal_topic_ids tie-breaker
    assert all(r.duration_is_estimated is True for r in resp1.revisions)


def test_12_17_invalid_topic_and_existing_compatibility(ki07_db):
    db, stu, _ = ki07_db
    with pytest.raises(ValueError):
        RevisionPlannerService.get_capacity_constrained_revision_plan(db, "nonexistent_stu", daily_budget_minutes=30)

    _seed_perf(db, stu.id, "top_1", 50.0, MasteryLevel.DEVELOPING, days_ago=3)
    unconstrained = RevisionPlannerService.get_or_create_revision_plan(db, stu.id, now=NOW)
    same_unconstrained = RevisionPlannerService.get_capacity_constrained_revision_plan(
        db, stu.id, daily_budget_minutes=None, now=NOW
    )
    assert unconstrained.total_revisions == same_unconstrained.total_revisions == 1


def test_18_19_20_isolation_model_unavailable_and_unauthorized():
    assert settings.ENABLE_RESEARCH_ADAPTIVE_API is False
    engine = AdaptiveRevisionDecisionEngine(inference_service=ResearchInferenceService())
    st = LearnerTopicState(
        learner_ref="stu_1", topic_id="top_1", topic_title="Kinematics",
        completed_attempts=5, correct_attempts=4, incorrect_attempts=1,
        ewma_accuracy=0.8, last_completed_at=NOW, last_success_at=NOW,
        prediction_cutoff_at=NOW + timedelta(hours=1),
        global_attempts=10, global_accuracy=0.8, heuristic_mastery_level="PROFICIENT",
    )
    dec = engine.evaluate_decision(st, mode=PredictionMode.MODEL_UNAVAILABLE)
    assert dec.decision_status == DecisionStatus.MODEL_UNAVAILABLE

    from backend.app.api.v1.endpoints import research_adaptive
    with pytest.raises(Exception) as exc:
        research_adaptive.require_research_authorized_user(SimpleNamespace(role="STUDENT"))
    assert exc.value.status_code == 403
