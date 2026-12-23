"""EI-7B.2 Focused Verification: Versioned Examination Marking & Scoring Engine.

Covers:
- Declarative marking policy registry (official source references required for verified policies)
- Unresolved / pending / unknown policies raise UnresolvedMarkingPolicyError (no guessed defaults)
- SCQ, MCQ_MULTIPLE partial credit, NUMERICAL tolerance & year-specific negative marking,
  MATCHING, optional section attempt caps, BONUS, DROPPED_FULL_MARKS, DROPPED_EXCLUDED
- CompetitiveAssessmentService immutable scoring snapshots & historical result preservation
- ChapterExamService._evaluate_question_response fixes for MCQ_MULTIPLE, NUMERICAL, MATCHING
- PUBLIC_OFFICIAL_KEY alone fails closed and cannot authorize question redistribution
"""

from __future__ import annotations

import uuid

import pytest

from backend.app.domain.enums import UserRole
from backend.app.domain.marking_policies import (
    MARKING_POLICY_REGISTRY,
    UnresolvedMarkingPolicyError,
    apply_optional_section_caps,
    evaluate_question_with_policy,
    resolve_marking_policy,
)
from backend.app.domain.pyq_identity import is_question_publication_eligible, is_rights_cleared
from backend.app.models.competitive_models import Examination, ExamPaper, Question, QuestionOption
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.chapter_exam_service import ChapterExamService
from backend.app.services.competitive_assessment_service import CompetitiveAssessmentService
from backend.app.services.pyq_processing_engine import PYQProcessingEngine


