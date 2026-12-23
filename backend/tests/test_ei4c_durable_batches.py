"""
EI-4C Focused Verification Tests: Durable Batch Processing & Academic Reviewer Workflow.

Covers:
- Reversible Alembic migration (l8a9b0c1d2e3 -> m9b0c1d2e3f4 -> l8a9b0c1d2e3 -> m9b0c1d2e3f4)
- Durable SQLAlchemy persistence of status, progress, idempotency_key, retry_count,
  cancel_requested, timestamps, and failure_reason
- Atomic concurrent job claiming (exactly one winner)
- Interrupted-job lease recovery and restart-safe slot deduplication (no duplicate MCQs)
- Max-retry exhaustion marking FAILED
- Explicit execution authorization with live LLM disabled by default
- Reviewer API batch list/create/authorize/cancel + RBAC (STUDENT -> 403)
- Reviewer inline correction -> revalidate -> stale FP 409 -> explicit approve + audit history
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import threading
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import ContentType, QuestionStatus, UserRole
from backend.app.models.assessment_models import MCQDraftBatch, MCQQuestion
from backend.app.models.core_models import User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.batch_drafting_service import (
    BatchDraftRequest,
    BatchDraftStatus,
    BatchDraftingService,
    is_live_batch_llm_enabled,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_ei4c(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI4C {uuid.uuid4().hex[:4]}", is_active=True)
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
        title="Uniform Acceleration Kinematics",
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
        email=f"rev_ei4c_{uuid.uuid4().hex[:5]}@test.edu",
        name="Reviewer EI4C",
        hashed_password=pw_hash,
        role=UserRole.REVIEWER,
        is_active=True,
    )
    student = User(
        id=str(uuid.uuid4()),
        email=f"stu_ei4c_{uuid.uuid4().hex[:5]}@test.edu",
        name="Student EI4C",
        hashed_password=pw_hash,
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([lc, reviewer, student])
    db_session.commit()
    return phy, ch, topic, reviewer, student


def test_ei4c_reversible_alembic_migration(tmp_path, monkeypatch):
    db_path = tmp_path / "ei4c_mig.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))

    command.upgrade(cfg, "l8a9b0c1d2e3")
    eng = create_engine(db_url)
    assert "mcq_draft_batches" not in inspect(eng).get_table_names()

    command.upgrade(cfg, "m9b0c1d2e3f4")
    assert "mcq_draft_batches" in inspect(eng).get_table_names()

    command.downgrade(cfg, "l8a9b0c1d2e3")
    assert "mcq_draft_batches" not in inspect(eng).get_table_names()

    command.upgrade(cfg, "m9b0c1d2e3f4")
    assert "mcq_draft_batches" in inspect(eng).get_table_names()
    eng.dispose()


def test_ei4c_restart_recovery_slot_dedup_and_retry_exhaustion(db_session):
    phy, ch, topic, reviewer, _ = _seed_ei4c(db_session)
    svc = BatchDraftingService(db_session)

    # Create a 2-slot batch; live LLM is disabled by default
    assert is_live_batch_llm_enabled() is False
    handle, replayed = svc.create_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            intended_difficulty="PROFICIENT",
            question_count=2,
            max_retries=1,
            idempotency_key="ei4c-recover-001",
        ),
        created_by=reviewer.id,
    )
    assert replayed is False

    # Simulate partial run that persists slot 1 then crashes with an expired lease
    slot1 = json.dumps(
        {
            "question_text": "An object accelerates uniformly from rest to 18 m/s in 2 s. What is the acceleration?",
            "option_a": "3.6 m/s²",
            "option_b": "6 m/s²",
            "option_c": "9 m/s²",
            "option_d": "18 m/s²",
            "correct_option": "C",
            "explanation": "Using v = u + at gives acceleration 9 m/s².",
            "math_check_expression": "0 + 9*2 == 18",
        }
    )
    slot2 = json.dumps(
        {
            "question_text": "A bus starts from rest with uniform acceleration 4 m/s² for 5 s. Find its final velocity.",
            "option_a": "20 m/s",
            "option_b": "10 m/s",
            "option_c": "15 m/s",
            "option_d": "25 m/s",
            "correct_option": "A",
            "explanation": "Using v = u + at gives velocity 20 m/s.",
            "math_check_expression": "0 + 4*5 == 20",
        }
    )

    interrupted = svc.execute_batch(
        handle.batch_id,
        worker_id="worker-crash",
        llm_runner=lambda _s, _u, _m, _e: slot1,
        cancel_check=lambda s: s >= 2,
    )
    assert interrupted["progress"]["persisted_count"] == 1

    # Force batch into expired RUNNING state as if worker-crash died before finishing slot 2
    row = db_session.query(MCQDraftBatch).filter(MCQDraftBatch.id == handle.batch_id).first()
    row.status = BatchDraftStatus.RUNNING.value
    row.cancel_requested = False
    row.claimed_by = "worker-crash"
    row.lease_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    rec_res = svc.recover_interrupted_batches()
    assert handle.batch_id in rec_res["requeued"]

    refreshed = svc.get_batch(handle.batch_id)
    assert refreshed["status"] == BatchDraftStatus.QUEUED.value
    assert refreshed["retry_count"] == 1
    assert refreshed["failure_reason"] == "LEASE_EXPIRED_REQUEUED_FOR_RECOVERY"

    # Resume on worker-2: slot 1 must be skipped (not duplicated!), slot 2 persisted
    resumed = svc.execute_batch(
        handle.batch_id,
        worker_id="worker-2",
        llm_runner=lambda _s, _u, _m, _e: slot2,
    )
    assert resumed["status"] == BatchDraftStatus.COMPLETED.value
    assert resumed["progress"]["persisted_count"] == 2
    assert db_session.query(MCQQuestion).count() == 2

    # Verify max_retries exhaustion marks FAILED
    h2, _ = svc.create_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            question_count=1,
            max_retries=0,
            idempotency_key="ei4c-exhaust-001",
        ),
        created_by=reviewer.id,
    )
    r2 = db_session.query(MCQDraftBatch).filter(MCQDraftBatch.id == h2.batch_id).first()
    r2.status = BatchDraftStatus.RUNNING.value
    r2.claimed_by = "worker-dead"
    r2.lease_expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
    db_session.commit()

    rec2 = svc.recover_interrupted_batches()
    assert h2.batch_id in rec2["failed"]
    assert svc.get_batch(h2.batch_id)["status"] == BatchDraftStatus.FAILED.value
    assert svc.get_batch(h2.batch_id)["failure_reason"] == "LEASE_EXPIRED_MAX_RETRIES_EXCEEDED"


def test_ei4c_concurrent_atomic_claiming(tmp_path, monkeypatch):
    db_path = tmp_path / "ei4c_conc.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    command.upgrade(cfg, "head")

    eng = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30})
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with Sess() as db:
        phy, ch, topic, reviewer, _ = _seed_ei4c(db)
        handle, _ = BatchDraftingService(db).create_batch(
            BatchDraftRequest(
                standard_grade=11,
                subject_code=phy.code,
                chapter_id=ch.id,
                topic_id=topic.id,
                question_count=1,
                idempotency_key="ei4c-race-001",
            ),
            created_by=reviewer.id,
        )
        bid = handle.batch_id

    barrier = threading.Barrier(2)
    results: list[bool] = []
    lock = threading.Lock()

    def _claim(worker_name: str):
        with Sess() as s:
            barrier.wait(timeout=5)
            won = BatchDraftingService(s).claim_batch(bid, worker_id=worker_name)
            with lock:
                results.append(won)

    t1 = threading.Thread(target=_claim, args=("worker-a",))
    t2 = threading.Thread(target=_claim, args=("worker-b",))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)
    eng.dispose()

    assert len(results) == 2
    assert results.count(True) == 1
    assert results.count(False) == 1


def test_ei4c_api_batch_authorize_list_cancel_and_correction_workflow(client, db_session):
    phy, ch, topic, reviewer, student = _seed_ei4c(db_session)

    stu_tok = client.post("/api/v1/auth/login", json={"email": student.email, "password": "TestPass123!"}).json()["access_token"]
    rev_tok = client.post("/api/v1/auth/login", json={"email": reviewer.email, "password": "TestPass123!"}).json()["access_token"]
    stu_hdr = {"Authorization": f"Bearer {stu_tok}"}
    rev_hdr = {"Authorization": f"Bearer {rev_tok}"}

    # 1. Create batch (STUDENT rejected 403, REVIEWER succeeds)
    payload = {
        "standard_grade": 11,
        "subject_code": phy.code,
        "chapter_id": ch.id,
        "topic_id": topic.id,
        "intended_difficulty": "PROFICIENT",
        "question_count": 2,
        "idempotency_key": "ei4c-api-idem-1",
    }
    assert client.post("/api/v1/academic-review/mcq/batches", json=payload, headers=stu_hdr).status_code == 403
    r_create = client.post("/api/v1/academic-review/mcq/batches", json=payload, headers=rev_hdr)
    assert r_create.status_code == 200
    bid = r_create.json()["batch_id"]
    assert r_create.json()["execution_authorized"] is False
    assert r_create.json()["live_llm_enabled"] is False

    # Idempotent replay
    r_replay = client.post("/api/v1/academic-review/mcq/batches", json=payload, headers=rev_hdr)
    assert r_replay.status_code == 200
    assert r_replay.json()["batch_id"] == bid
    assert r_replay.json()["idempotent_replay"] is True

    # List & authorize & cancel
    assert any(b["batch_id"] == bid for b in client.get("/api/v1/academic-review/mcq/batches", headers=rev_hdr).json()["items"])
    r_auth = client.post(f"/api/v1/academic-review/mcq/batches/{bid}/authorize", headers=rev_hdr)
    assert r_auth.status_code == 200
    assert r_auth.json()["execution_authorized"] is True
    assert r_auth.json()["authorized_by"] == reviewer.id

    r_cancel = client.post(f"/api/v1/academic-review/mcq/batches/{bid}/cancel", headers=rev_hdr)
    assert r_cancel.status_code == 200
    assert r_cancel.json()["status"] == "CANCELLED"

    # 2. Seed a VALIDATION_FAILED draft, correct via /revalidate, approve with fresh fingerprint
    svc = BatchDraftingService(db_session)
    run_res = svc.run_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            intended_difficulty="PROFICIENT",
            question_count=1,
            idempotency_key="ei4c-api-draft-1",
        ),
        created_by=reviewer.id,
        llm_runner=lambda _s, _u, _m, _e: json.dumps(
            {
                "question_text": "An object accelerates from rest to 18 m/s in 2 s. What is its acceleration?",
                "option_a": "9 kg",
                "option_b": "6 kg",
                "option_c": "3 kg",
                "option_d": "12 kg",
                "correct_option": "A",
                "explanation": "Acceleration is 9 kg.",
                "math_check_expression": "18/2 == 9",
            }
        ),
    )
    qid = run_res["created_question_ids"][0]
    q_item = client.get("/api/v1/academic-review/mcq-queue", params={"validation_outcome": "VALIDATION_FAILED"}, headers=rev_hdr).json()["items"][0]
    assert q_item["id"] == qid

    # Cannot approve VALIDATION_FAILED
    assert client.post(
        f"/api/v1/academic-review/mcq/{qid}/decision",
        json={"decision": "APPROVE", "expected_content_fingerprint": q_item["content_fingerprint"], "formal_assessment_eligible": False},
        headers=rev_hdr,
    ).status_code == 422

    # Correct & revalidate -> stays DRAFT, VALIDATION_PASSED
    reval = client.post(
        f"/api/v1/academic-review/mcq/{qid}/revalidate",
        json={
            "option_a": "9 m/s²",
            "option_b": "6 m/s²",
            "option_c": "3 m/s²",
            "option_d": "12 m/s²",
            "explanation": "Using v = u + at, acceleration is 9 m/s².",
            "notes": "Corrected units to m/s²",
        },
        headers=rev_hdr,
    )
    assert reval.status_code == 200
    assert reval.json()["validation_outcome"] == "VALIDATION_PASSED"
    assert reval.json()["status"] == QuestionStatus.DRAFT.value

    # Stale fingerprint rejected (409), fresh fingerprint succeeds (200)
    assert client.post(
        f"/api/v1/academic-review/mcq/{qid}/decision",
        json={"decision": "APPROVE", "expected_content_fingerprint": q_item["content_fingerprint"], "formal_assessment_eligible": True},
        headers=rev_hdr,
    ).status_code == 409

    ok = client.post(
        f"/api/v1/academic-review/mcq/{qid}/decision",
        json={"decision": "APPROVE", "expected_content_fingerprint": reval.json()["content_fingerprint"], "formal_assessment_eligible": True, "notes": "Verified"},
        headers=rev_hdr,
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "APPROVED"
    assert len(ok.json()["review_history"]) == 2
