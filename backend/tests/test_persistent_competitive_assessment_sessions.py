"""Regression tests for database-backed timed competitive assessment sessions."""

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.models.competitive_models import (
    Examination,
    Question,
    QuestionOption,
    CompetitiveAssessmentSession,
)
from backend.app.models.curriculum_models import Standard, Subject, Chapter, Topic
from backend.app.services.competitive_assessment_service import (
    ACTIVE_ASSESSMENT_SESSIONS,
    CompetitiveAssessmentService,
)


def _seed_session_question(db_session):
    standard = Standard(id=str(uuid.uuid4()), grade_number=11, name="Std 11", is_active=True)
    subject = Subject(id=str(uuid.uuid4()), standard_id=standard.id, name="Physics", code="PHY", is_active=True)
    chapter = Chapter(id=str(uuid.uuid4()), subject_id=subject.id, chapter_number=1, title="Motion", is_active=True)
    topic = Topic(id=str(uuid.uuid4()), chapter_id=chapter.id, topic_order=1, title="Velocity", is_active=True)
    exam = Examination(code="JEE_MAIN", name="JEE Main", conducting_body="NTA", is_active=True)
    question = Question(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        question_type="SCQ",
        question_text="Which option is correct?",
        correct_answer_raw="A",
        answer_verification_status="VERIFIED",
        solution_text="Option A is the verified answer.",
        eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
        publish_permission="APPROVED",
        rights_status="CLEARED",
        evaluation_policy="SCQ_EXACT",
        scoring_policy_version="JEE_MAIN_2025_V1",
        quarantine_status="CLEAN",
        content_hash=uuid.uuid4().hex,
    )
    question.options = [
        QuestionOption(id=str(uuid.uuid4()), option_key="A", option_text="Correct", is_correct=True, sort_order=1),
        QuestionOption(id=str(uuid.uuid4()), option_key="B", option_text="Incorrect", is_correct=False, sort_order=2),
    ]
    db_session.add_all([standard, subject, chapter, topic, exam, question])
    db_session.commit()
    return chapter, question


def test_session_and_answers_survive_in_memory_cache_loss(db_session):
    chapter, question = _seed_session_question(db_session)
    service = CompetitiveAssessmentService(db_session)
    started = service.start_assessment_session(
        student_id="synthetic-student", exam_code="JEE_MAIN", chapter_id=chapter.id,
        duration_minutes=15, total_questions=1,
    )
    session_id = started["session_id"]
    service.save_response(session_id, question.id, selected_option="A", status="ANSWERED", time_spent_seconds=12)

    # Simulates a process restart or routing to another application worker.
    ACTIVE_ASSESSMENT_SESSIONS.clear()
    resumed = CompetitiveAssessmentService(db_session).get_session(session_id)
    payload = CompetitiveAssessmentService(db_session)._format_client_session(resumed)

    assert payload["responses"][question.id]["selected_option"] == "A"
    assert payload["responses"][question.id]["time_spent_seconds"] == 12
    assert "correct_answer" not in payload["questions"][0]
    assert "_correct_answer_raw" not in payload["questions"][0]


def test_submission_is_persistent_and_idempotent_after_restart(db_session):
    chapter, question = _seed_session_question(db_session)
    service = CompetitiveAssessmentService(db_session)
    started = service.start_assessment_session(
        student_id="synthetic-student", exam_code="JEE_MAIN", chapter_id=chapter.id,
        duration_minutes=15, total_questions=1,
    )
    service.save_response(started["session_id"], question.id, selected_option="A", status="ANSWERED")

    first = CompetitiveAssessmentService(db_session).submit_assessment(started["session_id"])
    ACTIVE_ASSESSMENT_SESSIONS.clear()
    second = CompetitiveAssessmentService(db_session).submit_assessment(started["session_id"])

    row = db_session.query(CompetitiveAssessmentSession).filter_by(id=started["session_id"]).one()
    assert first == second
    assert row.status == "SUBMITTED"
    assert first["total_score"] == 4.0
    assert first["correct_count"] == 1


def test_expired_session_is_auto_submitted_from_persisted_deadline(db_session):
    chapter, _ = _seed_session_question(db_session)
    service = CompetitiveAssessmentService(db_session)
    started = service.start_assessment_session(
        student_id="synthetic-student", exam_code="JEE_MAIN", chapter_id=chapter.id,
        duration_minutes=15, total_questions=1,
    )
    row = db_session.query(CompetitiveAssessmentSession).filter_by(id=started["session_id"]).one()
    row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=30)
    db_session.commit()

    report = CompetitiveAssessmentService(db_session).submit_assessment(started["session_id"], auto_expired=True)
    assert report["status"] == "EXPIRED"
    assert db_session.query(CompetitiveAssessmentSession).filter_by(id=started["session_id"]).one().status == "EXPIRED"
