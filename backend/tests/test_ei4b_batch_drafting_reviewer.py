"""
EI-4B Focused Verification Tests: Controlled Batch Drafting & Academic Reviewer QA Integration.

Covers:
- Batch lifecycle (QUEUED -> RUNNING -> COMPLETED / PARTIAL_FAILURE / FAILED / CANCELLED)
- Idempotency key replay (no duplicate drafts)
- Bounded retries and exact/semantic duplicate prevention
- Strict DRAFT persistence with citation, source fingerprint, model/version, intended difficulty,
  validation outcome/warnings/errors/checks, and generation_batch_id
- Reviewer API filters (subject, chapter, difficulty, validation_outcome, batch_id)
- Hard block preventing VALIDATION_FAILED approval until corrected and revalidated
- Fingerprint conflict protection (409) and immutable review_history audit log
- Reviewer RBAC (STUDENT rejected with 403) and student-content isolation
"""

from __future__ import annotations

import json
import uuid

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import ContentType, QuestionStatus, UserRole
from backend.app.models.assessment_models import MCQQuestion, QuestionHistory
from backend.app.models.core_models import User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.batch_drafting_service import (
    BatchDraftRequest,
    BatchDraftStatus,
    BatchDraftingService,
)
from backend.app.services.textbook_rag_service import TextbookRAGService


def _seed_ei4b_world(db_session):
    BatchDraftingService.reset_registry_for_tests()
    std11 = Standard(grade_number=11, name=f"Std 11 EI4B {uuid.uuid4().hex[:4]}", is_active=True)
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
        content_text=(
            "For uniform acceleration a, final velocity v = u + a*t connects initial velocity u "
            "and time t. Displacement is given by s = u*t + 0.5*a*t**2."
        ),
        content_metadata={
            "verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED",
            "textbook_title": "Std 11 Physics (Part 1)",
            "edition": "GSEB/NCERT (2025)",
            "pdf_page_number": 42,
            "printed_page_number": "34",
            "language": "en",
        },
    )
    pw_hash = get_password_hash("TestPass123!")
    reviewer = User(
        id=str(uuid.uuid4()),
        email=f"reviewer-{uuid.uuid4().hex[:6]}@test.edu",
        name="Academic Reviewer",
        hashed_password=pw_hash,
        role=UserRole.REVIEWER,
        is_active=True,
    )
    student = User(
        id=str(uuid.uuid4()),
        email=f"student-{uuid.uuid4().hex[:6]}@test.edu",
        name="Test Student",
        hashed_password=pw_hash,
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([lc, reviewer, student])
    db_session.commit()
    return std11, phy, ch, topic, lc, reviewer, student


def _auth_headers(client, user: User) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": user.email, "password": "TestPass123!"})
    assert resp.status_code == 200, f"Login failed: {resp.status_code} {resp.text}"
    tok = resp.json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_ei4b_batch_lifecycle_persistence_idempotency_and_cancellation(db_session):
    _, phy, ch, topic, _, reviewer, _ = _seed_ei4b_world(db_session)
    svc = BatchDraftingService(db_session)

    # 1. Valid batch with 3 items: VALIDATION_PASSED, NEEDS_EXPERT_REVIEW (missing unit), VALIDATION_FAILED (invalid unit)
    outputs = [
        json.dumps(
            {
                "question_text": "An object accelerates uniformly from rest to 18 m/s in 2 s. What is the acceleration?",
                "option_a": "3.6 m/s²",
                "option_b": "6 m/s²",
                "option_c": "9 m/s²",
                "option_d": "18 m/s²",
                "correct_option": "C",
                "explanation": "Using v = u + at with u = 0, v = 18 m/s, t = 2 s gives acceleration 9 m/s².",
                "concept_title": "Kinematic Equations",
                "math_check_expression": "0 + 9*2 == 18",
            }
        ),
        json.dumps(
            {
                "question_text": "If initial velocity is 0 and acceleration is 4 m/s² for 3 s, calculate the final velocity.",
                "option_a": "12",
                "option_b": "8",
                "option_c": "6",
                "option_d": "15",
                "correct_option": "A",
                "explanation": "Using v = u + at gives velocity 12.",
                "concept_title": "Velocity-Time",
                "math_check_expression": "0 + 4*3 == 12",
            }
        ),
        json.dumps(
            {
                "question_text": "A car speeds up from rest to 20 m/s in 4 seconds. Find its acceleration.",
                "option_a": "5 kg",
                "option_b": "4 kg",
                "option_c": "10 kg",
                "option_d": "2 kg",
                "correct_option": "A",
                "explanation": "Acceleration is 5 kg from v = u + at.",
                "concept_title": "Acceleration Units",
                "math_check_expression": "0 + 5*4 == 20",
            }
        ),
    ]
    idx = {"i": 0}

    def _runner(_s, _u, _m, _e):
        val = outputs[idx["i"]]
        idx["i"] += 1
        return val

    req = BatchDraftRequest(
        standard_grade=11,
        subject_code=phy.code,
        chapter_id=ch.id,
        topic_id=topic.id,
        intended_difficulty="PROFICIENT",
        question_count=3,
        language="en",
        idempotency_key="ei4b-idem-001",
    )
    res = svc.run_batch(req, created_by=reviewer.id, llm_runner=_runner)
    assert res["status"] == BatchDraftStatus.COMPLETED.value
    assert res["progress"]["persisted_count"] == 3
    assert res["progress"]["validation_passed_count"] == 1
    assert res["progress"]["needs_review_count"] == 1
    assert res["progress"]["validation_failed_count"] == 1

    # Verify all persisted strictly as DRAFT with full metadata in QuestionHistory
    qs = db_session.query(MCQQuestion).filter(MCQQuestion.id.in_(res["created_question_ids"])).all()
    assert len(qs) == 3
    for q in qs:
        assert q.status == QuestionStatus.DRAFT
        assert q.formal_assessment_eligible is False
        hist = db_session.query(QuestionHistory).filter(QuestionHistory.question_id == q.id).first()
        assert hist is not None
        meta = hist.generation_metadata
        assert meta["generation_batch_id"] == res["batch_id"]
        assert meta["intended_difficulty"] == "PROFICIENT"
        assert meta["source_fingerprint"]
        assert meta["citation"]["pdf_page_number"] == 42
        assert meta["validation_outcome"] in ("VALIDATION_PASSED", "NEEDS_EXPERT_REVIEW", "VALIDATION_FAILED")

    # 2. Idempotent replay returns exact same batch without creating duplicates
    replay = svc.run_batch(req, created_by=reviewer.id, llm_runner=_runner)
    assert replay["batch_id"] == res["batch_id"]
    assert replay["idempotent_replay"] is True
    assert db_session.query(MCQQuestion).count() == 3

    # 3. Queued cancellation
    q_rec, _ = svc.create_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            question_count=2,
            idempotency_key="ei4b-cancel-queued",
        ),
        created_by=reviewer.id,
    )
    cancelled_q = svc.cancel_batch(q_rec.batch_id)
    assert cancelled_q["status"] == BatchDraftStatus.CANCELLED.value

    # 4. Mid-run cancellation stops before slot 2
    mid_res = svc.run_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            question_count=3,
            idempotency_key="ei4b-cancel-mid",
        ),
        created_by=reviewer.id,
        llm_runner=lambda _s, _u, _m, _e: json.dumps(
            {
                "question_text": "What is the displacement of a particle starting from rest with a = 2 m/s² for 5 s?",
                "option_a": "25 m",
                "option_b": "10 m",
                "option_c": "50 m",
                "option_d": "15 m",
                "correct_option": "A",
                "explanation": "Using s = ut + 0.5at² = 25 m.",
                "math_check_expression": "0.5*2*25 == 25",
            }
        ),
        cancel_check=lambda slot: slot >= 2,
    )
    assert mid_res["status"] == BatchDraftStatus.CANCELLED.value
    assert mid_res["progress"]["persisted_count"] == 1


