"""
EI-4R Targeted Safety Verification Tests:
1. Lease renewal & ownership fencing (expired worker cannot persist or overwrite progress)
2. Database-level slot uniqueness (uq_mcq_draft_batch_slot)
3. Execution authorization, cancellation during inference, and idempotency-key payload conflicts (409)
4. Disposable clone migration verification of data/edunavika_runtime.db
   (upgrade -> downgrade -> re-upgrade -> PRAGMA integrity_check -> existing record preservation)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import ContentType, UserRole
from backend.app.models.assessment_models import MCQDraftBatch, MCQDraftBatchSlot, MCQQuestion
from backend.app.models.core_models import User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.batch_drafting_service import (
    BatchDraftRequest,
    BatchDraftStatus,
    BatchDraftingService,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_ei4r(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI4R {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(phy)
    db_session.flush()
    ch = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
    db_session.add(ch)
    db_session.flush()
    topic = Topic(chapter_id=ch.id, topic_order=1, title="Kinematic Equations", is_active=True)
    db_session.add(topic)
    db_session.flush()
    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=ContentType.TEXT,
        title="Uniform Acceleration",
        content_text="For uniform acceleration a, final velocity v = u + a*t connects initial velocity u and time t.",
        content_metadata={
            "verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED",
            "textbook_title": "Std 11 Physics (Part 1)",
            "edition": "GSEB/NCERT (2025)",
            "pdf_page_number": 42,
            "language": "en",
        },
    )
    pw_hash = get_password_hash("TestPass123!")
    reviewer = User(
        id=str(uuid.uuid4()),
        email=f"rev_ei4r_{uuid.uuid4().hex[:5]}@test.edu",
        name="Reviewer EI4R",
        hashed_password=pw_hash,
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add_all([lc, reviewer])
    db_session.commit()
    return phy, ch, topic, reviewer


def test_ei4r_ownership_fencing_blocks_expired_worker(tmp_path, monkeypatch):
    db_path = tmp_path / "ei4r_fence.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")

    eng = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30})
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with Sess() as db:
        phy, ch, topic, reviewer = _seed_ei4r(db)
        handle, _ = BatchDraftingService(db).create_batch(
            BatchDraftRequest(
                standard_grade=11,
                subject_code=phy.code,
                chapter_id=ch.id,
                topic_id=topic.id,
                intended_difficulty="PROFICIENT",
                question_count=1,
                max_retries=1,
                idempotency_key="ei4r-fence-001",
            ),
            created_by=reviewer.id,
        )
        bid = handle.batch_id

    stale_payload = json.dumps(
        {
            "question_text": "Stale worker question: what is acceleration from 0 to 10 m/s in 2 s?",
            "option_a": "5 m/s²",
            "option_b": "10 m/s²",
            "option_c": "2 m/s²",
            "option_d": "20 m/s²",
            "correct_option": "A",
            "explanation": "From stale worker v = u + at = 5 m/s².",
            "math_check_expression": "0 + 5*2 == 10",
        }
    )
    winner_payload = json.dumps(
        {
            "question_text": "Winner worker question: what is acceleration from 0 to 18 m/s in 2 s?",
            "option_a": "9 m/s²",
            "option_b": "6 m/s²",
            "option_c": "3 m/s²",
            "option_d": "12 m/s²",
            "correct_option": "A",
            "explanation": "Using v = u + at gives acceleration 9 m/s².",
            "math_check_expression": "0 + 9*2 == 18",
        }
    )

    def _stale_llm(_s, _u, _m, _e):
        # While Worker A is inside inference, its lease expires, recovery re-queues, and Worker B wins!
        with Sess() as s_other:
            row = s_other.query(MCQDraftBatch).filter(MCQDraftBatch.id == bid).first()
            row.lease_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            s_other.commit()
            rec = BatchDraftingService(s_other).recover_interrupted_batches()
            assert bid in rec["requeued"]
            win_res = BatchDraftingService(s_other).execute_batch(
                bid, worker_id="worker-b", llm_runner=lambda *_: winner_payload
            )
            assert win_res["status"] == BatchDraftStatus.COMPLETED.value
        return stale_payload

    with Sess() as s_stale:
        res_a = BatchDraftingService(s_stale).execute_batch(
            bid, worker_id="worker-a", llm_runner=_stale_llm
        )
        assert res_a.get("fenced_out") is True
        assert res_a["status"] == BatchDraftStatus.COMPLETED.value

    with Sess() as s_check:
        qs = s_check.query(MCQQuestion).all()
        assert len(qs) == 1
        assert "Winner worker" in qs[0].question_text
        slots = s_check.query(MCQDraftBatchSlot).filter(MCQDraftBatchSlot.batch_id == bid).all()
        assert len(slots) == 1
        assert slots[0].worker_id == "worker-b"
    eng.dispose()


def test_ei4r_db_slot_uniqueness_constraint(db_session):
    phy, ch, topic, reviewer = _seed_ei4r(db_session)
    svc = BatchDraftingService(db_session)
    res = svc.run_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            intended_difficulty="PROFICIENT",
            question_count=1,
            idempotency_key="ei4r-slot-uniq-1",
        ),
        created_by=reviewer.id,
        llm_runner=lambda *_: json.dumps(
            {
                "question_text": "What is acceleration from rest to 18 m/s in 2 s?",
                "option_a": "9 m/s²",
                "option_b": "6 m/s²",
                "option_c": "3 m/s²",
                "option_d": "12 m/s²",
                "correct_option": "A",
                "explanation": "Using v = u + at gives acceleration 9 m/s².",
                "math_check_expression": "0 + 9*2 == 18",
            }
        ),
    )
    bid = res["batch_id"]
    qid = res["created_question_ids"][0]

    db_session.add(
        MCQDraftBatchSlot(
            id=str(uuid.uuid4()),
            batch_id=bid,
            slot_index=1,
            question_id=qid,
            worker_id="duplicate-worker",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_ei4r_auth_gate_cancel_during_inference_and_idempotency_conflict(client, db_session):
    phy, ch, topic, reviewer = _seed_ei4r(db_session)
    svc = BatchDraftingService(db_session)

    # 1. Execution authorization gate
    h_auth, _ = svc.create_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            question_count=1,
            idempotency_key="ei4r-auth-001",
        ),
        created_by=reviewer.id,
    )
    with pytest.raises(PermissionError, match="BATCH_EXECUTION_NOT_AUTHORIZED"):
        svc.execute_batch(
            h_auth.batch_id,
            worker_id="w1",
            require_authorization=True,
            llm_runner=lambda *_: "{}",
        )
    svc.authorize_batch_execution(h_auth.batch_id, authorized_by=reviewer.id)
    assert svc.get_batch(h_auth.batch_id)["execution_authorized"] is True

    # 2. Cancellation during inference prevents persistence
    h_cancel, _ = svc.create_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            question_count=1,
            idempotency_key="ei4r-cancel-inflight-001",
        ),
        created_by=reviewer.id,
    )

    def _cancel_mid_llm(*_):
        svc.cancel_batch(h_cancel.batch_id)
        return json.dumps(
            {
                "question_text": "Cancelled in-flight question: acceleration from 0 to 12 m/s in 3 s?",
                "option_a": "4 m/s²",
                "option_b": "3 m/s²",
                "option_c": "6 m/s²",
                "option_d": "2 m/s²",
                "correct_option": "A",
                "explanation": "Acceleration is 4 m/s².",
                "math_check_expression": "0 + 4*3 == 12",
            }
        )

    c_res = svc.execute_batch(h_cancel.batch_id, worker_id="w-cancel", llm_runner=_cancel_mid_llm)
    assert c_res["status"] == BatchDraftStatus.CANCELLED.value
    assert c_res["progress"]["persisted_count"] == 0
    assert c_res.get("fenced_out") is True

    # 3. Idempotency-key payload conflict returns 409 Conflict
    rev_tok = client.post("/api/v1/auth/login", json={"email": reviewer.email, "password": "TestPass123!"}).json()["access_token"]
    rev_hdr = {"Authorization": f"Bearer {rev_tok}"}
    base_payload = {
        "standard_grade": 11,
        "subject_code": phy.code,
        "chapter_id": ch.id,
        "topic_id": topic.id,
        "intended_difficulty": "DEVELOPING",
        "question_count": 2,
        "idempotency_key": "ei4r-idem-conflict-key",
    }
    assert client.post("/api/v1/academic-review/mcq/batches", json=base_payload, headers=rev_hdr).status_code == 200
    conflicting = dict(base_payload, question_count=5)
    assert client.post("/api/v1/academic-review/mcq/batches", json=conflicting, headers=rev_hdr).status_code == 409


def test_ei4r_disposable_runtime_clone_migration_roundtrip(tmp_path, monkeypatch):
    src = REPO_ROOT / "data" / "edunavika_runtime.db"
    if not src.exists():
        pytest.skip("data/edunavika_runtime.db not present")

    clone = tmp_path / "runtime_clone.db"
    shutil.copy2(src, clone)
    db_url = f"sqlite:///{clone.as_posix()}"

    conn = sqlite3.connect(clone)
    before_mcq = conn.execute("SELECT COUNT(*) FROM mcq_questions").fetchone()[0]
    before_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    before_rev = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    conn.close()
    assert before_rev in {"l8a9b0c1d2e3", "m9b0c1d2e3f4", "n0c1d2e3f4a5"}

    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))

    if before_rev != "l8a9b0c1d2e3":
        command.downgrade(cfg, "l8a9b0c1d2e3")

    command.upgrade(cfg, "m9b0c1d2e3f4")
    eng = create_engine(db_url)
    tables = set(inspect(eng).get_table_names())
    assert "mcq_draft_batches" in tables
    assert "mcq_draft_batch_slots" in tables
    eng.dispose()

    conn = sqlite3.connect(clone)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("SELECT COUNT(*) FROM mcq_questions").fetchone()[0] == before_mcq
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == before_users
    conn.close()

    command.downgrade(cfg, "l8a9b0c1d2e3")
    eng = create_engine(db_url)
    tables_down = set(inspect(eng).get_table_names())
    assert "mcq_draft_batches" not in tables_down
    assert "mcq_draft_batch_slots" not in tables_down
    eng.dispose()

    command.upgrade(cfg, "m9b0c1d2e3f4")
    conn = sqlite3.connect(clone)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "m9b0c1d2e3f4"
    assert conn.execute("SELECT COUNT(*) FROM mcq_questions").fetchone()[0] == before_mcq
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == before_users
    conn.close()
