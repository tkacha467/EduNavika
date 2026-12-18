"""
Sprint 9E: Unified Learning Intelligence, Personalized Study Planner,
Rescheduling, Account Isolation, Insufficient Evidence, and Integrity Labels Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token
from backend.app.domain.enums import (
    ContentType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    RevisionCompletionState,
    TeacherActionType,
    UserRole,
)
from backend.app.main import app
from backend.app.models.adaptive_models import RevisionPlan, TeacherAction
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.auth_models import AuthSession
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.institutional_models import (
    AcademicYear,
    ClassSection,
    Institution,
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)
from backend.app.services.learning_navigator_service import LearningNavigatorService


def _auth_headers(db_session, user: User) -> dict[str, str]:
    sid = str(uuid.uuid4())
    db_session.add(
        AuthSession(
            id=sid,
            user_id=user.id,
            token_digest=f"dig-{sid}",
            family_id=sid,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
    )
    db_session.flush()
    tok = create_access_token(user.id, session_id=sid, token_version=user.token_version)
    return {"Authorization": f"Bearer {tok}"}


def test_sprint9e_unified_navigator_study_planner_reschedule_and_isolation(db_session):
    std = Standard(grade_number=10, name="Std 10 9E", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-9E-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Light", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Reflection", is_active=True)
    db_session.add(top)
    db_session.flush()

    u_a = User(id=str(uuid.uuid4()), name="Stu A", email=f"stua_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    u_b = User(id=str(uuid.uuid4()), name="Stu B", email=f"stub_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    u_t = User(id=str(uuid.uuid4()), name="Tea 9E", email=f"tea_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.TEACHER, is_active=True)
    db_session.add_all([u_a, u_b, u_t])
    db_session.flush()
    sp_a = StudentProfile(id=str(uuid.uuid4()), user_id=u_a.id, standard_id=std.id)
    sp_b = StudentProfile(id=str(uuid.uuid4()), user_id=u_b.id, standard_id=std.id)
    tp = TeacherProfile(id=str(uuid.uuid4()), user_id=u_t.id, employee_id=f"E9E-{uuid.uuid4().hex[:4]}")
    db_session.add_all([sp_a, sp_b, tp])
    db_session.flush()

    svc = LearningNavigatorService(db_session)

    # 1. Unavailable content -> INSUFFICIENT_CONTENT
    nav_empty = svc.recommend_pathway(student_id=sp_a.id, allowed_grade_numbers=[10], chapter_id=ch.id)
    assert nav_empty["primary_action"]["action_type"] == "INSUFFICIENT_CONTENT"
    assert nav_empty["primary_action"]["estimated_workload_minutes"] == 0

    # Seed approved content & question -> new student gets INSUFFICIENT_EVIDENCE (never classified weak!)
    db_session.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=top.id,
            content_type=ContentType.TEXT,
            title="Laws of Reflection",
            content_text="Angle of incidence equals angle of reflection.",
            content_metadata={"academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}}},
        )
    )
    db_session.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=top.id,
            question_text="9E Q1: Angle of incidence 30 deg -> reflection?",
            option_a="30 deg",
            option_b="60 deg",
            option_c="90 deg",
            option_d="15 deg",
            correct_option=OptionKey.A,
            explanation="i = r.",
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.APPROVED,
            language="en",
            formal_assessment_eligible=True,
        )
    )
    db_session.flush()
    nav_new = svc.recommend_pathway(student_id=sp_a.id, allowed_grade_numbers=[10])
    assert nav_new["primary_action"]["action_type"] == "INSUFFICIENT_EVIDENCE"
    assert nav_new["intelligence_layers"]["scientific_ml_predictions"] == "NOT_READY"

    # 2. Add due RevisionPlan + active TeacherAction intervention -> prioritized & integrated in study planner
    now = datetime.now(timezone.utc)
    rev_a = RevisionPlan(
        id=str(uuid.uuid4()),
        student_id=sp_a.id,
        topic_id=top.id,
        recommended_revision_at=now - timedelta(hours=2),
        completion_state=RevisionCompletionState.PENDING,
    )
    db_session.add(rev_a)
    inst = Institution(code=f"I9E_{uuid.uuid4().hex[:4]}", name="9E School", board="NCERT", is_active=True)
    db_session.add(inst)
    db_session.flush()
    ay = AcademicYear(institution_id=inst.id, label="2026-27", starts_on=now.date(), ends_on=(now + timedelta(days=365)).date(), is_current=True, is_active=True)
    db_session.add(ay)
    db_session.flush()
    sec = ClassSection(institution_id=inst.id, academic_year_id=ay.id, standard_id=std.id, name="10-A", is_active=True)
    db_session.add(sec)
    db_session.flush()
    db_session.add(InstitutionMembership(institution_id=inst.id, user_id=u_t.id, institutional_role="TEACHER", is_active=True))
    db_session.add(TeacherAssignment(institution_id=inst.id, section_id=sec.id, teacher_id=tp.id, subject_id=subj.id, is_active=True))
    db_session.add(StudentEnrollment(institution_id=inst.id, academic_year_id=ay.id, section_id=sec.id, student_id=sp_a.id, status="ACTIVE"))
    db_session.add(
        TeacherAction(
            id=str(uuid.uuid4()),
            teacher_id=tp.id,
            student_id=sp_a.id,
            institution_id=inst.id,
            section_id=sec.id,
            subject_id=subj.id,
            topic_id=top.id,
            action_type=TeacherActionType.ASSIGN_PRACTICE,
            intervention_kind="TARGETED_PRACTICE",
            note="Teacher Reflection Drill",
            status="ASSIGNED",
        )
    )
    h_a = _auth_headers(db_session, u_a)
    h_b = _auth_headers(db_session, u_b)
    db_session.commit()

    client = TestClient(app)
    plan_res = client.get("/api/v1/exams/study-planner?daily_minutes=60&horizon_days=7", headers=h_a)
    assert plan_res.status_code == 200
    pdata = plan_res.json()
    assert pdata["daily_budget_minutes"] == 60
    assert pdata["punitive_streaks_enabled"] is False
    assert pdata["fabricated_productivity_scores"] is False
    assert pdata["intelligence_layers"]["scientific_ml_predictions"] == "NOT_READY"
    assert any(t["kind"] == "TEACHER_ASSIGNED" for t in pdata["today_plan"]["tasks"])
    assert any(t["kind"] == "REVISION" for t in pdata["today_plan"]["tasks"])

    # 3. Cross-account isolation: Student B cannot reschedule Student A's RevisionPlan
    res_b = client.post(
        "/api/v1/exams/study-planner/reschedule",
        json={"revision_plan_id": rev_a.id, "target_date": (now + timedelta(days=3)).date().isoformat()},
        headers=h_b,
    )
    assert res_b.status_code == 404

    # Student A reschedules own RevisionPlan
    target_day = (now + timedelta(days=3)).date().isoformat()
    res_a = client.post(
        "/api/v1/exams/study-planner/reschedule",
        json={"revision_plan_id": rev_a.id, "target_date": target_day},
        headers=h_a,
    )
    assert res_a.status_code == 200
    assert res_a.json()["scheduled_date"] == target_day
