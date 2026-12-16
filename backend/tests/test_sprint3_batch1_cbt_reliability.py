"""
Focused tests for Sprint 3 Batch 1 — Unattended CBT Finalization, Concurrency & Restart Safety.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.chapter_exam_service import ChapterExamService


def _setup_world(tmp_path):
    db_path = tmp_path / "batch1_reliability.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    SessionLocal = sessionmaker(bind=eng)

    with SessionLocal() as db:
        std = Standard(id="std-11", grade_number=11, name="Standard 11", is_active=True)
        subj = Subject(id="sub-11", standard_id=std.id, name="Physics", code="PHY11", is_active=True)
        ch = Chapter(id="ch-1", subject_id=subj.id, chapter_number=1, title="Kinematics", is_active=True)
        top = Topic(id="top-1", chapter_id=ch.id, topic_order=1, title="Velocity", is_active=True)
        db.add_all([std, subj, ch, top])
        db.flush()

        for i in range(6):
            db.add(
                MCQQuestion(
                    id=f"q-{i}",
                    topic_id=top.id,
                    question_text=f"Reliability Q{i}",
                    option_a="A",
                    option_b="B",
                    option_c="C",
                    option_d="D",
                    correct_option=OptionKey.A,
                    difficulty=QuestionDifficulty.MEDIUM,
                    status=QuestionStatus.APPROVED,
                )
            )
        u = User(
            id="u-1",
            name="Stu 1",
            email="stu1@ex.test",
            hashed_password="hash",
            role=UserRole.STUDENT,
            is_active=True,
        )
        db.add(u)
        db.flush()
        db.add(StudentProfile(id="prof-1", user_id=u.id, standard_id=std.id))
        db.commit()

    return SessionLocal, "prof-1", "ch-1"


def test_unattended_batch_finalization_and_bounded_sweep(tmp_path):
    SessionLocal, prof_id, ch_id = _setup_world(tmp_path)

    with SessionLocal() as db:
        svc = ChapterExamService(db)
        s1 = svc.start_exam(student_id=prof_id, chapter_ids=[ch_id], question_count=2, duration_minutes=10)
        s2 = svc.start_exam(student_id=prof_id, chapter_ids=[ch_id], question_count=2, duration_minutes=10)
        s3 = svc.start_exam(student_id=prof_id, chapter_ids=[ch_id], question_count=2, duration_minutes=10)

        # Save 1 answer in s1, then expire all 3 without any student request
        svc.save_response(
            session_id=s1["session_id"],
            question_id=s1["questions"][0]["question_id"],
            selected_options=["A"],
            status="ANSWERED",
        )
        past = datetime.now(timezone.utc) - timedelta(minutes=5)
        for sid in (s1["session_id"], s2["session_id"], s3["session_id"]):
            row = db.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.id == sid).first()
            row.expires_at = past
        db.commit()

    # Simulated restart / background sweep with bounded batch_size=2
    with SessionLocal() as db:
        sweep1 = ChapterExamService.finalize_expired_sessions_batch(db, batch_size=2)
        assert sweep1["finalized_count"] == 2
        sweep2 = ChapterExamService.finalize_expired_sessions_batch(db, batch_size=2)
        assert sweep2["finalized_count"] == 1
        sweep3 = ChapterExamService.finalize_expired_sessions_batch(db, batch_size=2)
        assert sweep3["finalized_count"] == 0

        # Only 1 LearningEvent created for the 1 answered question in s1 (no duplicates)
        ev_count = db.query(LearningEvent).filter(LearningEvent.session_id == s1["session_id"]).count()
        assert ev_count == 1

        # Late save rejected after unattended finalization
        try:
            ChapterExamService(db).save_response(
                session_id=s1["session_id"],
                question_id=s1["questions"][1]["question_id"],
                selected_options=["B"],
                status="ANSWERED",
            )
            raise AssertionError("Expected ValueError on late save")
        except ValueError:
            pass


def test_concurrent_finalization_prevents_duplicate_events_and_scoring(tmp_path):
    SessionLocal, prof_id, ch_id = _setup_world(tmp_path)

    with SessionLocal() as db:
        svc = ChapterExamService(db)
        s = svc.start_exam(student_id=prof_id, exam_code="JEE_MAIN", chapter_ids=[ch_id], question_count=2, duration_minutes=10)
        sid = s["session_id"]
        svc.save_response(
            session_id=sid,
            question_id=s["questions"][0]["question_id"],
            selected_options=["A"],
            status="ANSWERED",
        )
        svc.save_response(
            session_id=sid,
            question_id=s["questions"][1]["question_id"],
            selected_options=["B"],
            status="ANSWERED",
        )

    def _worker():
        with SessionLocal() as wdb:
            return ChapterExamService(wdb).submit_exam(sid)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: _worker(), range(4)))

    assert all(r["status"] == "SUBMITTED" for r in results)
    assert all(r["total_score"] == 3.0 for r in results)  # +4 - 1 = 3.0

    with SessionLocal() as db:
        ev_count = db.query(LearningEvent).filter(LearningEvent.session_id == sid).count()
        assert ev_count == 2  # Exactly 2 LearningEvents, zero duplicates!


def test_exact_deadline_grace_boundary(tmp_path):
    SessionLocal, prof_id, ch_id = _setup_world(tmp_path)
    with SessionLocal() as db:
        svc = ChapterExamService(db)
        s = svc.start_exam(student_id=prof_id, exam_code="NCERT_CHAPTER", chapter_ids=[ch_id], question_count=1, duration_minutes=5)
        sid = s["session_id"]
        qid = s["questions"][0]["question_id"]

        # Inside grace window (expired 10s ago <= 15s grace) -> save allowed
        row = db.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.id == sid).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()
        res_ok = svc.save_response(session_id=sid, question_id=qid, selected_options=["A"], status="ANSWERED")
        assert res_ok["success"] is True

        # Beyond grace window (expired 20s ago > 15s grace) -> auto-finalized & rejected
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=20)
        db.commit()
        try:
            svc.save_response(session_id=sid, question_id=qid, selected_options=["B"], status="ANSWERED")
            raise AssertionError("Expected ValueError past grace boundary")
        except ValueError:
            pass
        assert db.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.id == sid).first().status == "EXPIRED"
