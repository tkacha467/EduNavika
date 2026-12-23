"""EI-7B.3 Focused Verification: Unified PYQ Catalogue API & Policy Binding.

Covers:
- Unauthenticated access rejected (401)
- Role-based visibility: students never receive restricted question_text, answers,
  restricted diagram URLs, or internal source PDF paths; reviewers receive full metadata
- Separate status fields (availability, extraction, verification, mapping, policy, rights)
- Language-variant deduplication (EN/HI) preserving available_languages & variant_count
- Filters (exam_code, year, language, question_type, eligibility) & pagination
- Unresolved identities & UNMAPPED counts tracked separately
- Subject-specific optional section attempt caps (independent per subject)
- Paper/exam/year policy binding validated before PYQ session creation
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
import pytest

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import UserRole
from backend.app.domain.marking_policies import (
    UnresolvedMarkingPolicyError,
    apply_optional_section_caps,
    resolve_marking_policy,
)
from backend.app.main import app
from backend.app.models.competitive_models import Examination, ExamPaper, Question
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.chapter_exam_service import ChapterExamService


def _seed_catalogue_fixture(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI7B3 {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    subj = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=2, title="Motion", is_active=True)
    db_session.add(ch)
    db_session.flush()
    t1 = Topic(chapter_id=ch.id, topic_order=1, title="Kinematics", is_active=True)
    t2 = Topic(chapter_id=ch.id, topic_order=2, title="Reconciled PYQ Topic", is_active=True)
    db_session.add_all([t1, t2])
    db_session.flush()

    for code, name, body in (
        ("JEE_ADVANCED", "JEE Advanced", "IIT JAB"),
        ("NEET_UG", "NEET UG", "NTA"),
    ):
        if not db_session.query(Examination).filter(Examination.code == code).first():
            db_session.add(Examination(code=code, name=name, conducting_body=body))
    db_session.flush()

    p_en = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier=f"JEE_ADV_2024_P1_EN_{uuid.uuid4().hex[:4]}",
        exam_code="JEE_ADVANCED",
        exam_year=2024,
        session_or_shift="Paper 1",
        paper_code="P1",
        total_questions=2,
        source_pdf_path="secret/internal/2024_1_English.pdf",
    )
    p_hi = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier=f"JEE_ADV_2024_P1_HI_{uuid.uuid4().hex[:4]}",
        exam_code="JEE_ADVANCED",
        exam_year=2024,
        session_or_shift="Paper 1",
        paper_code="P1",
        total_questions=2,
        source_pdf_path="secret/internal/2024_1_Hindi.pdf",
    )
    p_neet = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier=f"NEET_2021_EI7B3_{uuid.uuid4().hex[:4]}",
        exam_code="NEET_UG",
        exam_year=2021,
        session_or_shift="Booklet M4",
        paper_code="M4",
        total_questions=1,
    )
    db_session.add_all([p_en, p_hi, p_neet])
    db_session.flush()

    # EN + HI variants of the SAME official question (restricted, rights pending)
    q_en = Question(
        id=str(uuid.uuid4()), exam_paper_id=p_en.id, paper_question_number=1, topic_id=t1.id,
        question_type="SCQ", question_text="SECRET_STEM_EN", correct_answer_raw="B",
        diagram_asset_url="/api/v1/exams/assets/secret_en.png",
        answer_verification_status="UNVERIFIED", eligibility_for_scoring="INELIGIBLE_UNVERIFIED_KEY",
        quarantine_status="REVIEW_REQUIRED", publish_permission="FORBIDDEN",
        rights_status="PENDING_LEGAL_REVIEW", scoring_policy_version="IIT_JAB_2024_PENDING",
        content_hash=uuid.uuid4().hex,
    )
    q_hi = Question(
        id=str(uuid.uuid4()), exam_paper_id=p_hi.id, paper_question_number=1, topic_id=t1.id,
        question_type="SCQ", question_text="SECRET_STEM_HI", correct_answer_raw="B",
        diagram_asset_url="/api/v1/exams/assets/secret_hi.png",
        answer_verification_status="UNVERIFIED", eligibility_for_scoring="INELIGIBLE_UNVERIFIED_KEY",
        quarantine_status="REVIEW_REQUIRED", publish_permission="FORBIDDEN",
        rights_status="PENDING_LEGAL_REVIEW", scoring_policy_version="IIT_JAB_2024_PENDING",
        content_hash=uuid.uuid4().hex,
    )
    # Unmapped fallback question + unresolved identity question (no paper)
    q_unmapped = Question(
        id=str(uuid.uuid4()), exam_paper_id=None, paper_question_number=None, topic_id=t2.id,
        question_type="NUMERICAL", question_text="ORPHAN_NUMERICAL", correct_answer_raw="42",
        answer_verification_status="VERIFIED", eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        quarantine_status="CLEAN", publish_permission="APPROVED",
        rights_status="PENDING_LEGAL_REVIEW", scoring_policy_version="UNRESOLVED_POLICY",
        content_hash=uuid.uuid4().hex,
    )
    # Mismatched policy on NEET paper (JEE Main policy bound to NEET paper)
    q_bad_pol = Question(
        id=str(uuid.uuid4()), exam_paper_id=p_neet.id, paper_question_number=1, topic_id=t1.id,
        question_type="SCQ", question_text="Mismatched policy Q", correct_answer_raw="A",
        answer_verification_status="VERIFIED", eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        quarantine_status="CLEAN", publish_permission="APPROVED",
        rights_status="CLEARED", scoring_policy_version="JEE_MAIN_2022_2024_V1",
        content_hash=uuid.uuid4().hex,
    )
    db_session.add_all([q_en, q_hi, q_unmapped, q_bad_pol])
    db_session.flush()

    u_stu = User(
        id=str(uuid.uuid4()), email=f"stu_ei7b3_{uuid.uuid4().hex[:4]}@test.edu",
        name="Stu", hashed_password=get_password_hash("TestPass123!"), role=UserRole.STUDENT, is_active=True,
    )
    u_rev = User(
        id=str(uuid.uuid4()), email=f"rev_ei7b3_{uuid.uuid4().hex[:4]}@test.edu",
        name="Rev", hashed_password=get_password_hash("TestPass123!"), role=UserRole.REVIEWER, is_active=True,
    )
    db_session.add_all([u_stu, u_rev])
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=u_stu.id, standard_id=std11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return p_neet, u_stu, u_rev, stu


def test_ei7b3_catalogue_rbac_dedup_filters_and_pagination(db_session):
    _p_neet, u_stu, u_rev, _stu = _seed_catalogue_fixture(db_session)
    client = TestClient(app)

    assert client.get("/api/v1/exams/pyq-catalogue").status_code == 401

    stu_tok = client.post("/api/v1/auth/login", json={"email": u_stu.email, "password": "TestPass123!"}).json()["access_token"]
    rev_tok = client.post("/api/v1/auth/login", json={"email": u_rev.email, "password": "TestPass123!"}).json()["access_token"]
    stu_hdr = {"Authorization": f"Bearer {stu_tok}"}
    rev_hdr = {"Authorization": f"Bearer {rev_tok}"}

    # Student query for JEE_ADVANCED 2024 -> EN/HI deduplicated to 1 question, NO leaked restricted fields
    r_stu = client.get("/api/v1/exams/pyq-catalogue?exam_code=JEE_ADVANCED&year=2024&language=HI", headers=stu_hdr)
    assert r_stu.status_code == 200
    data = r_stu.json()
    assert data["summary"]["total_unique_questions"] == 1
    assert data["summary"]["unmapped_questions_total"] == 1
    assert data["summary"]["unresolved_identity_questions_total"] == 1
    q = data["questions"][0]
    assert q["available_languages"] == ["EN", "HI"]
    assert q["variant_count"] == 2
    assert "question_text" not in q
    assert "correct_answer_raw" not in q
    assert "diagram_asset_url" not in q
    assert "source_pdf_path" not in q
    for key in (
        "availability_status",
        "extraction_status",
        "answer_verification_status",
        "curriculum_mapping_status",
        "marking_policy_status",
        "publication_rights_status",
    ):
        assert key in q

    # Reviewer receives internal metadata & restricted stem
    r_rev = client.get("/api/v1/exams/pyq-catalogue?exam_code=JEE_ADVANCED&year=2024", headers=rev_hdr)
    assert r_rev.status_code == 200
    rq = r_rev.json()["questions"][0]
    assert rq["question_text"] == "SECRET_STEM_EN"
    assert rq["correct_answer_raw"] == "B"
    assert rq["source_pdf_path"] == "secret/internal/2024_1_English.pdf"

    # Pagination check across all questions
    r_pg = client.get("/api/v1/exams/pyq-catalogue?page=1&page_size=2", headers=stu_hdr)
    assert r_pg.status_code == 200
    assert len(r_pg.json()["questions"]) == 2
    assert r_pg.json()["pagination"]["total_items"] == 3
    assert r_pg.json()["pagination"]["total_pages"] == 2

    # UNMAPPED filter
    r_unm = client.get("/api/v1/exams/pyq-catalogue?eligibility=UNMAPPED", headers=stu_hdr)
    assert r_unm.status_code == 200
    assert r_unm.json()["summary"]["total_unique_questions"] == 1
    assert r_unm.json()["questions"][0]["curriculum_mapping_status"] == "UNMAPPED"


def test_ei7b3_policy_binding_and_subject_specific_section_caps(db_session):
    p_neet, _u_stu, _u_rev, stu = _seed_catalogue_fixture(db_session)

    # Mismatched JEE_MAIN policy on NEET_UG paper must fail before session creation
    with pytest.raises(UnresolvedMarkingPolicyError):
        ChapterExamService(db_session).start_pyq_paper_session(
            student_id=stu.id,
            paper_identifier=p_neet.paper_identifier,
            simulation=False,
        )

    # Subject-specific optional section caps: Physics & Chemistry Sec B each cap independently at 5
    pol = resolve_marking_policy("JEE_MAIN_2022_2024_V1")
    items = (
        [{"subject_code": "PHY", "section_code": "SEC_B", "is_attempted": True, "points_awarded": 4.0, "is_correct": True, "outcome_code": "CORRECT_FULL"} for _ in range(6)]
        + [{"subject_code": "CHEM", "section_code": "SEC_B", "is_attempted": True, "points_awarded": 4.0, "is_correct": True, "outcome_code": "CORRECT_FULL"} for _ in range(6)]
    )
    capped = apply_optional_section_caps(items, pol.optional_section_max_attempts)
    assert sum(i["points_awarded"] for i in capped) == 40.0  # 5*4 PHY + 5*4 CHEM
    assert capped[5]["outcome_code"] == "IGNORED_OVER_SECTION_CAP"
    assert capped[11]["outcome_code"] == "IGNORED_OVER_SECTION_CAP"
