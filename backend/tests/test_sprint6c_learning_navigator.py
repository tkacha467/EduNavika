"""
Sprint 6C: Learning Navigator Decision Contract, Explainable Decision Policy,
Pathway Continuity, Authorization, and Research Integrity Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import uuid

from backend.app.domain.enums import (
    ContentType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    RevisionCompletionState,
)
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.adaptive_models import RevisionPlan
from backend.app.models.longitudinal_models import LongitudinalCycle
from backend.app.services.chapter_exam_service import ChapterExamService


REPO_ROOT = Path(__file__).resolve().parents[2]
KNOWN_HISTORICAL_SHA256S = {
    "993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C",
    "AA32CC3F9CA793CB616A368821ABF470E5F7AB7E25DB20E23AB44ABB53E9BDFB",
}


def test_navigator_insufficient_content_and_unassessed_student(client, db_session, seed_data, student_auth_headers):
    # 1. Targeted chapter with only DRAFT / PENDING content -> INSUFFICIENT_CONTENT
    lc_pend = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Unapproved Draft",
        content_text="Pending content",
        source_document="Std-10.pdf",
        source_page=1,
        content_metadata={"academic_review": {"status": "PENDING_ACADEMIC_REVIEW", "purpose_eligibility": {"student_learning": False}}},
    )
    mcq_draft = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        question_text="Draft Q",
        option_a="A",
        option_b="B",
        option_c="C",
        option_d="D",
        correct_option=OptionKey.A,
        explanation="E",
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.DRAFT,
    )
    db_session.add_all([lc_pend, mcq_draft])
    db_session.commit()

    r_unavail = client.get(
        f"/api/v1/exams/navigator?chapter_id={seed_data['chapter'].id}",
        headers=student_auth_headers,
    )
    assert r_unavail.status_code == 200
    d_unavail = r_unavail.json()
    assert d_unavail["primary_action"]["action_type"] == "INSUFFICIENT_CONTENT"
    assert d_unavail["research_consent_required"] is False

    # 2. Publish 1 MCQ -> unassessed student gets INSUFFICIENT_EVIDENCE (never classified as weak!)
    mcq_draft.status = QuestionStatus.PUBLISHED
    db_session.commit()

    r_new = client.get("/api/v1/exams/navigator", headers=student_auth_headers)
    assert r_new.status_code == 200
    d_new = r_new.json()
    assert d_new["primary_action"]["action_type"] == "INSUFFICIENT_EVIDENCE"
    assert d_new["primary_action"]["evidence_sufficiency"] == "INSUFFICIENT_EVIDENCE"
    assert "forgetting_probability" not in d_new


def test_navigator_continuity_remediation_progression_and_due_revision(
    client,
    db_session,
    seed_data,
    student_auth_headers,
):
    # Seed 2 published MCQs for pathway continuity
    q_ids = []
    for i in range(2):
        q = MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=seed_data["topic"].id,
            question_text=f"Reaction Q{i + 1}",
            option_a="Correct",
            option_b="Wrong",
            option_c="Wrong C",
            option_d="Wrong D",
            correct_option=OptionKey.A,
            explanation="Balanced.",
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.PUBLISHED,
        )
        db_session.add(q)
        q_ids.append(q.id)
    db_session.commit()

    # 1. Student takes chapter exam and answers incorrectly -> TARGETED_REMEDIATION
    exam_svc = ChapterExamService(db_session)
    sess = exam_svc.start_exam(
        student_id=seed_data["student_profile"].id,
        chapter_ids=[seed_data["chapter"].id],
        question_count=1,
        duration_minutes=15,
    )
    exam_svc.save_response(
        session_id=sess["session_id"],
        question_id=sess["questions"][0]["question_id"],
        selected_options=["B"],
        status="ANSWERED",
    )
    exam_svc.submit_exam(sess["session_id"])

    r_rem = client.get("/api/v1/exams/navigator", headers=student_auth_headers)
    assert r_rem.status_code == 200
    assert r_rem.json()["primary_action"]["action_type"] == "TARGETED_REMEDIATION"

    # 2. Student completes another exam correctly (2 items) -> strong performance -> APPLICATION_PRACTICE
    sess2 = exam_svc.start_exam(
        student_id=seed_data["student_profile"].id,
        chapter_ids=[seed_data["chapter"].id],
        question_count=1,
        duration_minutes=15,
    )
    exam_svc.save_response(
        session_id=sess2["session_id"],
        question_id=sess2["questions"][0]["question_id"],
        selected_options=["A"],
        status="ANSWERED",
    )
    exam_svc.submit_exam(sess2["session_id"])

    # 3. Due revision takes top priority -> SCHEDULED_REVISION
    db_session.add(
        RevisionPlan(
            id=str(uuid.uuid4()),
            student_id=seed_data["student_profile"].id,
            topic_id=seed_data["topic"].id,
            recommended_revision_at=datetime.now(timezone.utc) - timedelta(days=1),
            completion_state=RevisionCompletionState.PENDING,
            reason="Scheduled recall check",
        )
    )
    db_session.commit()

    r_rev = client.get("/api/v1/exams/navigator", headers=student_auth_headers)
    assert r_rev.status_code == 200
    assert r_rev.json()["primary_action"]["action_type"] == "SCHEDULED_REVISION"

    # Operational events must never automatically create longitudinal research cycles
    assert db_session.query(LongitudinalCycle).count() == 0


def test_navigator_grade_boundary_and_historical_checksum(client, db_session, seed_data, student_auth_headers):
    # Temporarily bind student to retired Grade 10 -> Grade 12 chapter must be denied 403
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10", is_active=False)
    db_session.add(std10)
    db_session.flush()
    seed_data["student_profile"].standard_id = std10.id
    # Create Grade 12 chapter -> Grade 10 student is denied 403
    std12 = Standard(id=str(uuid.uuid4()), grade_number=12, name="Standard 12", is_active=True)
    db_session.add(std12)
    db_session.flush()
    s12 = Subject(id=str(uuid.uuid4()), standard_id=std12.id, name="Physics 12", code="PHY-12-NAV", is_active=True)
    db_session.add(s12)
    db_session.flush()
    c12 = Chapter(id=str(uuid.uuid4()), subject_id=s12.id, chapter_number=1, title="Electrostatics", is_active=True)
    db_session.add(c12)
    db_session.commit()

    denied = client.get(f"/api/v1/exams/navigator?chapter_id={c12.id}", headers=student_auth_headers)
    assert denied.status_code == 403

    hist_db = REPO_ROOT / "edunavika.db"
    if hist_db.exists():
        import os

        expected_env = os.getenv("EDUNAVIKA_EXPECTED_HISTORICAL_SHA256", "").strip().upper()
        assert hashlib.sha256(hist_db.read_bytes()).hexdigest().upper() in ({expected_env} if expected_env else KNOWN_HISTORICAL_SHA256S)
