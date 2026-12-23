"""
EI-5B Focused Verification Tests: Unified Student Learning Profile Engine.

Covers:
- Empty history (NO_EVIDENCE, UNASSESSED, NOT_READY forecast, probability=None)
- Sparse history (provisional LOW tier, missing trend & CV)
- Sufficient operational observations (>= 5 events, winsorized latency outlier, EWMA, trend, CV)
- Missing hint telemetry (hint_used=None) vs explicit zero hints (hint_used=False)
- Repeated mistakes & resolution rate without duplicate counting across LearningEvent & Answer
- Future-event & backfilled-event exclusion (timestamp > as_of, created_at > as_of)
- Frozen 39-feature research contract preserved
- Cross-student isolation & curriculum authorization (403 on unauthorized standard)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import (
    AttemptStatus,
    ContentType,
    EventType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    UserRole,
)
from backend.app.domain.prediction.longitudinal_contracts import FEATURE_SPEC_VERSION, MODEL_FEATURE_COLUMNS
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import Answer, Assessment, Attempt, MCQQuestion
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.student_learning_profile_service import MAX_LATENCY_MS, StudentLearningProfileService


def _seed_ei5b(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI5B {uuid.uuid4().hex[:4]}", is_active=True)
    std12 = Standard(grade_number=12, name=f"Std 12 EI5B {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add_all([std11, std12])
    db_session.flush()

    phy11 = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    phy12 = Subject(standard_id=std12.id, name="Physics XII", code="PHY12", is_active=True)
    db_session.add_all([phy11, phy12])
    db_session.flush()

    ch11 = Chapter(subject_id=phy11.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
    ch12 = Chapter(subject_id=phy12.id, chapter_number=1, title="Electric Charges", is_active=True)
    db_session.add_all([ch11, ch12])
    db_session.flush()

    t11 = Topic(chapter_id=ch11.id, topic_order=1, title="Kinematic Equations", is_active=True)
    t11_sparse = Topic(chapter_id=ch11.id, topic_order=2, title="Relative Velocity", is_active=True)
    t12 = Topic(chapter_id=ch12.id, topic_order=1, title="Coulomb Law", is_active=True)
    db_session.add_all([t11, t11_sparse, t12])
    db_session.flush()

    pw_hash = get_password_hash("TestPass123!")
    u1 = User(id=str(uuid.uuid4()), email=f"s1_{uuid.uuid4().hex[:5]}@test.edu", name="Stu 1", hashed_password=pw_hash, role=UserRole.STUDENT, is_active=True)
    u2 = User(id=str(uuid.uuid4()), email=f"s2_{uuid.uuid4().hex[:5]}@test.edu", name="Stu 2", hashed_password=pw_hash, role=UserRole.STUDENT, is_active=True)
    ut = User(id=str(uuid.uuid4()), email=f"t1_{uuid.uuid4().hex[:5]}@test.edu", name="Teacher 1", hashed_password=pw_hash, role=UserRole.TEACHER, is_active=True)
    db_session.add_all([u1, u2, ut])
    db_session.flush()

    s1 = StudentProfile(id=str(uuid.uuid4()), user_id=u1.id, standard_id=std11.id, preferred_language="en")
    s2 = StudentProfile(id=str(uuid.uuid4()), user_id=u2.id, standard_id=std11.id, preferred_language="en")
    tp = TeacherProfile(id=str(uuid.uuid4()), user_id=ut.id)
    db_session.add_all([s1, s2, tp])
    db_session.flush()

    lc = LearningContent(id=str(uuid.uuid4()), topic_id=t11.id, content_type=ContentType.TEXT, title="Kin", content_text="v = u + at")
    q1 = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t11.id, question_text="Q1?",
        option_a="1", option_b="2", option_c="3", option_d="4",
        correct_option=OptionKey.A, explanation="E", difficulty=QuestionDifficulty.MEDIUM,
        status=QuestionStatus.DRAFT, language="en", formal_assessment_eligible=False,
    )
    ass = Assessment(id=str(uuid.uuid4()), teacher_id=tp.id, title="Quiz", topic_id=t11.id)
    db_session.add_all([lc, q1, ass])
    db_session.commit()
    return phy11, phy12, t11, t11_sparse, t12, u1, u2, s1, s2, q1, ass


def test_ei5b_empty_sparse_sufficient_latency_hints_and_future_exclusion(db_session):
    _, _, t11, t11_sparse, _, _, _, s1, _, q1, ass = _seed_ei5b(db_session)
    now = datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc)

    # Frozen 39-feature research contract untouched
    assert FEATURE_SPEC_VERSION == "1.0.0"
    assert len(MODEL_FEATURE_COLUMNS) == 39

    svc = StudentLearningProfileService(db_session)

    # 1. Empty history -> NO_EVIDENCE, UNASSESSED, NOT_READY
    empty_prof = svc.build_profile(student=s1, topic_id=t11.id, as_of=now)
    ep = empty_prof["topics"][0]
    assert ep["evidence_status"]["skill_evidence_tier"] == "NO_EVIDENCE"
    assert ep["evidence_status"]["tier_is_provisional_sample_count"] is True
    assert ep["observed_behaviour"]["accuracy_percent"] is None
    assert ep["observed_behaviour"]["hint_telemetry_available"] is False
    assert ep["observed_behaviour"]["hint_rate"] is None
    assert ep["estimated_mastery"]["mastery_level"] == "UNASSESSED"
    assert ep["estimated_mastery"]["concept_mastery_status"] == "NOT_INFERRED_FROM_TOPIC_LEVEL"
    assert ep["forgetting_forecast"]["status"] == "NOT_READY"
    assert ep["forgetting_forecast"]["probability"] is None

    # 2. Sparse history with MISSING hint telemetry (true SQL NULL — bypasses SQLAlchemy default=False)
    from sqlalchemy import text as sa_text

    for i, corr in enumerate([True, False]):
        ts = now - timedelta(days=2 - i)
        ev_id = str(uuid.uuid4())
        db_session.add(
            LearningEvent(
                id=ev_id, student_id=s1.id, topic_id=t11_sparse.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                correctness=corr, response_time_ms=5000, hint_used=None,
            )
        )
    db_session.flush()
    db_session.execute(
        sa_text("UPDATE learning_events SET hint_used = NULL WHERE topic_id = :tid"),
        {"tid": t11_sparse.id},
    )
    db_session.commit()
    sp = svc.build_profile(student=s1, topic_id=t11_sparse.id, as_of=now)["topics"][0]
    assert sp["evidence_status"]["skill_evidence_tier"] == "LOW"
    assert sp["observed_behaviour"]["accuracy_trend"] is None
    assert sp["observed_behaviour"]["practice_consistency_cv"] is None
    assert sp["observed_behaviour"]["hint_telemetry_available"] is False
    assert sp["observed_behaviour"]["hint_rate"] is None

    # Linked Answers across 3 separate attempts (attempt_id already in LearningEvent -> unlinked_answer_rows_count == 0)
    atts = []
    for days_ago, corr in [(10, False), (7, False), (5, True)]:
        ts = now - timedelta(days=days_ago)
        a_i = Attempt(id=str(uuid.uuid4()), student_id=s1.id, assessment_id=ass.id, status=AttemptStatus.SUBMITTED, started_at=ts)
        db_session.add(a_i)
        db_session.flush()
        atts.append((a_i, ts, corr))
        db_session.add(
            Answer(
                id=str(uuid.uuid4()), attempt_id=a_i.id, question_id=q1.id,
                selected_option=OptionKey.A if corr else OptionKey.B,
                is_correct=corr, response_time_ms=5000, hint_used=False,
                answered_at=ts, created_at=ts,
            )
        )
    # Link the 5 causal learning events to the corresponding attempt IDs so none are unlinked
    pattern = [
        (10, False, 250_000, False, atts[0][0].id),  # latency outlier -> winsorized
        (7, False, 10_000, False, atts[1][0].id),    # repeated mistake on q1
        (5, True, 8_000, False, atts[2][0].id),      # resolved on q1
        (3, True, 6_000, False, atts[2][0].id),
        (1, True, 4_000, False, atts[2][0].id),
    ]
    for days_ago, corr, lat, hint, aid in pattern:
        ts = now - timedelta(days=days_ago)
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()), student_id=s1.id, topic_id=t11.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                attempt_id=aid, correctness=corr, response_time_ms=lat, hint_used=hint,
            )
        )
    # Future event (timestamp > as_of) & backfilled event (created_at > as_of)
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=s1.id, topic_id=t11.id,
            event_type=EventType.PRACTICE, timestamp=now + timedelta(hours=2),
            created_at=now + timedelta(hours=2), correctness=False, response_time_ms=1000, hint_used=True,
        )
    )
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=s1.id, topic_id=t11.id,
            event_type=EventType.PRACTICE, timestamp=now - timedelta(days=2),
            created_at=now + timedelta(hours=1), correctness=False, response_time_ms=1000, hint_used=True,
        )
    )
    db_session.commit()

    tp = svc.build_profile(student=s1, topic_id=t11.id, as_of=now)["topics"][0]
    assert tp["evidence_status"]["skill_evidence_tier"] == "SUFFICIENT"
    assert tp["evidence_status"]["evaluative_events_count"] == 5
    assert tp["evidence_status"]["future_events_excluded_count"] == 2
    assert tp["evidence_status"]["unlinked_answer_rows_count"] == 0
    obs = tp["observed_behaviour"]
    assert obs["accuracy_percent"] == 60.0
    assert obs["latency_winsorized_count"] == 1
    assert obs["latency_cap_ms"] == MAX_LATENCY_MS
    assert obs["hint_telemetry_available"] is True
    assert obs["hint_count"] == 0
    assert obs["hint_rate"] == 0.0
    assert obs["repeated_mistake_count"] == 1
    assert obs["mistake_resolution_rate"] == 1.0
    assert obs["accuracy_trend"] is not None and obs["accuracy_trend"] > 0
    assert obs["practice_consistency_cv"] is not None
    assert tp["forgetting_forecast"]["status"] == "NOT_READY"
    assert tp["forgetting_forecast"]["probability"] is None


def test_ei5b_api_self_isolation_and_curriculum_authorization(client, db_session):
    phy11, _, t11, _, t12, u1, u2, s1, s2, _, _ = _seed_ei5b(db_session)
    # Seed distinct events for s1 vs s2 on t11
    now = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=s1.id, topic_id=t11.id,
            event_type=EventType.PRACTICE, timestamp=now, created_at=now,
            correctness=True, response_time_ms=3000, hint_used=False,
        )
    )
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=s2.id, topic_id=t11.id,
            event_type=EventType.PRACTICE, timestamp=now, created_at=now,
            correctness=False, response_time_ms=9000, hint_used=True,
        )
    )
    db_session.commit()

    tok1 = client.post("/api/v1/auth/login", json={"email": u1.email, "password": "TestPass123!"}).json()["access_token"]
    tok2 = client.post("/api/v1/auth/login", json={"email": u2.email, "password": "TestPass123!"}).json()["access_token"]

    r1 = client.get("/api/v1/students/me/learning-profile", params={"subject_id": phy11.code, "topic_id": t11.id}, headers={"Authorization": f"Bearer {tok1}"})
    r2 = client.get("/api/v1/students/me/learning-profile", params={"subject_id": phy11.code, "topic_id": t11.id}, headers={"Authorization": f"Bearer {tok2}"})
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["student_id"] == s1.id
    assert r1.json()["topics"][0]["observed_behaviour"]["accuracy_percent"] == 100.0
    assert r2.json()["student_id"] == s2.id
    assert r2.json()["topics"][0]["observed_behaviour"]["accuracy_percent"] == 0.0

    # Curriculum authorization: Std 11 student cannot request Std 12 topic -> 403
    r_forbid = client.get("/api/v1/students/me/learning-profile", params={"topic_id": t12.id}, headers={"Authorization": f"Bearer {tok1}"})
    assert r_forbid.status_code == 403

    # Unauthenticated -> 401
    assert client.get("/api/v1/students/me/learning-profile").status_code == 401
