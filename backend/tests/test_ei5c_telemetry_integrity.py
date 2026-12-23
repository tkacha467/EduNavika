"""
EI-5C Focused Regression Tests: Student Learning Telemetry Integrity & Profile Verification.

Covers:
- Missing hint telemetry (hint_used=None) vs explicit zero hints (hint_used=False)
- EventRecorderService idempotency_key deduplication
- Point-in-time consistency across observed_behaviour AND estimated_mastery
  (future events and backfilled events strictly excluded from mastery_level/retention_risk)
- Longitudinal R3->R4 display-only retention classification (UNASSISTED vs INTERVENTION_ASSISTED)
- Practice submission API -> LearningEvent -> updated GET /api/v1/students/me/learning-profile
- Frozen 39-feature research contract unchanged
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import (
    ContentType,
    EventType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    UserRole,
)
from backend.app.domain.prediction.longitudinal_contracts import FEATURE_SPEC_VERSION, MODEL_FEATURE_COLUMNS
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    InterventionExposure,
    LongitudinalCycle,
    LongitudinalRoundRecord,
)
from backend.app.services.event_recorder import EventRecorderService
from backend.app.services.student_learning_profile_service import StudentLearningProfileService


def _seed_ei5c(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI5C {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(phy)
    db_session.flush()
    ch = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
    db_session.add(ch)
    db_session.flush()
    t1 = Topic(chapter_id=ch.id, topic_order=1, title="Kinematic Equations", is_active=True)
    t2 = Topic(chapter_id=ch.id, topic_order=2, title="Free Fall", is_active=True)
    db_session.add_all([t1, t2])
    db_session.flush()
    lc = LearningContent(id=str(uuid.uuid4()), topic_id=t1.id, content_type=ContentType.TEXT, title="Kin", content_text="v = u + at")
    mcq = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=t1.id,
        question_text="If u = 0, a = 2 m/s², t = 3 s, what is v?",
        option_a="6 m/s",
        option_b="4 m/s",
        option_c="8 m/s",
        option_d="10 m/s",
        correct_option=OptionKey.A,
        explanation="v = u + at = 6 m/s.",
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.APPROVED,
        language="en",
        formal_assessment_eligible=True,
    )
    user = User(
        id=str(uuid.uuid4()),
        email=f"stu_ei5c_{uuid.uuid4().hex[:5]}@test.edu",
        name="Student EI5C",
        hashed_password=get_password_hash("TestPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=user.id, standard_id=std11.id, preferred_language="en")
    db_session.add_all([lc, mcq, stu])
    db_session.commit()
    return phy, t1, t2, mcq, user, stu


def test_ei5c_hint_telemetry_unknown_vs_zero_and_idempotency(db_session):
    _, t1, t2, _, _, stu = _seed_ei5c(db_session)
    now = datetime.now(timezone.utc) + timedelta(minutes=1)

    # 1. Unknown hint_used=None -> hint_telemetry_available=False (NOT fabricated zero!)
    ev1 = EventRecorderService.record_event(
        db=db_session,
        student_id=stu.id,
        topic_id=t1.id,
        event_type=EventType.MCQ_ATTEMPT,
        timestamp=now - timedelta(hours=2),
        correctness=True,
        response_time_ms=4000,
        hint_used=None,
        idempotency_key="ei5c-idem-1",
    )
    assert ev1.event_metadata["hint_telemetry_available"] is False

    # Duplicate submission with same idempotency_key returns existing row (no duplicate)
    ev1_dup = EventRecorderService.record_event(
        db=db_session,
        student_id=stu.id,
        topic_id=t1.id,
        event_type=EventType.MCQ_ATTEMPT,
        timestamp=now - timedelta(hours=1),
        correctness=False,
        response_time_ms=9000,
        hint_used=None,
        idempotency_key="ei5c-idem-1",
    )
    assert ev1_dup.id == ev1.id
    assert db_session.query(LearningEvent).filter(LearningEvent.topic_id == t1.id).count() == 1

    # 2. Explicit hint_used=False -> hint_telemetry_available=True, hint_rate=0.0
    ev2 = EventRecorderService.record_event(
        db=db_session,
        student_id=stu.id,
        topic_id=t2.id,
        event_type=EventType.PRACTICE,
        timestamp=now - timedelta(hours=2),
        correctness=True,
        response_time_ms=3000,
        hint_used=False,
        idempotency_key="ei5c-idem-2",
    )
    assert ev2.event_metadata["hint_telemetry_available"] is True
    db_session.commit()

    svc = StudentLearningProfileService(db_session)
    p1 = svc.build_profile(student=stu, topic_id=t1.id, as_of=now)["topics"][0]
    p2 = svc.build_profile(student=stu, topic_id=t2.id, as_of=now)["topics"][0]
    assert p1["observed_behaviour"]["hint_telemetry_available"] is False
    assert p1["observed_behaviour"]["hint_rate"] is None
    assert p2["observed_behaviour"]["hint_telemetry_available"] is True
    assert p2["observed_behaviour"]["hint_rate"] == 0.0


def test_ei5c_point_in_time_mastery_and_longitudinal_classification(db_session):
    _, t1, _, _, _, stu = _seed_ei5c(db_session)
    cutoff = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)

    # Frozen 39-feature research contract untouched
    assert FEATURE_SPEC_VERSION == "1.0.0"
    assert len(MODEL_FEATURE_COLUMNS) == 39

    # 5 correct events strictly <= cutoff
    for i in range(5):
        ts = cutoff - timedelta(days=5 - i)
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()), student_id=stu.id, topic_id=t1.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                correctness=True, response_time_ms=3500, hint_used=False,
            )
        )
    # 5 wrong events AFTER cutoff + 1 backfilled event (timestamp < cutoff, created_at > cutoff)
    for i in range(5):
        ts = cutoff + timedelta(hours=i + 1)
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()), student_id=stu.id, topic_id=t1.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                correctness=False, response_time_ms=2000, hint_used=True,
            )
        )
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=stu.id, topic_id=t1.id,
            event_type=EventType.PRACTICE, timestamp=cutoff - timedelta(hours=1),
            created_at=cutoff + timedelta(hours=2), correctness=False, response_time_ms=2000, hint_used=True,
        )
    )

    # Seed longitudinal cycle with R3 + R4 + intervening practice -> INTERVENTION_ASSISTED
    proto = AssessmentProtocol(
        id=str(uuid.uuid4()),
        version=f"v1.0-ei5c-{uuid.uuid4().hex[:4]}",
        name="EI-5C Protocol",
        r4_min_delay_hours=120,
        r4_target_delay_hours=168,
        r4_max_delay_hours=240,
        r5_min_delay_hours=432,
        r5_target_delay_hours=504,
        r5_max_delay_hours=672,
        config_digest="ei5c-digest-0001",
    )
    db_session.add(proto)
    db_session.flush()
    cyc = LongitudinalCycle(
        id=str(uuid.uuid4()),
        student_id=stu.id,
        topic_id=t1.id,
        protocol_id=proto.id,
        lifecycle_state="IN_PROGRESS",
    )
    db_session.add(cyc)
    db_session.flush()
    r3_ts = cutoff - timedelta(days=3)
    r4_ts = cutoff - timedelta(hours=2)
    db_session.add_all(
        [
            LongitudinalRoundRecord(
                id=str(uuid.uuid4()), cycle_id=cyc.id, round_number=3, round_type="IMMEDIATE_POST",
                lifecycle_state="COMPLETED", normalized_score=0.90, submitted_at=r3_ts,
            ),
            LongitudinalRoundRecord(
                id=str(uuid.uuid4()), cycle_id=cyc.id, round_number=4, round_type="DELAYED_RECALL",
                lifecycle_state="COMPLETED", normalized_score=0.70, submitted_at=r4_ts,
            ),
            InterventionExposure(
                id=str(uuid.uuid4()), cycle_id=cyc.id, student_id=stu.id, topic_id=t1.id,
                intervention_type="PRACTICE", occurred_at=cutoff - timedelta(days=1),
                source_system="PRACTICE",
                dedup_key=f"ei5c-exp-{uuid.uuid4().hex[:8]}",
            ),
        ]
    )
    db_session.commit()

    prof = StudentLearningProfileService(db_session).build_profile(student=stu, topic_id=t1.id, as_of=cutoff)["topics"][0]
    assert prof["evidence_status"]["evaluative_events_count"] == 5
    assert prof["evidence_status"]["future_events_excluded_count"] == 6
    assert prof["observed_behaviour"]["accuracy_percent"] == 100.0
    # estimated_mastery MUST reflect point-in-time causal_events (MASTERED/LOW), NOT future wrong events!
    assert prof["estimated_mastery"]["mastery_level"] == "MASTERED"
    assert prof["estimated_mastery"]["retention_risk"] == "LOW"
    assert prof["longitudinal_state"]["r3_to_r4_retention_delta_observed"] == -0.2
    assert prof["longitudinal_state"]["retention_classification"] == "INTERVENTION_ASSISTED"
    assert prof["longitudinal_state"]["intervening_practice_count"] == 1
    assert prof["forgetting_forecast"]["status"] == "NOT_READY"
    assert prof["forgetting_forecast"]["probability"] is None


def test_ei5c_practice_submission_updates_learning_profile_api(client, db_session):
    phy, t1, _, mcq, user, stu = _seed_ei5c(db_session)
    tok = client.post("/api/v1/auth/login", json={"email": user.email, "password": "TestPass123!"}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # Submit practice answer via /api/v1/attempts
    r_att = client.post(
        "/api/v1/attempts",
        json={
            "student_id": stu.id,
            "topic_id": t1.id,
            "mcq_id": mcq.id,
            "selected_option": "A",
            "response_time_ms": 4200,
            "hint_requested": False,
        },
        headers=hdr,
    )
    assert r_att.status_code == 201
    assert r_att.json()["is_correct"] is True

    # Profile immediately reflects the recorded LearningEvent
    r_prof = client.get(
        "/api/v1/students/me/learning-profile",
        params={"subject_id": phy.code, "topic_id": t1.id},
        headers=hdr,
    )
    assert r_prof.status_code == 200
    tp = r_prof.json()["topics"][0]
    assert tp["evidence_status"]["evaluative_events_count"] == 1
    assert tp["observed_behaviour"]["accuracy_percent"] == 100.0
    assert tp["observed_behaviour"]["hint_telemetry_available"] is True
    assert tp["observed_behaviour"]["hint_rate"] == 0.0
    assert tp["forgetting_forecast"]["status"] == "NOT_READY"