def _seed_scoring_fixture(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI7B2 {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    subj = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Kinematics", is_active=True)
    db_session.add(ch)
    db_session.flush()
    t1 = Topic(chapter_id=ch.id, topic_order=1, title="Motion in 1D", is_active=True)
    db_session.add(t1)
    db_session.flush()

    for code, name, body in (
        ("JEE_MAIN", "JEE Main", "NTA"),
        ("JEE_ADVANCED", "JEE Advanced", "IIT JAB"),
    ):
        if not db_session.query(Examination).filter(Examination.code == code).first():
            db_session.add(Examination(code=code, name=name, conducting_body=body))
    db_session.flush()

    u = User(
        id=str(uuid.uuid4()),
        email=f"ei7b2_{uuid.uuid4().hex[:4]}@test.edu",
        name="Stu EI7B2",
        hashed_password="test-hash-not-real",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return t1, stu


def test_ei7b2_registry_source_references_and_fail_closed_unresolved():
    for pid, pol in MARKING_POLICY_REGISTRY.items():
        if pol.verified:
            assert pol.official_source_reference, f"Verified policy {pid} missing official_source_reference"

    for bad in (None, "", "UNRESOLVED_POLICY", "IIT_JAB_2025_PENDING", "NEET_UG_2025_2026_PENDING", "JEE_MAIN_2026_PENDING", "NO_SUCH_POLICY"):
        with pytest.raises(UnresolvedMarkingPolicyError):
            resolve_marking_policy(bad, require_verified=True)

    # :key_version suffix resolves base policy cleanly
    pol = resolve_marking_policy("JEE_MAIN_2022_2024_V1:final-v2", require_verified=True)
    assert pol.policy_id == "JEE_MAIN_2022_2024_V1"
    assert pol.numerical_incorrect == -1.0


def test_ei7b2_all_question_types_partial_credit_tolerance_dropped_and_caps():
    # JEE Main 2020 numerical wrong -> 0.0; JEE Main 2022-2024 numerical wrong -> -1.0
    jm2020 = resolve_marking_policy("JEE_MAIN_2020_V1")
    jm2024 = resolve_marking_policy("JEE_MAIN_2022_2024_V1")
    pts20, corr20, _, _ = evaluate_question_with_policy(policy=jm2020, question_type="NUMERICAL", numerical_value=9.0, correct_answer_raw="5.0", epsilon=0.01)
    pts24, corr24, _, _ = evaluate_question_with_policy(policy=jm2024, question_type="NUMERICAL", numerical_value=9.0, correct_answer_raw="5.0", epsilon=0.01)
    assert (pts20, corr20) == (0.0, False)
    assert (pts24, corr24) == (-1.0, False)

    # Tolerance hit
    pts_ok, corr_ok, _, _ = evaluate_question_with_policy(policy=jm2024, question_type="NUMERICAL", numerical_value=5.005, correct_answer_raw="5.0", epsilon=0.01)
    assert (pts_ok, corr_ok) == (4.0, True)

    # JEE Advanced MCQ_MULTIPLE partial credit (+4, +3, +2, +1, -2)
    adv_mc = resolve_marking_policy("JEE_ADV_MCQ_MULTI_PARTIAL_V1")
    assert evaluate_question_with_policy(policy=adv_mc, question_type="MCQ_MULTIPLE", selected_options=["A", "B", "C", "D"], correct_options=["A", "B", "C", "D"])[0] == 4.0
    assert evaluate_question_with_policy(policy=adv_mc, question_type="MCQ_MULTIPLE", selected_options=["A", "B", "C"], correct_options=["A", "B", "C", "D"])[0] == 3.0
    assert evaluate_question_with_policy(policy=adv_mc, question_type="MCQ_MULTIPLE", selected_options=["A", "B"], correct_options=["A", "B", "C"])[0] == 2.0
    assert evaluate_question_with_policy(policy=adv_mc, question_type="MCQ_MULTIPLE", selected_options=["A"], correct_options=["A", "B"])[0] == 1.0
    assert evaluate_question_with_policy(policy=adv_mc, question_type="MCQ_MULTIPLE", selected_options=["A", "D"], correct_options=["A", "B"])[0] == -2.0

    # MATCHING
    adv_match = resolve_marking_policy("JEE_ADV_MATCHING_PLUS3_MINUS1_V1")
    assert evaluate_question_with_policy(policy=adv_match, question_type="MATCHING", selected_option="B", correct_answer_raw="B")[0] == 3.0
    assert evaluate_question_with_policy(policy=adv_match, question_type="MATCHING", selected_option="C", correct_answer_raw="B")[0] == -1.0

    # BONUS / DROPPED_FULL_MARKS and DROPPED_EXCLUDED
    assert evaluate_question_with_policy(policy=jm2024, question_type="SCQ", official_status="BONUS")[0] == 4.0
    assert evaluate_question_with_policy(policy=jm2024, question_type="SCQ", evaluation_policy="DROPPED_EXCLUDED")[0] == 0.0

    # Optional section attempt cap (JEE Main Sec B: first 5 of 10)
    sec_items = [{"section_code": "SEC_B", "is_attempted": True, "points_awarded": 4.0, "is_correct": True, "outcome_code": "CORRECT_FULL"} for _ in range(7)]
    capped = apply_optional_section_caps(sec_items, jm2024.optional_section_max_attempts)
    assert sum(i["points_awarded"] for i in capped) == 20.0
    assert capped[5]["outcome_code"] == "IGNORED_OVER_SECTION_CAP"
    assert capped[6]["outcome_code"] == "IGNORED_OVER_SECTION_CAP"


def test_ei7b2_immutable_snapshot_and_unresolved_policy_blocks_scoring(db_session):
    t1, stu = _seed_scoring_fixture(db_session)
    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier=f"JM2024_TEST_{uuid.uuid4().hex[:4]}",
        exam_code="JEE_MAIN",
        exam_year=2024,
        session_or_shift="S1",
        paper_code="P1",
        total_questions=1,
    )
    db_session.add(paper)
    db_session.flush()

    q = Question(
        id=str(uuid.uuid4()),
        exam_paper_id=paper.id,
        paper_question_number=1,
        topic_id=t1.id,
        question_type="NUMERICAL",
        question_text="2 + 3 = ?",
        correct_answer_raw="5",
        numerical_min_val=5.0,
        numerical_max_val=5.0,
        numerical_tolerance_epsilon=0.01,
        answer_verification_status="VERIFIED",
        eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        quarantine_status="CLEAN",
        publish_permission="APPROVED",
        rights_status="CLEARED",
        evaluation_policy="JEE_MAIN_2022_2024_V1",
        scoring_policy_version="JEE_MAIN_2022_2024_V1:final-v1",
        content_hash=uuid.uuid4().hex,
    )
    db_session.add(q)
    db_session.flush()
    db_session.add(QuestionOption(id=str(uuid.uuid4()), question_id=q.id, option_key="A", option_text="5", is_correct=True, sort_order=0))
    db_session.commit()

    svc = CompetitiveAssessmentService(db_session)
    sess = svc.start_assessment_session(student_id=stu.id, exam_code="JEE_MAIN", paper_id=paper.id)
    svc.save_response(sess["session_id"], q.id, numerical_value=99.0, status="ANSWERED", time_spent_seconds=12)
    res1 = svc.submit_assessment(sess["session_id"])

    # JEE Main 2022-2024 numerical wrong must be -1.0 and snapshot stored immutably
    assert res1["total_score"] == -1.0
    assert "JEE_MAIN_2022_2024_V1" in res1["marking_policy_snapshots"]
    assert res1["marking_policy_snapshots"]["JEE_MAIN_2022_2024_V1"]["verified"] is True

    # Mutate live question policy later -> already-submitted result remains immutable!
    q.scoring_policy_version = "JEE_MAIN_2020_V1"
    db_session.commit()
    res2 = svc.submit_assessment(sess["session_id"])
    assert res2["total_score"] == -1.0

    # Unresolved policy blocks official scoring rather than guessing defaults
    q.scoring_policy_version = "UNRESOLVED_POLICY"
    db_session.commit()
    sess_bad = svc.start_assessment_session(student_id=stu.id, exam_code="JEE_MAIN", paper_id=paper.id)
    svc.save_response(sess_bad["session_id"], q.id, numerical_value=5.0, status="ANSWERED", time_spent_seconds=5)
    with pytest.raises(UnresolvedMarkingPolicyError):
        svc.submit_assessment(sess_bad["session_id"])

    # ChapterExamService compatibility check (MCQ_MULTIPLE partial credit)
    cex = ChapterExamService(db_session)
    pts, is_corr, attempted = cex._evaluate_question_response(
        {"question_type": "MCQ_MULTIPLE", "_scoring_policy_version": "JEE_ADV_MCQ_MULTI_PARTIAL_V1", "_correct_options": ["A", "B", "C"]},
        type("R", (), {"selected_options": ["A", "B"], "numerical_value": None, "status": "ANSWERED"})(),
        "JEE_ADVANCED",
    )
    assert (pts, is_corr, attempted) == (2.0, False, True)


def test_ei7b2_public_official_key_fails_closed_for_redistribution(db_session):
    t1, _stu = _seed_scoring_fixture(db_session)
    assert is_rights_cleared("PUBLIC_OFFICIAL_KEY") is False
    assert is_rights_cleared("CLEARED") is True

    PYQProcessingEngine(db_session).ingest_jee_main_paper(
        paper_identifier=f"JM_RIGHTS_{uuid.uuid4().hex[:4]}",
        exam_year=2024,
        session_or_shift="Jan S1",
        paper_code="P1",
        rights_status="PUBLIC_OFFICIAL_KEY",
        questions_payload=[
            {
                "paper_question_number": 1,
                "topic_id": t1.id,
                "question_type": "SCQ",
                "question_text": "Official answer key alone does not clear question copyright.",
                "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                "official_answer": "A",
            }
        ],
    )
    q = db_session.query(Question).filter(Question.question_text.like("Official answer key alone%")).first()
    assert q is not None
    assert q.rights_status == "PUBLIC_OFFICIAL_KEY"
    assert q.quarantine_status == "REVIEW_REQUIRED"
    assert q.publish_permission != "APPROVED"
    assert is_question_publication_eligible(q) is False