def test_ei4b_partial_failure_retries_and_duplicate_prevention(db_session):
    _, phy, ch, topic, _, reviewer, _ = _seed_ei4b_world(db_session)
    svc = BatchDraftingService(db_session)
    calls = {"n": 0}

    dup_payload = json.dumps(
        {
            "question_text": "A train starts from rest with uniform acceleration 3 m/s² for 4 s. What is its velocity?",
            "option_a": "12 m/s",
            "option_b": "6 m/s",
            "option_c": "9 m/s",
            "option_d": "15 m/s",
            "correct_option": "A",
            "explanation": "v = u + at = 0 + 3*4 = 12 m/s.",
            "math_check_expression": "0 + 3*4 == 12",
        }
    )

    def _flaky_runner(_s, _u, _m, _e):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ValueError("INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT")
        if calls["n"] == 2:
            return dup_payload  # retry succeeds for slot 1
        if calls["n"] == 3:
            return dup_payload  # slot 2 is exact duplicate -> skipped
        return "not valid json"  # slot 3 malformed -> error

    res = svc.run_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            question_count=3,
            max_retries=1,
            idempotency_key="ei4b-partial-001",
        ),
        created_by=reviewer.id,
        llm_runner=_flaky_runner,
    )
    assert res["status"] == BatchDraftStatus.PARTIAL_FAILURE.value
    assert res["progress"]["persisted_count"] == 1
    assert res["progress"]["duplicate_skipped_count"] == 1
    assert res["progress"]["error_count"] == 1


