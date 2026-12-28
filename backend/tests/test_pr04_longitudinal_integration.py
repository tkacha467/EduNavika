"""
PR-04 — Longitudinal Learning Engine: Full Integration Validation.

Covers Phases 1-6 end-to-end against isolated disposable databases:
- Phase 1: Curriculum -> Subject -> Chapter -> Topic -> Assessment -> Questions
- Phase 2: Student learning event persistence, idempotency, rollback safety
- Phase 3: Multi-session (S1 -> S2 -> S3) longitudinal progress continuity & concurrency
- Phase 4: Retrieval & learning context provenance and scope isolation
- Phase 5: Authentication, IDOR, unauthorized authoring, retired Std 10 rejection
- Phase 6: Transaction boundaries & database integrity
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.core.security import create_access_token, get_password_hash
from backend.app.domain.enums import ContentType, EventType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models import (
    Chapter,
    LearningContent,
    LearningEvent,
    MCQQuestion,
    Standard,
    StudentProfile,
    Subject,
    Topic,
    TopicPerformance,
    User,
)
from backend.app.schemas.retrieval import RetrievalSearchRequest
from backend.app.services.authentication_service import AuthenticationService
from backend.app.services.curriculum_retrieval import CurriculumRetrievalService
from backend.app.services.event_recorder import EventRecorderService
from backend.app.services.topic_resolver import resolve_topic


def _make_auth_headers(db_session, user: User) -> dict[str, str]:
    sess, _, _ = AuthenticationService(db_session).create_session(user.id)
    db_session.commit()
    token = create_access_token(user.id, session_id=sess.id, token_version=user.token_version)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def pr04_ctx(db_session):
    """Seed isolated active Standard 11 hierarchy + retired Standard 10 + two students."""
    std10 = Standard(grade_number=10, name="Standard 10", description="Retired Std 10")
    std11 = Standard(grade_number=11, name="Standard 11", description="Active Std 11 Science")
    db_session.add_all([std10, std11])
    db_session.flush()

    subj10 = Subject(standard_id=std10.id, name="Science", code="SCI-10-PR04")
    subj11 = Subject(standard_id=std11.id, name="Physics", code="PHY-11-PR04")
    db_session.add_all([subj10, subj11])
    db_session.flush()

    ch10 = Chapter(subject_id=subj10.id, chapter_number=1, title="Legacy Reactions", source_reference="Std10.pdf")
    ch11 = Chapter(subject_id=subj11.id, chapter_number=6, title="Rotational Motion", source_reference="Std11_Physics.pdf")
    db_session.add_all([ch10, ch11])
    db_session.flush()

    t10 = Topic(chapter_id=ch10.id, topic_order=1, title="Legacy Balancing Equations")
    t11 = Topic(chapter_id=ch11.id, topic_order=1, title="Torque and Angular Momentum")
    t11_empty = Topic(chapter_id=ch11.id, topic_order=2, title="Unpopulated Concept")
    db_session.add_all([t10, t11, t11_empty])
    db_session.flush()

    chunk = LearningContent(
        topic_id=t11.id,
        content_type=ContentType.TEXT,
        title="Moment of Force (Torque)",
        content_text="Torque is the turning effect of force about an axis: tau = r x F.",
        source_document="STD-11/Physics_Part1.pdf",
        source_page=142,
    )
    mcq = MCQQuestion(
        topic_id=t11.id,
        question_text="What is the SI unit of torque?",
        option_a="N m",
        option_b="N/m",
        option_c="J/s",
        option_d="kg m/s",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.PUBLISHED,
        explanation="Torque is force times perpendicular distance (N m).",
    )
    db_session.add_all([chunk, mcq])
    db_session.flush()

    u_a = User(
        name="PR04 Student A",
        email=f"pr04_a_{uuid.uuid4().hex[:6]}@edunavika.test",
        hashed_password=get_password_hash("StrongPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    u_b = User(
        name="PR04 Student B",
        email=f"pr04_b_{uuid.uuid4().hex[:6]}@edunavika.test",
        hashed_password=get_password_hash("StrongPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([u_a, u_b])
    db_session.flush()

    s_a = StudentProfile(user_id=u_a.id, standard_id=std11.id, enrollment_number=f"PR04-A-{uuid.uuid4().hex[:6]}")
    s_b = StudentProfile(user_id=u_b.id, standard_id=std11.id, enrollment_number=f"PR04-B-{uuid.uuid4().hex[:6]}")
    db_session.add_all([s_a, s_b])
    db_session.commit()

    return {
        "std10": std10,
        "std11": std11,
        "subj11": subj11,
        "ch11": ch11,
        "t10": t10,
        "t11": t11,
        "t11_empty": t11_empty,
        "chunk": chunk,
        "mcq": mcq,
        "u_a": u_a,
        "u_b": u_b,
        "s_a": s_a,
        "s_b": s_b,
    }


def test_pr04_phase1_curriculum_to_assessment_and_provenance(client, db_session, pr04_ctx):
    # Active Std 11 hierarchy traverses cleanly
    stds = client.get("/api/v1/standards").json()
    assert [s["grade_number"] for s in stds] == [11]
    assert client.get(f"/api/v1/standards/{pr04_ctx['std11'].id}/subjects").status_code == 200
    assert client.get(f"/api/v1/subjects/{pr04_ctx['subj11'].id}/chapters").status_code == 200
    assert client.get(f"/api/v1/chapters/{pr04_ctx['ch11'].id}/topics").status_code == 200
    assert client.get(f"/api/v1/topics/{pr04_ctx['t11'].id}").status_code == 200

    # Retired Std 10 fails safely and never leaks into active resolution
    assert client.get(f"/api/v1/standards/{pr04_ctx['std10'].id}/subjects").status_code == 404
    assert client.get(f"/api/v1/topics/{pr04_ctx['t10'].id}").status_code == 404
    assert resolve_topic(db_session, pr04_ctx["t10"].id) is None
    assert resolve_topic(db_session, "nonexistent-topic-id") is None

    # Question & linked LearningContent retain curriculum mapping and source provenance
    mcq = db_session.query(MCQQuestion).filter(MCQQuestion.id == pr04_ctx["mcq"].id).first()
    chunk = db_session.query(LearningContent).filter(LearningContent.id == pr04_ctx["chunk"].id).first()
    assert mcq is not None and mcq.topic_id == pr04_ctx["t11"].id
    assert chunk is not None and chunk.topic_id == pr04_ctx["t11"].id
    assert chunk.source_document == "STD-11/Physics_Part1.pdf"
    assert chunk.source_page == 142

    # Empty topic stays cleanly unassessed with no orphan performance/event rows
    assert db_session.query(TopicPerformance).filter(TopicPerformance.topic_id == pr04_ctx["t11_empty"].id).count() == 0
    assert db_session.query(LearningEvent).filter(LearningEvent.topic_id == pr04_ctx["t11_empty"].id).count() == 0


def test_pr04_phase2_and_phase3_multisession_persistence_idempotency_rollback(client, db_session, pr04_ctx):
    h_a = _make_auth_headers(db_session, pr04_ctx["u_a"])
    s_a = pr04_ctx["s_a"]
    t11 = pr04_ctx["t11"]
    t0 = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)

    # Session 1: study event + 1 incorrect practice attempt
    r_study = client.post(
        f"/api/v1/topics/{t11.id}/study",
        json={"student_id": s_a.id, "dwell_time_seconds": 120},
        headers=h_a,
    )
    assert r_study.status_code == 201
    ev1 = EventRecorderService.record_event(
        db=db_session,
        student_id=s_a.id,
        topic_id=t11.id,
        event_type=EventType.PRACTICE,
        timestamp=t0,
        correctness=False,
        response_time_ms=4200,
        hint_used=False,
        idempotency_key="pr04-s1-p1",
        auto_commit=True,
    )
    # Duplicate submission with identical idempotency key must NOT duplicate or inflate progress
    ev1_dup = EventRecorderService.record_event(
        db=db_session,
        student_id=s_a.id,
        topic_id=t11.id,
        event_type=EventType.PRACTICE,
        timestamp=t0 + timedelta(seconds=5),
        correctness=False,
        response_time_ms=4200,
        hint_used=False,
        idempotency_key="pr04-s1-p1",
        auto_commit=True,
    )
    assert ev1_dup.id == ev1.id

    # Rollback safety check with auto_commit=False
    pre_count = db_session.query(LearningEvent).filter(LearningEvent.student_id == s_a.id).count()
    EventRecorderService.record_event(
        db=db_session,
        student_id=s_a.id,
        topic_id=t11.id,
        event_type=EventType.PRACTICE,
        timestamp=t0 + timedelta(minutes=10),
        correctness=True,
        idempotency_key="pr04-rollback-check",
        auto_commit=False,
    )
    db_session.rollback()
    assert db_session.query(LearningEvent).filter(LearningEvent.student_id == s_a.id).count() == pre_count

    # Session 2: student returns, records 2 correct practice attempts
    EventRecorderService.record_event(
        db=db_session,
        student_id=s_a.id,
        topic_id=t11.id,
        event_type=EventType.PRACTICE,
        timestamp=t0 + timedelta(days=1),
        correctness=True,
        response_time_ms=2800,
        hint_used=False,
        idempotency_key="pr04-s2-p1",
        auto_commit=True,
    )
    EventRecorderService.record_event(
        db=db_session,
        student_id=s_a.id,
        topic_id=t11.id,
        event_type=EventType.PRACTICE,
        timestamp=t0 + timedelta(days=1, minutes=5),
        correctness=True,
        response_time_ms=2500,
        hint_used=False,
        idempotency_key="pr04-s2-p2",
        auto_commit=True,
    )

    # Session 3: query full history and verify deterministic aggregation
    hist = client.get(f"/api/v1/students/{s_a.id}/learning-events", headers=h_a)
    assert hist.status_code == 200
    body = hist.json()
    items = body.get("items") if isinstance(body, dict) and "items" in body else body.get("data", [])
    assert len(items) == 4  # 1 study + 3 unique practice events (duplicate & rollback excluded)

    perf = (
        db_session.query(TopicPerformance)
        .filter(TopicPerformance.student_id == s_a.id, TopicPerformance.topic_id == t11.id)
        .first()
    )
    assert perf is not None
    assert perf.total_attempts == 3
    assert perf.correct_attempts == 2
    assert perf.accuracy == round((2 / 3) * 100.0, 2)
    assert perf.mastery_state == "PRACTICING"


def test_pr04_phase4_and_phase5_retrieval_security_and_isolation(client, db_session, pr04_ctx):
    h_a = _make_auth_headers(db_session, pr04_ctx["u_a"])
    s_a = pr04_ctx["s_a"]
    s_b = pr04_ctx["s_b"]
    t10 = pr04_ctx["t10"]
    t11 = pr04_ctx["t11"]
    t11_empty = pr04_ctx["t11_empty"]

    # Retrieval: valid Std 11 query returns grounded chunk with provenance
    res = CurriculumRetrievalService.search(
        db_session,
        RetrievalSearchRequest(topic_id=t11.id, query="torque moment of force", top_k=3),
    )
    assert res.total_results >= 1
    assert res.results[0].source_document == "STD-11/Physics_Part1.pdf"
    assert res.results[0].source_page == 142

    # Empty query rejected cleanly by schema validation; empty topic & retired Std 10 return 0 results
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        RetrievalSearchRequest(topic_id=t11.id, query="", top_k=3)
    res_missing = CurriculumRetrievalService.search(
        db_session,
        RetrievalSearchRequest(topic_id=t11_empty.id, query="torque", top_k=3),
    )
    assert res_missing.total_results == 0
    res_std10 = CurriculumRetrievalService.search(
        db_session,
        RetrievalSearchRequest(topic_id=t10.id, query="balancing equations", top_k=3),
    )
    assert res_std10.total_results == 0

    # Security & Isolation checks
    assert client.get(f"/api/v1/students/{s_a.id}/learning-events").status_code == 401
    assert client.get(f"/api/v1/students/{s_b.id}/learning-events", headers=h_a).status_code == 403
    assert client.get("/api/v1/students/forged-student-id/learning-events", headers=h_a).status_code == 403
    assert client.post(
        "/api/v1/content",
        json={"topic_id": t11.id, "title": "Unauthorized", "content_type": "TEXT", "content_text": "Nope"},
        headers=h_a,
    ).status_code == 403
    assert client.post(
        f"/api/v1/topics/{t10.id}/study",
        json={"student_id": s_a.id, "dwell_time_seconds": 30},
        headers=h_a,
    ).status_code == 404


def test_pr04_phase6_concurrent_sqlite_idempotent_event_writes(tmp_path):
    db_file = tmp_path / "pr04_concurrent.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False, "timeout": 30.0})
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng, future=True)

    with Session() as db:
        std = Standard(grade_number=11, name="Standard 11")
        db.add(std)
        db.flush()
        subj = Subject(standard_id=std.id, name="Physics", code="PHY-11-C")
        db.add(subj)
        db.flush()
        ch = Chapter(subject_id=subj.id, chapter_number=1, title="Kinematics")
        db.add(ch)
        db.flush()
        top = Topic(chapter_id=ch.id, topic_order=1, title="Motion")
        db.add(top)
        db.flush()
        u = User(name="Conc", email="conc@pr04.test", hashed_password="x", role=UserRole.STUDENT, is_active=True)
        db.add(u)
        db.flush()
        stu = StudentProfile(user_id=u.id, standard_id=std.id, enrollment_number="CONC-1")
        db.add(stu)
        db.commit()
        stu_id, top_id = stu.id, top.id

    ts = datetime(2026, 12, 24, 9, 0, 0, tzinfo=timezone.utc)

    def _worker(_i: int) -> str:
        with Session() as s:
            ev = EventRecorderService.record_event(
                db=s,
                student_id=stu_id,
                topic_id=top_id,
                event_type=EventType.PRACTICE,
                timestamp=ts,
                correctness=True,
                idempotency_key="pr04-concurrent-dup-key",
                auto_commit=True,
            )
            return ev.id

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(_worker, range(6)))

    assert len(set(ids)) == 1
    with Session() as db:
        assert db.query(LearningEvent).filter(LearningEvent.idempotency_key == "pr04-concurrent-dup-key").count() == 1
    eng.dispose()
