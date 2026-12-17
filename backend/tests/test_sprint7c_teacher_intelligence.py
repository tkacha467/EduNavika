"""
Sprint 7C: Teacher Intelligence Service, Cohort Analytics, Security Isolation,
Transfer Privacy, and Concurrent Enrollment Protection Tests.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy.exc import IntegrityError

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, RevisionCompletionState, UserRole
from backend.app.models.adaptive_models import RevisionPlan
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import (
    CompetitiveAssessmentResponse,
    CompetitiveAssessmentSession,
)
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import (
    AcademicYear,
    ClassSection,
    Institution,
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)
from backend.app.models.longitudinal_models import LongitudinalCycle, ResearchPseudonym
from backend.tests.test_sprint1_batch2_batch5_exams import _auth_headers


def _make_user(db_session, *, role: UserRole, standard_id: str | None = None):
    u = User(
        id=str(uuid.uuid4()),
        name=f"{role.value}_{uuid.uuid4().hex[:5]}",
        email=f"{role.value}_{uuid.uuid4().hex[:6]}@example.com",
        hashed_password="x",
        role=role,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    prof = None
    if role == UserRole.STUDENT:
        prof = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=standard_id)
        db_session.add(prof)
        db_session.flush()
    elif role == UserRole.TEACHER:
        prof = TeacherProfile(id=str(uuid.uuid4()), user_id=u.id, employee_id=f"EMP-{uuid.uuid4().hex[:5]}")
        db_session.add(prof)
        db_session.flush()
    return u, prof


def test_teacher_intelligence_empty_unassessed_aggregation_and_isolation(client, db_session):
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
    db_session.add(std11)
    db_session.flush()

    phy = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code=f"PHY-{uuid.uuid4().hex[:4]}", is_active=True)
    chem = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Chemistry", code=f"CHM-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add_all([phy, chem])
    db_session.flush()

    ch_phy = Chapter(id=str(uuid.uuid4()), subject_id=phy.id, chapter_number=1, title="Kinematics", is_active=True)
    ch_chem = Chapter(id=str(uuid.uuid4()), subject_id=chem.id, chapter_number=1, title="Atomic Structure", is_active=True)
    db_session.add_all([ch_phy, ch_chem])
    db_session.flush()

    top_phy = Topic(id=str(uuid.uuid4()), chapter_id=ch_phy.id, topic_order=1, title="Projectile Motion", is_active=True)
    top_chem = Topic(id=str(uuid.uuid4()), chapter_id=ch_chem.id, topic_order=1, title="Bohr Model", is_active=True)
    db_session.add_all([top_phy, top_chem])
    db_session.flush()

    q1 = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=top_phy.id,
        question_text="Q1",
        option_a="A",
        option_b="B",
        option_c="C",
        option_d="D",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.MEDIUM,
        status=QuestionStatus.APPROVED,
    )
    q2 = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=top_phy.id,
        question_text="Q2",
        option_a="A",
        option_b="B",
        option_c="C",
        option_d="D",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.MEDIUM,
        status=QuestionStatus.APPROVED,
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    inst_a = Institution(code=f"IA_{uuid.uuid4().hex[:4]}", name="Inst A", board="NCERT", is_active=True)
    inst_b = Institution(code=f"IB_{uuid.uuid4().hex[:4]}", name="Inst B", board="GSEB", is_active=True)
    db_session.add_all([inst_a, inst_b])
    db_session.flush()

    ay_a = AcademicYear(
        institution_id=inst_a.id,
        label="2026-2027",
        starts_on=date(2026, 1, 1),
        ends_on=date(2027, 12, 31),
        is_current=True,
        is_active=True,
    )
    ay_b = AcademicYear(
        institution_id=inst_b.id,
        label="2026-2027",
        starts_on=date(2026, 1, 1),
        ends_on=date(2027, 12, 31),
        is_current=True,
        is_active=True,
    )
    db_session.add_all([ay_a, ay_b])
    db_session.flush()

    sec_a = ClassSection(institution_id=inst_a.id, academic_year_id=ay_a.id, standard_id=std11.id, name="11-A", is_active=True)
    sec_b = ClassSection(institution_id=inst_b.id, academic_year_id=ay_b.id, standard_id=std11.id, name="11-B", is_active=True)
    db_session.add_all([sec_a, sec_b])
    db_session.flush()

    inst_admin_u, _ = _make_user(db_session, role=UserRole.TEACHER)
    t_u, t_prof = _make_user(db_session, role=UserRole.TEACHER)
    s1_u, s1_prof = _make_user(db_session, role=UserRole.STUDENT, standard_id=std11.id)
    s2_u, s2_prof = _make_user(db_session, role=UserRole.STUDENT, standard_id=std11.id)

    db_session.add_all([
        InstitutionMembership(institution_id=inst_a.id, user_id=inst_admin_u.id, institutional_role="INSTITUTION_ADMIN", is_active=True),
        InstitutionMembership(institution_id=inst_a.id, user_id=t_u.id, institutional_role="TEACHER", is_active=True),
        TeacherAssignment(institution_id=inst_a.id, teacher_id=t_prof.id, section_id=sec_a.id, subject_id=phy.id, assignment_role="PRIMARY", is_active=True),
    ])
    db_session.commit()

    h_inst_admin = _auth_headers(db_session, inst_admin_u)
    h_teacher = _auth_headers(db_session, t_u)
    h_s1 = _auth_headers(db_session, s1_u)

    # Privilege escalation guard: INSTITUTION_ADMIN cannot grant INSTITUTION_ADMIN
    esc = client.post(
        f"/api/v1/institutional/institutions/{inst_a.id}/memberships",
        json={"user_id": t_u.id, "institutional_role": "INSTITUTION_ADMIN"},
        headers=h_inst_admin,
    )
    assert esc.status_code == 403

    # 1. Empty classroom
    cohorts = client.get("/api/v1/teacher/my-cohorts", headers=h_teacher)
    assert cohorts.status_code == 200
    assert len(cohorts.json()) == 1
    assert cohorts.json()[0]["active_enrolled_students"] == 0

    empty_an = client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/analytics?institution_id={inst_a.id}&subject_id={phy.id}",
        headers=h_teacher,
    ).json()
    assert empty_an["total_active_enrolled"] == 0
    assert empty_an["observed_accuracy_pct"] is None
    assert empty_an["assessment_participation_pct"] is None
    assert empty_an["evidence_sufficiency"] == "INSUFFICIENT_OBSERVED_EVIDENCE"
    assert empty_an["epistemic_contract"]["scientific_ml_predictions"]["model_status"] == "NOT_READY"

    # Subject-level & cross-institution isolation
    assert client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/analytics?institution_id={inst_a.id}&subject_id={chem.id}",
        headers=h_teacher,
    ).status_code == 403
    assert client.get(
        f"/api/v1/teacher/cohorts/{sec_b.id}/analytics?institution_id={inst_b.id}&subject_id={phy.id}",
        headers=h_teacher,
    ).status_code == 403
    assert client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/analytics?institution_id={inst_a.id}&subject_id={phy.id}",
        headers=h_s1,
    ).status_code == 403

    # 2. Enroll 2 unassessed students (enrolled_at = now - 1h)
    now_utc = datetime.now(timezone.utc)
    enr1 = StudentEnrollment(
        institution_id=inst_a.id,
        academic_year_id=ay_a.id,
        student_id=s1_prof.id,
        section_id=sec_a.id,
        roll_number="01",
        status="ACTIVE",
        enrolled_at=now_utc - timedelta(hours=1),
    )
    enr2 = StudentEnrollment(
        institution_id=inst_a.id,
        academic_year_id=ay_a.id,
        student_id=s2_prof.id,
        section_id=sec_a.id,
        roll_number="02",
        status="ACTIVE",
        enrolled_at=now_utc - timedelta(hours=1),
    )
    db_session.add_all([enr1, enr2])
    db_session.commit()

    unassessed_an = client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/analytics?institution_id={inst_a.id}&subject_id={phy.id}",
        headers=h_teacher,
    ).json()
    assert unassessed_an["total_active_enrolled"] == 2
    assert unassessed_an["assessed_students"] == 0
    assert unassessed_an["unassessed_students"] == 2
    assert unassessed_an["observed_accuracy_pct"] is None
    assert unassessed_an["assessment_participation_pct"] == 0.0

    # 3. Pre-enrollment historical attempt (submitted_at < enrolled_at) must be excluded (transfer privacy!)
    pre_sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=s1_prof.id,
        exam_code="GENERAL",
        mode="PRACTICE",
        started_at=now_utc - timedelta(days=5),
        expires_at=now_utc - timedelta(days=5) + timedelta(minutes=15),
        duration_seconds=900,
        status="SUBMITTED",
        question_snapshot=[{"question_id": q1.id, "topic_id": top_phy.id, "question_type": "SCQ", "question_text": "Q1", "subject_name": "Physics", "chapter_id": ch_phy.id, "chapter_title": "Kinematics", "topic_title": "Projectile Motion", "_correct_options": ["A"]}],
        submission_payload={"submitted_at": (now_utc - timedelta(days=5)).isoformat()},
    )
    db_session.add(pre_sess)
    db_session.flush()
    db_session.add(
        CompetitiveAssessmentResponse(
            session_id=pre_sess.id,
            question_id=q1.id,
            question_order=1,
            selected_options=["B"],
            status="ANSWERED",
        )
    )
    db_session.commit()

    still_unassessed = client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/analytics?institution_id={inst_a.id}&subject_id={phy.id}",
        headers=h_teacher,
    ).json()
    assert still_unassessed["total_attempts"] == 0

    # 4. In-window submitted attempt for s1 (1 correct, 1 incorrect -> 50.0% accuracy, 50.0% participation)
    sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=s1_prof.id,
        exam_code="GENERAL",
        mode="PRACTICE",
        started_at=now_utc - timedelta(minutes=10),
        expires_at=now_utc + timedelta(minutes=5),
        duration_seconds=900,
        status="SUBMITTED",
        question_snapshot=[
            {"question_id": q1.id, "topic_id": top_phy.id, "question_type": "SCQ", "question_text": "Q1", "subject_name": "Physics", "chapter_id": ch_phy.id, "chapter_title": "Kinematics", "topic_title": "Projectile Motion", "_correct_options": ["A"]},
            {"question_id": q2.id, "topic_id": top_phy.id, "question_type": "SCQ", "question_text": "Q2", "subject_name": "Physics", "chapter_id": ch_phy.id, "chapter_title": "Kinematics", "topic_title": "Projectile Motion", "_correct_options": ["A"]},
        ],
        submission_payload={"submitted_at": (now_utc - timedelta(minutes=1)).isoformat()},
    )
    db_session.add(sess)
    db_session.flush()
    db_session.add_all([
        CompetitiveAssessmentResponse(session_id=sess.id, question_id=q1.id, question_order=1, selected_options=["A"], status="ANSWERED"),
        CompetitiveAssessmentResponse(session_id=sess.id, question_id=q2.id, question_order=2, selected_options=["B"], status="ANSWERED"),
        RevisionPlan(
            student_id=s1_prof.id,
            topic_id=top_phy.id,
            recommended_revision_at=now_utc - timedelta(minutes=5),
            completion_state=RevisionCompletionState.PENDING,
            reason="Due recall check",
        ),
    ])
    db_session.commit()

    live_an = client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/analytics?institution_id={inst_a.id}&subject_id={phy.id}",
        headers=h_teacher,
    ).json()
    assert live_an["assessed_students"] == 1
    assert live_an["total_attempts"] == 2
    assert live_an["observed_accuracy_pct"] == 50.0
    assert live_an["assessment_participation_pct"] == 50.0
    assert live_an["unresolved_mistake_count"] == 1
    assert live_an["revision_summary"]["due_count"] == 1
    assert len(live_an["common_misconceptions"]) == 1

    # Paginated students & student intelligence drill-down
    page = client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/students?institution_id={inst_a.id}&subject_id={phy.id}&limit=1&offset=0",
        headers=h_teacher,
    ).json()
    assert page["total_count"] == 2
    assert len(page["students"]) == 1
    assert page["students"][0]["observed_accuracy_pct"] == 50.0

    intel = client.get(
        f"/api/v1/teacher/cohorts/{sec_a.id}/students/{s1_prof.id}/intelligence?institution_id={inst_a.id}&subject_id={phy.id}",
        headers=h_teacher,
    ).json()
    assert intel["observed_evidence"]["observed_accuracy_pct"] == 50.0
    assert intel["scientific_ml_predictions"]["model_status"] == "NOT_READY"
    assert "pseudonym" not in str(intel).lower()
    assert db_session.query(LongitudinalCycle).count() == 0
    assert db_session.query(ResearchPseudonym).count() == 0

    # 5. Concurrent duplicate active enrollment protection at DB level
    sec_a2 = ClassSection(institution_id=inst_a.id, academic_year_id=ay_a.id, standard_id=std11.id, name="11-A2", is_active=True)
    db_session.add(sec_a2)
    db_session.flush()
    db_session.add(
        StudentEnrollment(
            institution_id=inst_a.id,
            academic_year_id=ay_a.id,
            student_id=s1_prof.id,
            section_id=sec_a2.id,
            status="ACTIVE",
        )
    )
    try:
        db_session.flush()
        assert False, "Expected IntegrityError on concurrent duplicate ACTIVE enrollment in same academic year"
    except IntegrityError:
        db_session.rollback()
