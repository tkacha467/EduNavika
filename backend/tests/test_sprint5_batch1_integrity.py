"""
Focused tests for Sprint 5 Batch 1 — Strict Answering Deadline vs Grace & Mistake Resolution Types.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import pytest

from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.services.chapter_exam_service import ChapterExamService
from backend.tests.test_sprint3_batch1_cbt_reliability import _setup_world


def test_strict_exam_rejects_new_answers_after_expires_at_while_allowing_submit_grace(tmp_path):
    SessionLocal, prof_id, ch_id = _setup_world(tmp_path)
    with SessionLocal() as db:
        svc = ChapterExamService(db)
        s = svc.start_exam(student_id=prof_id, exam_code="JEE_MAIN", chapter_ids=[ch_id], question_count=2, duration_minutes=10)
        sid = s["session_id"]
        q1, q2 = s["questions"][0]["question_id"], s["questions"][1]["question_id"]

        # Save before deadline -> succeeds
        assert svc.save_response(session_id=sid, question_id=q1, selected_options=["A"], status="ANSWERED")["success"]

        # 5s past expires_at (inside 15s transmission grace) -> strict exam rejects NEW answer save
        row = db.query(CompetitiveAssessmentSession).filter(CompetitiveAssessmentSession.id == sid).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()

        with pytest.raises(ValueError, match="STRICT_DEADLINE_EXCEEDED"):
            svc.save_response(session_id=sid, question_id=q2, selected_options=["B"], status="ANSWERED")

        # Transmission submit within 15s grace still succeeds cleanly
        res = svc.submit_exam(sid)
        assert res["status"] == "SUBMITTED"
        assert res["correct_count"] == 1


def test_mistake_resolution_distinguishes_same_item_vs_independent_concept_practice(tmp_path):
    SessionLocal, prof_id, ch_id = _setup_world(tmp_path)
    with SessionLocal() as db:
        svc = ChapterExamService(db)
        # Session 1: miss Q1
        s1 = svc.start_exam(student_id=prof_id, exam_code="NCERT_CHAPTER", chapter_ids=[ch_id], question_count=1, duration_minutes=10)
        q1 = s1["questions"][0]["question_id"]
        svc.save_response(session_id=s1["session_id"], question_id=q1, selected_options=["B"], status="ANSWERED")
        svc.submit_exam(s1["session_id"])

        # Session 2: answer an INDEPENDENT question Q2 in the same topic correctly
        s2 = svc.start_exam(student_id=prof_id, exam_code="NCERT_CHAPTER", chapter_ids=[ch_id], question_count=1, duration_minutes=10)
        q2 = s2["questions"][0]["question_id"]
        assert q2 != q1
        svc.save_response(session_id=s2["session_id"], question_id=q2, selected_options=["A"], status="ANSWERED")
        svc.submit_exam(s2["session_id"])

        nb = svc.get_mistake_notebook(student_id=prof_id)
        assert nb["entries"][0]["resolved"] is True
        assert nb["entries"][0]["resolution_type"] == "RESOLVED_BY_INDEPENDENT_CONCEPT_PRACTICE"
