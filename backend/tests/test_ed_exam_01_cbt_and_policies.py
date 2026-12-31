"""Comprehensive tests for ED-EXAM-01 versioned policies, CBT lifecycle, scoring & fixture security."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.app.core.config import Settings
from backend.app.domain.curriculum.curriculum_migration import create_disposable_copy
from backend.app.domain.marking_policies import (
    MARKING_POLICY_REGISTRY,
    UnresolvedMarkingPolicyError,
    resolve_marking_policy,
)
from backend.app.services.chapter_exam_service import ChapterExamService

REPO_ROOT = Path(__file__).resolve().parents[2]
RC_DB = REPO_ROOT / "data" / "demo" / "edunavika_release_candidate.db"


def test_official_verified_marking_policies_and_fail_closed_pending() -> None:
    for pid in (
        "JEE_MAIN_2025_V1",
        "JEE_ADV_SCQ_PLUS3_MINUS1_V1",
        "JEE_ADV_MCQ_MULTI_PARTIAL_V1",
        "JEE_ADV_NUMERICAL_PLUS3_ZERO_V1",
        "NEET_UG_2025_V1",
    ):
        pol = MARKING_POLICY_REGISTRY[pid]
        assert pol.verified is True
        assert pol.official_source_reference
        snap = pol.to_snapshot()
        assert snap["policy_id"] == pid

    with pytest.raises(UnresolvedMarkingPolicyError):
        resolve_marking_policy("NEET_UG_2025_2026_PENDING", require_verified=True)
    with pytest.raises(UnresolvedMarkingPolicyError):
        resolve_marking_policy("UNKNOWN_POLICY_XYZ", require_verified=True)


def test_allow_dev_demo_fixtures_security_guards() -> None:
    secret = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    # Production must reject ALLOW_DEV_DEMO_FIXTURES
    with pytest.raises(ValueError):
        Settings(
            ENV="production",
            DATABASE_URL="postgresql://user:pass@localhost:5432/edunavika",
            SECRET_KEY=secret,
            ALLOW_DEV_DEMO_FIXTURES=True,
        )
    # Unknown environment must reject ALLOW_DEV_DEMO_FIXTURES
    with pytest.raises(ValueError):
        Settings(
            ENV="staging",
            DATABASE_URL="sqlite:///./data/demo/edunavika_release_candidate.db",
            SECRET_KEY=secret,
            ALLOW_DEV_DEMO_FIXTURES=True,
        )
    # Protected runtime DB (relative alias) must be rejected
    with pytest.raises(ValueError):
        Settings(
            ENV="demo",
            DATABASE_URL="sqlite:///./data/edunavika_runtime.db",
            SECRET_KEY=secret,
            ALLOW_DEV_DEMO_FIXTURES=True,
        )
    # Protected historical DB must be rejected
    with pytest.raises(ValueError):
        Settings(
            ENV="demo",
            DATABASE_URL="sqlite:///./edunavika.db",
            SECRET_KEY=secret,
            ALLOW_DEV_DEMO_FIXTURES=True,
        )
    # Valid isolated demo DB succeeds
    ok = Settings(
        ENV="demo",
        DATABASE_URL="sqlite:///./data/demo/edunavika_release_candidate.db",
        SECRET_KEY=secret,
        ALLOW_DEV_DEMO_FIXTURES=True,
    )
    assert ok.ALLOW_DEV_DEMO_FIXTURES is True


@pytest.mark.local_database
def test_chapter_exam_cbt_lifecycle_scoring_and_idempotency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if not RC_DB.exists():
        pytest.skip(f"Local release-candidate DB absent in this workspace: {RC_DB}")
    exam_db = create_disposable_copy(RC_DB, tmp_path / "exam_cbt_test.db")

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.core import config as cfg

    monkeypatch.setattr(cfg.settings, "ALLOW_DEV_DEMO_FIXTURES", True)

    engine = create_engine(f"sqlite:///{exam_db.as_posix()}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    try:
        conn = sqlite3.connect(f"file:{exam_db.as_posix()}?mode=ro", uri=True)
        student_id = conn.execute("SELECT id FROM users WHERE email = ?", ("student_demo@edunavika.local",)).fetchone()[0]
        chapter_id = conn.execute(
            """
            SELECT t.chapter_id
            FROM mcq_questions m
            JOIN topics t ON m.topic_id = t.id
            WHERE m.generation_version = 'dev-demo-fixture-v1'
            LIMIT 1
            """
        ).fetchone()[0]
        conn.close()

        svc = ChapterExamService(db)
        avail = svc.check_availability(chapter_ids=[chapter_id], student_id=student_id)
        assert avail["eligible_total"] >= 1

        started = svc.start_exam(
            student_id=student_id,
            exam_code="JEE_MAIN",
            mode="SINGLE_CHAPTER",
            chapter_ids=[chapter_id],
            question_count=min(3, avail["eligible_total"]),
            duration_minutes=15,
        )
        sid = started["session_id"]
        questions = started["questions"]
        assert len(questions) >= 1

        # Save answer for Q1 (marked for review)
        q1 = questions[0]
        saved = svc.save_response(
            session_id=sid,
            question_id=q1["question_id"],
            selected_options=["A"],
            status="MARKED_FOR_REVIEW",
            time_spent_seconds=12,
        )
        assert saved["status"] == "MARKED_FOR_REVIEW"

        # Submit exam & verify idempotent second submit
        res1 = svc.submit_exam(sid)
        res2 = svc.submit_exam(sid)
        assert res1["status"] == "SUBMITTED"
        assert res2["status"] == "SUBMITTED"
        assert res1["total_score"] == res2["total_score"]

        # Late modification after submission must fail
        with pytest.raises(ValueError, match="Cannot modify response"):
            svc.save_response(
                session_id=sid,
                question_id=q1["question_id"],
                selected_options=["B"],
                status="ANSWERED",
                time_spent_seconds=5,
            )

        analytics = svc.get_exam_results(sid)
        assert analytics["session_id"] == sid
        assert "total_score" in analytics
        assert analytics["status"] == "SUBMITTED"
        assert analytics["exam_code"] == "JEE_MAIN"
    finally:
        db.close()
        engine.dispose()
