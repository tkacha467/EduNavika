"""
Sprint 5 Batch 3: Multimodal PYQ academic review queue/decisions and
academic template approval gate tests.
"""

from __future__ import annotations

import uuid
import pytest

from backend.app.domain.enums import UserRole
from backend.app.models.competitive_models import Examination, ExamPaper, Question, QuestionOption
from backend.app.models.core_models import User
from backend.app.services.question_generation_service import QuestionGenerationService


def test_multimodal_pyq_review_queue_authorization_and_decision(
    client,
    db_session,
    seed_data,
    student_auth_headers,
    auth_headers_for,
):
    reviewer = User(
        id=str(uuid.uuid4()),
        name="Dr. Mehta",
        email="reviewer_s5b3@edunavika.org",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add(reviewer)
    db_session.flush()
    reviewer_headers = auth_headers_for(db_session, reviewer)

    exam = Examination(code="NEET_UG", name="NEET UG", conducting_body="NTA")
    db_session.add(exam)
    db_session.flush()
    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier="NEET_2021_M4_REV_TEST",
        exam_code="NEET_UG",
        exam_year=2021,
        session_or_shift="M4",
        paper_code="M4",
        total_questions=1,
        source_pdf_path="neet-2021.pdf",
        source_pdf_hash="hash",
    )
    db_session.add(paper)
    db_session.flush()

    q = Question(
        id=str(uuid.uuid4()),
        exam_paper_id=paper.id,
        paper_question_number=4,
        topic_id=seed_data["topic"].id,
        question_type="SCQ",
        question_text="Circuit diagram question",
        diagram_asset_url="/api/v1/exams/assets/neet_2021_m4/q4.png",
        correct_answer_raw=None,
        answer_verification_status="UNVERIFIED",
        quarantine_status="REVIEW_REQUIRED",
        verification_status="REVIEW_PENDING",
        eligibility_for_scoring="INELIGIBLE_REQUIRES_ASSET",
        publish_permission="FORBIDDEN",
        content_hash=f"rev-q-{uuid.uuid4()}",
    )
    db_session.add(q)
    db_session.flush()
    db_session.add(
        QuestionOption(
            id=str(uuid.uuid4()),
            question_id=q.id,
            option_key="A",
            option_text="3C",
            is_correct=False,
            sort_order=0,
        )
    )
    db_session.add(
        QuestionOption(
            id=str(uuid.uuid4()),
            question_id=q.id,
            option_key="B",
            option_text="2C",
            is_correct=False,
            sort_order=1,
        )
    )
    db_session.commit()

    # Student denied 403
    stu_resp = client.get("/api/v1/academic-review/pyq-queue", headers=student_auth_headers)
    assert stu_resp.status_code == 403

    # Reviewer sees diagram PYQ in queue
    rev_list = client.get("/api/v1/academic-review/pyq-queue?has_diagram=true", headers=reviewer_headers)
    assert rev_list.status_code == 200
    data = rev_list.json()
    assert data["with_diagram_count"] >= 1
    matched = next((item for item in data["items"] if item["question_id"] == q.id), None)
    assert matched is not None
    assert matched["source_document_name"] == "neet-2021.pdf"
    assert "source_pdf_path" not in matched
    assert len(matched["options"]) == 2
    assert matched["options"][1]["option_key"] == "B"

    # Cannot approve without official answer
    no_ans = client.post(
        f"/api/v1/academic-review/pyq/{q.id}/decision",
        json={"decision": "APPROVE", "notes": "looks fine"},
        headers=reviewer_headers,
    )
    assert no_ans.status_code == 422

    # Approving with official answer clears quarantine
    ok_resp = client.post(
        f"/api/v1/academic-review/pyq/{q.id}/decision",
        json={"decision": "APPROVE", "official_answer": "B", "notes": "Verified diagram + key"},
        headers=reviewer_headers,
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["quarantine_status"] == "CLEAN"
    assert body["eligibility_for_scoring"] == "ELIGIBLE_FOR_SCORING"
    assert body["publish_permission"] == "APPROVED"


def test_template_academic_approval_gate_blocks_unapproved_operational_practice(db_session, seed_data):
    from backend.app.domain.enums import ContentType
    from backend.app.models.curriculum_models import LearningContent

    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Work and Kinetic Energy",
        content_text="Kinetic energy K = 1/2 m v^2.",
        source_document="Std-11_Physics_Part_1.pdf",
        source_page=12,
        source_reference="Ch 5",
    )
    db_session.add(lc)
    db_session.commit()

    reviewer = User(
        id=str(uuid.uuid4()),
        name="Template Reviewer",
        email="tmpl_rev@edunavika.org",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add(reviewer)
    db_session.commit()

    svc = QuestionGenerationService(db_session)

    assert svc.get_template_review_status("PHYSICS_WORK_ENERGY") == "TEMPLATE_REGISTERED_CANDIDATE_ONLY"

    # Draft candidate generation still works
    draft_res = svc.generate_and_stage_drafts(
        template_id="PHYSICS_WORK_ENERGY",
        topic_id=seed_data["topic"].id,
        params_list=[{"mass": 4, "velocity": 5}],
        source_content_id=lc.id,
        operational_practice=False,
    )
    assert draft_res["created_count"] == 1

    # Operational practice generation blocked until academic approval
    with pytest.raises(ValueError, match="TEMPLATE_REGISTERED_CANDIDATE_ONLY"):
        svc.generate_and_stage_drafts(
            template_id="PHYSICS_WORK_ENERGY",
            topic_id=seed_data["topic"].id,
            params_list=[{"mass": 4, "velocity": 5}],
            source_content_id=lc.id,
            operational_practice=True,
        )

    # Explicit persistent academic approval unlocks operational practice
    approval = svc.approve_template_for_practice(
        template_id="PHYSICS_WORK_ENERGY",
        reviewer_id=reviewer.id,
        notes="Formula and distractors verified.",
    )
    assert approval["review_status"] == "ACADEMICALLY_APPROVED"
    assert len(approval["content_fingerprint"]) == 64

    # Fresh service instance simulates restart / multi-worker persistence
    svc2 = QuestionGenerationService(db_session)
    assert svc2.get_template_review_status("PHYSICS_WORK_ENERGY") == "ACADEMICALLY_APPROVED"
    # Version-bound check: bumping/querying a different version is NOT approved
    assert svc2.get_template_review_status("PHYSICS_WORK_ENERGY", "det-tmpl-v2.0") == "TEMPLATE_REGISTERED_CANDIDATE_ONLY"
    with pytest.raises(ValueError, match="version mismatch"):
        svc2.approve_template_for_practice(
            template_id="PHYSICS_WORK_ENERGY",
            reviewer_id=reviewer.id,
            template_version="det-tmpl-v2.0",
            notes="Mismatched version",
        )
    op_res = svc2.generate_and_stage_drafts(
        template_id="PHYSICS_WORK_ENERGY",
        topic_id=seed_data["topic"].id,
        params_list=[{"mass": 6, "velocity": 10}],
        source_content_id=lc.id,
        operational_practice=True,
    )
    assert op_res["created_count"] == 1
