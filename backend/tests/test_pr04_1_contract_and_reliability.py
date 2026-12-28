"""
PR-04.1 — Learning Engine Contract & Reliability Hardening Tests.

Covers:
- Priority A: GET /api/v1/students/{id}/learning-events pagination contract & deterministic tie-breaking
- Priority B: Canonical MCQQuestion -> LearningContent provenance & ON DELETE SET NULL safety
- Priority C: Independent-engine/connection concurrency, distinct writes, retry after rollback, and restart idempotency
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import uuid

import pytest
from sqlalchemy import create_engine, event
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
    User,
)
from backend.app.services.authentication_service import AuthenticationService
from backend.app.services.event_recorder import EventRecorderService


def _auth_headers(db_session, user: User) -> dict[str, str]:
    sess, _, _ = AuthenticationService(db_session).create_session(user.id)
    db_session.commit()
    tok = create_access_token(user.id, session_id=sess.id, token_version=user.token_version)
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture
def pr041_ctx(db_session):
    std11 = Standard(grade_number=11, name="Standard 11")
    db_session.add(std11)
    db_session.flush()
    subj = Subject(standard_id=std11.id, name="Physics", code=f"PHY-{uuid.uuid4().hex[:5]}")
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Units")
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="SI Units")
    db_session.add(top)
    db_session.flush()

    u1 = User(name="PR041 A", email=f"p041a_{uuid.uuid4().hex[:6]}@t.test", hashed_password=get_password_hash("StrongPass123!"), role=UserRole.STUDENT, is_active=True)
    u2 = User(name="PR041 B", email=f"p041b_{uuid.uuid4().hex[:6]}@t.test", hashed_password=get_password_hash("StrongPass123!"), role=UserRole.STUDENT, is_active=True)
    db_session.add_all([u1, u2])
    db_session.flush()
    s1 = StudentProfile(user_id=u1.id, standard_id=std11.id, enrollment_number=f"P041A-{uuid.uuid4().hex[:5]}")
    s2 = StudentProfile(user_id=u2.id, standard_id=std11.id, enrollment_number=f"P041B-{uuid.uuid4().hex[:5]}")
    db_session.add_all([s1, s2])
    db_session.commit()
    return {"std11": std11, "top": top, "u1": u1, "u2": u2, "s1": s1, "s2": s2}


def test_pr041_learning_events_pagination_and_stable_ordering(client, db_session, pr041_ctx):
    h1 = _auth_headers(db_session, pr041_ctx["u1"])
    s1, s2, top = pr041_ctx["s1"], pr041_ctx["s2"], pr041_ctx["top"]

    # Empty history
    r_empty = client.get(f"/api/v1/students/{s1.id}/learning-events", headers=h1)
    assert r_empty.status_code == 200
    assert r_empty.json()["items"] == []
    assert r_empty.json()["metadata"] == {"total_count": 0, "page": 1, "page_size": 50, "total_pages": 0}

    # Invalid pagination parameters -> 422
    assert client.get(f"/api/v1/students/{s1.id}/learning-events?page=0", headers=h1).status_code == 422
    assert client.get(f"/api/v1/students/{s1.id}/learning-events?page_size=0", headers=h1).status_code == 422
    assert client.get(f"/api/v1/students/{s1.id}/learning-events?page_size=201", headers=h1).status_code == 422

    # Auth & IDOR checks
    assert client.get(f"/api/v1/students/{s1.id}/learning-events").status_code == 401
    assert client.get(f"/api/v1/students/{s2.id}/learning-events", headers=h1).status_code == 403

    # Seed 5 events sharing the EXACT SAME timestamp to verify deterministic tie-breaking across pages
    same_ts = datetime(2026, 12, 24, 10, 0, 0, tzinfo=timezone.utc)
    created_ids = set()
    for i in range(5):
        ev = EventRecorderService.record_event(
            db=db_session,
            student_id=s1.id,
            topic_id=top.id,
            event_type=EventType.PRACTICE,
            timestamp=same_ts,
            correctness=(i % 2 == 0),
            idempotency_key=f"pr041-tie-{i}",
            auto_commit=True,
        )
        created_ids.add(ev.id)

    p1 = client.get(f"/api/v1/students/{s1.id}/learning-events?page=1&page_size=2", headers=h1).json()
    p2 = client.get(f"/api/v1/students/{s1.id}/learning-events?page=2&page_size=2", headers=h1).json()
    p3 = client.get(f"/api/v1/students/{s1.id}/learning-events?page=3&page_size=2", headers=h1).json()

    assert p1["metadata"] == {"total_count": 5, "page": 1, "page_size": 2, "total_pages": 3}
    assert len(p1["items"]) == 2 and len(p2["items"]) == 2 and len(p3["items"]) == 1
    paged_ids = [x["id"] for x in p1["items"] + p2["items"] + p3["items"]]
    assert set(paged_ids) == created_ids
    assert paged_ids == sorted(paged_ids, reverse=True)


def test_pr041_mcq_learning_content_provenance_and_on_delete_set_null(db_session, pr041_ctx):
    top = pr041_ctx["top"]
    lc = LearningContent(
        topic_id=top.id,
        content_type=ContentType.TEXT,
        title="SI Base Units",
        content_text="The metre, kilogram, and second are SI base units.",
        source_document="STD-11/Physics_Part1.pdf",
        source_page=18,
    )
    db_session.add(lc)
    db_session.flush()
    mcq = MCQQuestion(
        topic_id=top.id,
        source_content_id=lc.id,
        question_text="Which is an SI base unit?",
        option_a="Metre",
        option_b="Dyne",
        option_c="Erg",
        option_d="Pound",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.PUBLISHED,
    )
    db_session.add(mcq)
    db_session.commit()

    # Provenance resolved through canonical LearningContent relationship
    loaded = db_session.query(MCQQuestion).filter(MCQQuestion.id == mcq.id).first()
    assert loaded is not None and loaded.source_content is not None
    assert loaded.source_content.source_document == "STD-11/Physics_Part1.pdf"
    assert loaded.source_content.source_page == 18

    # Deleting source content sets source_content_id to NULL cleanly (no dangling/misleading provenance)
    db_session.delete(lc)
    db_session.commit()
    db_session.expire_all()
    after = db_session.query(MCQQuestion).filter(MCQQuestion.id == mcq.id).first()
    assert after is not None
    assert after.source_content_id is None
    assert after.source_content is None


def test_pr041_independent_connections_concurrency_retry_and_restart_idempotency(tmp_path):
    db_file = tmp_path / "pr041_stress.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    def _new_session_factory():
        eng = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30.0}, future=True)

        @event.listens_for(eng, "connect")
        def _pragmas(conn, _rec):
            cur = conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=30000")
            cur.close()

        return eng, sessionmaker(bind=eng, future=True)

    eng0, S0 = _new_session_factory()
    Base.metadata.create_all(eng0)
    with S0() as db:
        std = Standard(grade_number=11, name="Standard 11")
        db.add(std)
        db.flush()
        subj = Subject(standard_id=std.id, name="Physics", code="PHY-11-S")
        db.add(subj)
        db.flush()
        ch = Chapter(subject_id=subj.id, chapter_number=1, title="Motion")
        db.add(ch)
        db.flush()
        top = Topic(chapter_id=ch.id, topic_order=1, title="Velocity")
        db.add(top)
        db.flush()
        u = User(name="Stress", email="stress@pr041.test", hashed_password="x", role=UserRole.STUDENT, is_active=True)
        db.add(u)
        db.flush()
        stu = StudentProfile(user_id=u.id, standard_id=std.id, enrollment_number="STRESS-1")
        db.add(stu)
        db.commit()
        stu_id, top_id = stu.id, top.id
    eng0.dispose()

    ts = datetime(2026, 12, 24, 11, 0, 0, tzinfo=timezone.utc)

    # 1. Concurrent IDENTICAL submissions across completely independent Engine+Session connections
    def _worker_same(_i: int) -> str:
        e, S = _new_session_factory()
        try:
            with S() as s:
                return EventRecorderService.record_event(
                    db=s,
                    student_id=stu_id,
                    topic_id=top_id,
                    event_type=EventType.PRACTICE,
                    timestamp=ts,
                    correctness=True,
                    idempotency_key="pr041-shared-key",
                    auto_commit=True,
                ).id
        finally:
            e.dispose()

    with ThreadPoolExecutor(max_workers=4) as pool:
        same_ids = list(pool.map(_worker_same, range(6)))
    assert len(set(same_ids)) == 1
    canonical_id = same_ids[0]

    # 2. Concurrent DISTINCT submissions across independent connections -> all persisted
    def _worker_distinct(i: int) -> str:
        e, S = _new_session_factory()
        try:
            with S() as s:
                return EventRecorderService.record_event(
                    db=s,
                    student_id=stu_id,
                    topic_id=top_id,
                    event_type=EventType.PRACTICE,
                    timestamp=ts,
                    correctness=True,
                    idempotency_key=f"pr041-distinct-{i}",
                    auto_commit=True,
                ).id
        finally:
            e.dispose()

    with ThreadPoolExecutor(max_workers=4) as pool:
        distinct_ids = list(pool.map(_worker_distinct, range(4)))
    assert len(set(distinct_ids)) == 4

    # 3. Interrupted transaction rollback, then retry succeeds cleanly
    e_r, S_r = _new_session_factory()
    try:
        with S_r() as s:
            EventRecorderService.record_event(
                db=s,
                student_id=stu_id,
                topic_id=top_id,
                event_type=EventType.PRACTICE,
                timestamp=ts,
                correctness=False,
                idempotency_key="pr041-retry-key",
                auto_commit=False,
            )
            s.rollback()
        with S_r() as s:
            assert s.query(LearningEvent).filter(LearningEvent.idempotency_key == "pr041-retry-key").count() == 0
            EventRecorderService.record_event(
                db=s,
                student_id=stu_id,
                topic_id=top_id,
                event_type=EventType.PRACTICE,
                timestamp=ts,
                correctness=False,
                idempotency_key="pr041-retry-key",
                auto_commit=True,
            )
            assert s.query(LearningEvent).filter(LearningEvent.idempotency_key == "pr041-retry-key").count() == 1
    finally:
        e_r.dispose()

    # 4. Simulated process restart with fresh engine/session returns identical event ID
    e_restart, S_restart = _new_session_factory()
    try:
        with S_restart() as s:
            replay = EventRecorderService.record_event(
                db=s,
                student_id=stu_id,
                topic_id=top_id,
                event_type=EventType.PRACTICE,
                timestamp=ts,
                correctness=True,
                idempotency_key="pr041-shared-key",
                auto_commit=True,
            )
            assert replay.id == canonical_id
            assert s.query(LearningEvent).filter(LearningEvent.idempotency_key == "pr041-shared-key").count() == 1
            assert s.query(LearningEvent).filter(LearningEvent.student_id == stu_id).count() == 6  # 1 shared + 4 distinct + 1 retried
    finally:
        e_restart.dispose()