def test_ei4b_reviewer_api_filters_block_failed_revalidate_audit_and_rbac(client, db_session):
    _, phy, ch, topic, _, reviewer, student = _seed_ei4b_world(db_session)
    svc = BatchDraftingService(db_session)

    # Seed one VALIDATION_FAILED question via batch
    res = svc.run_batch(
        BatchDraftRequest(
            standard_grade=11,
            subject_code=phy.code,
            chapter_id=ch.id,
            topic_id=topic.id,
            intended_difficulty="PROFICIENT",
            question_count=1,
            idempotency_key="ei4b-api-001",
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
    qid = res["created_question_ids"][0]
    batch_id = res["batch_id"]

    # 1. STUDENT RBAC blocked (403)
    stu_hdr = _auth_headers(client, student)
    assert client.get("/api/v1/academic-review/mcq-queue", headers=stu_hdr).status_code == 403
    assert client.get(f"/api/v1/academic-review/mcq/batches/{batch_id}", headers=stu_hdr).status_code == 403

    # 2. Student-content isolation: DRAFT question & unapproved LearningContent never returned under STUDENT_LEARNING
    rag_res = TextbookRAGService.from_learning_contents(db_session).retrieve(
        query="acceleration velocity",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code=phy.code,
        chapter_id=ch.id,
        topic_id=topic.id,
    )
    assert rag_res["status"] == "INSUFFICIENT_EVIDENCE"

    # 3. Reviewer filters by subject, chapter, difficulty, validation_outcome, batch_id
    rev_hdr = _auth_headers(client, reviewer)
    q_resp = client.get(
        "/api/v1/academic-review/mcq-queue",
        params={
            "subject_id": phy.code,
            "chapter_id": ch.id,
            "difficulty": "PROFICIENT",
            "validation_outcome": "VALIDATION_FAILED",
            "batch_id": batch_id,
        },
        headers=rev_hdr,
    )
    assert q_resp.status_code == 200
    items = q_resp.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["validation_outcome"] == "VALIDATION_FAILED"
    assert item["generation_batch_id"] == batch_id
    assert item["source_fingerprint"]
    assert "PHYSICS_INVALID_UNIT:acceleration:kg" in item["validation_errors"]

    # 4. Approving VALIDATION_FAILED question is HARD-BLOCKED (422) even for practice-only
    bad_approve = client.post(
        f"/api/v1/academic-review/mcq/{qid}/decision",
        json={
            "decision": "APPROVE",
            "expected_content_fingerprint": item["content_fingerprint"],
            "formal_assessment_eligible": False,
        },
        headers=rev_hdr,
    )
    assert bad_approve.status_code == 422

    # 5. Reviewer corrects units & revalidates -> VALIDATION_PASSED, stays DRAFT, audit recorded
    reval = client.post(
        f"/api/v1/academic-review/mcq/{qid}/revalidate",
        json={
            "option_a": "9 m/s²",
            "option_b": "6 m/s²",
            "option_c": "3 m/s²",
            "option_d": "12 m/s²",
            "explanation": "Using v = u + at, acceleration is 9 m/s².",
            "notes": "Fixed unit from kg to m/s²",
        },
        headers=rev_hdr,
    )
    assert reval.status_code == 200
    reval_data = reval.json()
    assert reval_data["validation_outcome"] == "VALIDATION_PASSED"
    assert reval_data["status"] == "DRAFT"
    assert reval_data["formal_assessment_eligible"] is False
    assert len(reval_data["review_history"]) == 1
    assert reval_data["review_history"][0]["action"] == "REVALIDATED"

    # 6. Stale fingerprint rejected with 409 Conflict
    stale_fp = client.post(
        f"/api/v1/academic-review/mcq/{qid}/decision",
        json={
            "decision": "APPROVE",
            "expected_content_fingerprint": item["content_fingerprint"],
            "formal_assessment_eligible": True,
        },
        headers=rev_hdr,
    )
    assert stale_fp.status_code == 409

    # 7. Valid fingerprint + explicit human approval succeeds and appends audit history
    ok_approve = client.post(
        f"/api/v1/academic-review/mcq/{qid}/decision",
        json={
            "decision": "APPROVE",
            "expected_content_fingerprint": reval_data["content_fingerprint"],
            "formal_assessment_eligible": True,
            "notes": "Approved after unit fix and revalidation",
        },
        headers=rev_hdr,
    )
    assert ok_approve.status_code == 200
    ok_data = ok_approve.json()
    assert ok_data["status"] == "APPROVED"
    assert ok_data["formal_assessment_eligible"] is True
    assert len(ok_data["review_history"]) == 2
    assert ok_data["review_history"][1]["action"] == "APPROVE"
