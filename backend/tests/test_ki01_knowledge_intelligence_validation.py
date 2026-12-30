"""
KI-01 Synthetic Behavioral Validation for EduNavika Knowledge Intelligence Engine.

Tests deterministic behavior, temporal correctness, point-in-time leakage prevention,
heuristic mastery/decay/scheduling, and fail-closed research inference contracts
across 12 synthetic learner scenarios using isolated in-memory SQLite fixtures.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.domain.decay_engine.detector import LongitudinalDecayDetector
from backend.app.domain.decay_engine.scheduler import SpacedRepetitionScheduler
from backend.app.domain.enums import (
    EventType,
    MasteryLevel,
    PerformanceTrend,
    RetentionRiskLevel,
    RevisionPriority,
)
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    DecisionStatus,
    LearnerTopicState,
    PredictionMode,
)
from backend.app.domain.prediction.extractor import PointInTimeFeatureExtractor
from backend.app.domain.prediction.research_inference_service import (
    ResearchInferenceService,
)
from backend.app.models.adaptive_models import LearningEvent, TopicPerformance
from backend.app.models.core_models import StudentProfile, User, UserRole
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.knowledge_model import KnowledgeModelService


T0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def isolated_ki_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    user = User(
        id="usr_ki01",
        email="ki01@example.com",
        hashed_password="not-a-real-hash",
        name="KI01 Synthetic Student",
        role=UserRole.STUDENT,
        is_active=True,
    )
    std = Standard(id="std_11", name="Standard 11", grade_number=11)
    subj = Subject(id="subj_phy", standard_id="std_11", name="Physics", code="PHY11")
    chap = Chapter(id="chap_1", subject_id="subj_phy", chapter_number=1, title="Mechanics")
    topic = Topic(id="top_1", chapter_id="chap_1", topic_order=1, title="Kinematics")
    topic2 = Topic(id="top_2", chapter_id="chap_1", topic_order=2, title="Laws of Motion")
    topic3 = Topic(id="top_3", chapter_id="chap_1", topic_order=3, title="Work and Energy")
    student = StudentProfile(id="stu_ki01", user_id="usr_ki01", standard_id="std_11")

    db.add_all([user, std, subj, chap, topic, topic2, topic3, student])
    db.commit()
    try:
        yield db, student, topic
    finally:
        db.close()
        engine.dispose()


def _ev(
    *,
    student_id: str = "stu_ki01",
    topic_id: str = "top_1",
    ts: datetime,
    correctness: Optional[bool],
    event_type: EventType = EventType.PRACTICE,
    response_time_ms: Optional[int] = 12000,
    hint_used: Optional[bool] = False,
    idempotency_key: Optional[str] = None,
    event_id: Optional[str] = None,
) -> LearningEvent:
    return LearningEvent(
        id=event_id or str(uuid.uuid4()),
        student_id=student_id,
        topic_id=topic_id,
        event_type=event_type,
        timestamp=ts,
        created_at=ts,
        correctness=correctness,
        response_time_ms=response_time_ms,
        hint_used=hint_used,
        idempotency_key=idempotency_key,
    )


def test_01_new_learner_limited_history(isolated_ki_db):
    db, student, topic = isolated_ki_db
    events = [
        _ev(ts=T0, correctness=True, response_time_ms=15000),
        _ev(ts=T0 + timedelta(hours=1), correctness=False, response_time_ms=22000),
    ]
    db.add_all(events)
    db.add(
        TopicPerformance(
            student_id=student.id,
            topic_id=topic.id,
            total_attempts=2,
            correct_attempts=1,
            accuracy=50.0,
            mastery_state=MasteryLevel.NOVICE,
            last_activity_at=events[-1].timestamp,
            last_success_at=events[0].timestamp,
        )
    )
    db.commit()

    cutoff = T0 + timedelta(hours=2)
    feats = PointInTimeFeatureExtractor.extract_from_db(
        db=db,
        student_id=student.id,
        topic_id=topic.id,
        cutoff_timestamp=cutoff,
    )
    assert feats.cumulative_topic_attempts == 2
    assert feats.cumulative_topic_correct_count == 1
    assert feats.cumulative_topic_accuracy == pytest.approx(50.0)
    assert feats.is_first_topic_attempt is False

    profile = KnowledgeModelService.calculate_topic_profile(db, student.id, topic)
    assert profile.total_attempts == 2
    assert profile.trend == PerformanceTrend.INSUFFICIENT_DATA
    assert profile.mastery_level in (MasteryLevel.NOVICE, MasteryLevel.DEVELOPING)


def test_02_consistently_high_performance(isolated_ki_db):
    db, student, topic = isolated_ki_db
    events = [
        _ev(ts=T0 + timedelta(days=i), correctness=True, response_time_ms=8000, hint_used=False)
        for i in range(10)
    ]
    db.add_all(events)
    db.add(
        TopicPerformance(
            student_id=student.id,
            topic_id=topic.id,
            total_attempts=10,
            correct_attempts=10,
            accuracy=100.0,
            mastery_state=MasteryLevel.MASTERED,
            last_activity_at=events[-1].timestamp,
            last_success_at=events[-1].timestamp,
        )
    )
    db.commit()

    cutoff = T0 + timedelta(days=10)
    feats = PointInTimeFeatureExtractor.extract(
        student_id=student.id,
        topic_id=topic.id,
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.cumulative_topic_attempts == 10
    assert feats.cumulative_topic_accuracy == pytest.approx(100.0)
    assert feats.ewma_topic_accuracy == pytest.approx(100.0)
    assert feats.hint_rate == pytest.approx(0.0)

    profile = KnowledgeModelService.calculate_topic_profile(db, student.id, topic)
    assert profile.accuracy == pytest.approx(100.0)
    assert profile.mastery_level == MasteryLevel.MASTERED
    assert profile.retention_risk == RetentionRiskLevel.LOW


def test_03_declining_recent_accuracy(isolated_ki_db):
    db, student, topic = isolated_ki_db
    events: List[LearningEvent] = []
    for i in range(5):
        events.append(_ev(ts=T0 + timedelta(days=i), correctness=True, response_time_ms=9000))
    for i in range(5, 9):
        events.append(_ev(ts=T0 + timedelta(days=i), correctness=False, response_time_ms=25000))
    db.add_all(events)
    db.commit()

    cutoff = T0 + timedelta(days=9, hours=1)
    feats = PointInTimeFeatureExtractor.extract(
        student_id=student.id,
        topic_id=topic.id,
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.cumulative_topic_accuracy == pytest.approx(55.56, abs=0.05)
    assert feats.ewma_topic_accuracy is not None
    assert feats.ewma_topic_accuracy < feats.cumulative_topic_accuracy

    profile = KnowledgeModelService.calculate_topic_profile(db, student.id, topic)
    assert profile.trend == PerformanceTrend.DECLINING


def test_04_long_practice_gaps():
    events = [
        _ev(ts=T0, correctness=True, response_time_ms=8000),
        _ev(ts=T0 + timedelta(days=1), correctness=True, response_time_ms=8500),
        _ev(ts=T0 + timedelta(days=2), correctness=True, response_time_ms=9000),
        _ev(ts=T0 + timedelta(days=32), correctness=False, response_time_ms=22000),
    ]
    cutoff = T0 + timedelta(days=45)
    feats = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.delta_t_topic_days == pytest.approx(13.0)
    assert feats.delta_t_success_days == pytest.approx(43.0)

    detector = LongitudinalDecayDetector()
    signals = detector.detect_for_topic(
        student_id="stu_ki01",
        topic_id="top_1",
        events=events,
    )
    assert len(signals) >= 1
    assert signals[0].evidence_strength in ("STRONG", "MODERATE", "WEAK")
    assert isinstance(signals[0].prior_performance_reference, dict)
    assert isinstance(signals[0].later_performance_reference, dict)

    sched = SpacedRepetitionScheduler.schedule_from_signal(
        signals[0],
        now=T0 + timedelta(days=32, hours=1),
    )
    assert sched.priority in (RevisionPriority.URGENT, RevisionPriority.HIGH)


def test_05_frequent_successful_revision():
    events = [
        _ev(
            ts=T0 + timedelta(days=i * 2),
            correctness=True,
            event_type=EventType.REVISION if i % 2 == 1 else EventType.PRACTICE,
        )
        for i in range(6)
    ]
    cutoff = T0 + timedelta(days=11)
    feats = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.cumulative_revision_count == 3
    assert feats.cumulative_practice_count == 3
    assert feats.cumulative_topic_accuracy == pytest.approx(100.0)

    topic_perf = TopicPerformance(
        student_id="stu_ki01",
        topic_id="top_1",
        mastery_state=MasteryLevel.MASTERED,
        accuracy=100.0,
        total_attempts=6,
        correct_attempts=6,
        revision_count=3,
    )
    sched = SpacedRepetitionScheduler.schedule_baseline_maintenance(
        student_id="stu_ki01",
        topic_id="top_1",
        topic_perf=topic_perf,
        now=cutoff,
    )
    assert sched.priority == RevisionPriority.LOW
    assert (sched.recommended_revision_at - cutoff).days >= 14

    # Defensive regression: uncommitted TopicPerformance with revision_count=None must not crash
    topic_perf_none = TopicPerformance(
        student_id="stu_ki01",
        topic_id="top_1",
        mastery_state=MasteryLevel.MASTERED,
        accuracy=100.0,
        total_attempts=1,
        correct_attempts=1,
    )
    sched_none = SpacedRepetitionScheduler.schedule_baseline_maintenance(
        student_id="stu_ki01",
        topic_id="top_1",
        topic_perf=topic_perf_none,
        now=cutoff,
    )
    assert (sched_none.recommended_revision_at - cutoff).days == 1


def test_06_repeated_mistakes(isolated_ki_db):
    db, student, topic = isolated_ki_db
    events = [
        _ev(ts=T0 + timedelta(hours=i), correctness=False, response_time_ms=18000)
        for i in range(5)
    ]
    db.add_all(events)
    db.add(
        TopicPerformance(
            student_id=student.id,
            topic_id=topic.id,
            total_attempts=5,
            correct_attempts=0,
            accuracy=0.0,
            mastery_state=MasteryLevel.NOVICE,
            last_activity_at=events[-1].timestamp,
            last_success_at=None,
        )
    )
    db.commit()

    cutoff = T0 + timedelta(hours=6)
    feats = PointInTimeFeatureExtractor.extract(
        student_id=student.id,
        topic_id=topic.id,
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.cumulative_topic_correct_count == 0
    assert feats.has_prior_topic_success is False
    assert feats.delta_t_success_days is None
    assert feats.cumulative_topic_accuracy == pytest.approx(0.0)

    profile = KnowledgeModelService.calculate_topic_profile(db, student.id, topic)
    assert profile.mastery_level == MasteryLevel.NOVICE
    assert profile.retention_risk == RetentionRiskLevel.HIGH


def test_07_missing_response_time_information():
    events = [
        _ev(ts=T0, correctness=True, response_time_ms=None),
        _ev(ts=T0 + timedelta(hours=1), correctness=True, response_time_ms=None),
        _ev(ts=T0 + timedelta(hours=2), correctness=False, response_time_ms=None),
    ]
    cutoff = T0 + timedelta(hours=3)
    feats = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.latency_is_missing is True
    assert feats.mean_response_time_ms is None
    assert feats.median_response_time_ms is None
    assert feats.latency_trend_ratio is None


def test_08_excessive_hint_usage():
    events = [
        _ev(ts=T0 + timedelta(hours=i), correctness=True, hint_used=True)
        for i in range(5)
    ]
    cutoff = T0 + timedelta(hours=6)
    feats = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats.hint_data_is_missing is False
    assert feats.cumulative_hint_count == 5
    assert feats.hint_rate == pytest.approx(1.0)
    assert feats.last_attempt_hint_used is True


def test_09_multiple_independent_skills():
    events = [
        _ev(topic_id="top_1", ts=T0, correctness=True),
        _ev(topic_id="top_2", ts=T0 + timedelta(hours=1), correctness=False),
        _ev(topic_id="top_3", ts=T0 + timedelta(hours=2), correctness=True),
        _ev(topic_id="top_2", ts=T0 + timedelta(hours=3), correctness=True),
    ]
    cutoff = T0 + timedelta(hours=4)
    feats_t1 = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=events,
    )
    assert feats_t1.cumulative_topic_attempts == 1
    assert feats_t1.cumulative_global_attempts == 4
    assert feats_t1.intervening_event_count == 3
    assert feats_t1.intervening_distinct_topics_count == 2
    assert feats_t1.cumulative_global_accuracy == pytest.approx(75.0)


def test_10_out_of_order_and_future_cutoff_events():
    e_late = _ev(ts=T0 + timedelta(hours=5), correctness=False, event_id="e3")
    e_early = _ev(ts=T0 + timedelta(hours=1), correctness=True, event_id="e1")
    e_future = _ev(ts=T0 + timedelta(hours=10), correctness=False, event_id="e4")
    e_mid = _ev(ts=T0 + timedelta(hours=3), correctness=True, event_id="e2")

    cutoff = T0 + timedelta(hours=6)
    feats_shuffled = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=[e_late, e_future, e_early, e_mid],
    )
    feats_ordered = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=[e_early, e_mid, e_late],
    )
    assert feats_shuffled.cumulative_topic_attempts == 3
    assert feats_shuffled.ewma_topic_accuracy == feats_ordered.ewma_topic_accuracy
    assert feats_shuffled.delta_t_topic_seconds == feats_ordered.delta_t_topic_seconds


def test_11_duplicate_learning_events_behavior():
    ev1 = _ev(ts=T0, correctness=True, idempotency_key="dup_k1", event_id="a1")
    ev2 = _ev(ts=T0, correctness=False, idempotency_key="dup_k2", event_id="a2")
    cutoff = T0 + timedelta(hours=1)
    feats_ab = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=[ev1, ev2],
    )
    feats_ba = PointInTimeFeatureExtractor.extract(
        student_id="stu_ki01",
        topic_id="top_1",
        cutoff_timestamp=cutoff,
        events=[ev2, ev1],
    )
    assert feats_ab.ewma_topic_accuracy == feats_ba.ewma_topic_accuracy


def test_12_cold_start_and_fail_closed_research_engine(isolated_ki_db):
    db, student, topic = isolated_ki_db
    cutoff = T0 + timedelta(days=1)
    feats = PointInTimeFeatureExtractor.extract(
        student_id=student.id,
        topic_id=topic.id,
        cutoff_timestamp=cutoff,
        events=[],
    )
    assert feats.is_first_topic_attempt is True
    assert feats.has_prior_topic_interaction is False
    assert feats.topic_accuracy_is_missing is True

    profile = KnowledgeModelService.calculate_topic_profile(db, student.id, topic)
    assert profile.mastery_level == MasteryLevel.UNASSESSED
    assert profile.retention_risk == RetentionRiskLevel.UNASSESSED

    engine = AdaptiveRevisionDecisionEngine(inference_service=ResearchInferenceService())
    cold_state = LearnerTopicState(
        learner_ref=student.id,
        topic_id=topic.id,
        topic_title=topic.title,
        completed_attempts=0,
        correct_attempts=0,
        incorrect_attempts=0,
    )
    decision_cold = engine.evaluate_decision(cold_state, mode=PredictionMode.RESEARCH_SIMULATION)
    assert decision_cold.decision_status == DecisionStatus.INSUFFICIENT_HISTORY
    assert decision_cold.recommended_action == "PRACTICE"

    warm_state = LearnerTopicState(
        learner_ref=student.id,
        topic_id=topic.id,
        topic_title=topic.title,
        completed_attempts=5,
        correct_attempts=4,
        incorrect_attempts=1,
        ewma_accuracy=0.8,
        last_completed_at=T0,
        last_success_at=T0,
        first_completed_at=T0 - timedelta(days=5),
        prediction_cutoff_at=T0 + timedelta(hours=2),
        global_attempts=10,
        global_accuracy=0.8,
        heuristic_mastery_level="PROFICIENT",
    )
    decision_sim = engine.evaluate_decision(warm_state, mode=PredictionMode.RESEARCH_SIMULATION)
    assert decision_sim.decision_status in (
        DecisionStatus.MODEL_UNAVAILABLE,
        DecisionStatus.AVAILABLE_RESEARCH_ONLY,
    )
    assert decision_sim.recommended_action in ("REVIEW", "REVISION", "PRACTICE")
