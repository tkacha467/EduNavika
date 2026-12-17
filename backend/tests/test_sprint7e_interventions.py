"""
Sprint 7E: Teacher Interventions, Assessment Assignments, Governance,
Evidence-Backed Completion, Transfer Isolation, and Research Consent Separation.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import uuid

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentResponse, CompetitiveAssessmentSession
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
from backend.app.services.learning_navigator_service import LearningNavigatorService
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


def test_sprint7e_interventions_governance_and_evidence(client, db_session):
    now_utc = datetime.now(timezone.utc)

    # Curriculum: std10 -> phy (approved topic + draft-only topic), chem (unassigned subject)
    std10 = Standard(grade_number=10, name="Std 10 S7E", is_active=True)
    db_session.add(std10)
    db_session.flush()
    phy = Subject(standard_id=std10.id, name="Physics", code=f"PHY-{uuid.uuid4().hex[:4]}", is_active=True)
    chem = Subject(standard_id=std10.id, name="Chemistry", code=f"CHM-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add_all([phy, chem])
    db_session.flush()

    ch_app = Chapter(subject_id=phy.id, chapter_number=1, title="Light", is_active=True)
    ch_draft = Chapter(subject_id=phy.id, chapter_number=2, title="Magnetism Draft", is_active=True)
    ch_chem = Chapter(subject_id=chem.id, chapter_number=1, title="Acids", is_active=True)
    db_session.add_all([ch_app, ch_draft, ch_chem])
    db_session.flush()

    top_app = Topic(chapter_id=ch_app.id, topic_order=1, title="Reflection", is_active=True)
    top_draft = Topic(chapter_id=ch_draft.id, topic_order=1, title="Draft Magnets", is_active=True)
    top_chem = Topic(chapter_id=ch_chem.id, topic_order=1, title="pH Scale", is_active=True)
    db_session.add_all([top_app, top_draft, top_chem])
    db_session.flush()

    q_app = MCQQuestion(
        topic_id=top_app.id,
        question_text="Angle of incidence equals angle of?",
        option_a="Reflection",
        option_b="Refraction",
        option_c="Dispersion",
        option_d="Diffraction",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.PUBLISHED,
    )
    q_draft = MCQQuestion(
        topic_id=top_draft.id,
        question_text="Draft unapproved question",
        option_a="A",
        option_b="B",
        option_c="C",
        option_d="D",
        correct_option=OptionKey.A,
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.DRAFT,
    )
    db_session.add_all([q_app, q_draft])
    db_session.flush()

    # Institutions
    inst_a = Institution(code=f"IA-{uuid.uuid4().hex[:4]}", name="Inst A", board="NCERT", is_active=True)
    inst_b = Institution(code=f"IB-{uuid.uuid4().hex[:4]}", name="Inst B", board="GSEB", is_active=True)
    db_session.add_all([inst_a, inst_b])
    db_session.flush()

    ay_a = AcademicYear(
        institution_id=inst_a.id, label="2026-27", starts_on=date(2026, 1, 1), ends_on=date(2027, 12, 31), is_current=True, is_active=True
    )
    ay_b = AcademicYear(
        institution_id=inst_b.id, label="2026-27", starts_on=date(2026, 1, 1), ends_on=date(2027, 12, 31), is_current=True, is_active=True
    )
    db_session.add_all([ay_a, ay_b])
    db_session.flush()

    sec_a = ClassSection(institution_id=inst_a.id, academic_year_id=ay_a.id, standard_id=std10.id, name="10-A", is_active=True)
    sec_b = ClassSection(institution_id=inst_b.id, academic_year_id=ay_b.id, standard_id=std10.id, name="10-B", is_active=True)
    db_session.add_all([sec_a, sec_b])
    db_session.flush()

    t1_u, t1_prof = _make_user(db_session, role=UserRole.TEACHER)
    t2_u, _ = _make_user(db_session, role=UserRole.TEACHER)  # unassigned teacher
    s1_u, s1_prof = _make_user(db_session, role=UserRole.STUDENT, standard_id=std10.id)
    s2_u, s2_prof = _make_user(db_session, role=UserRole.STUDENT, standard_id=std10.id)

    db_session.add_all([
        InstitutionMembership(institution_id=inst_a.id, user_id=t1_u.id, institutional_role="TEACHER", is_active=True),
        TeacherAssignment(institution_id=inst_a.id, teacher_id=t1_prof.id, section_id=sec_a.id, subject_id=phy.id, assignment_role="PRIMARY", is_active=True),
        StudentEnrollment(institution_id=inst_a.id, academic_year_id=ay_a.id, section_id=sec_a.id, student_id=s1_prof.id, roll_number="01", status="ACTIVE", enrolled_at=now_utc - timedelta(days=1)),
        StudentEnrollment(institution_id=inst_a.id, academic_year_id=ay_a.id, section_id=sec_a.id, student_id=s2_prof.id, roll_number="02", status="ACTIVE", enrolled_at=now_utc - timedelta(days=1)),
    ])
    db_session.commit()

    h_t1 = _auth_headers(db_session, t1_u)
    h_t2 = _auth_headers(db_session, t2_u)
    h_s1 = _auth_headers(db_session, s1_u)

    # 1. Pre-enrollment mistake must NOT leak into scoped LearningNavigatorService
    pre_sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=s1_prof.id,
        exam_code="GENERAL",
        mode="PRACTICE",
        started_at=now_utc - timedelta(days=10),
        expires_at=now_utc - timedelta(days=9),
        duration_seconds=900,
        status="SUBMITTED",
        question_snapshot=[{
            "question_id": q_app.id,
            "topic_id": top_app.id,
            "question_type": "SCQ",
            "question_text": "Q",
            "subject_name": "Physics",
            "chapter_id": ch_app.id,
            "chapter_title": "Light",
            "topic_title": "Reflection",
            "_correct_options": ["A"],
        }],
        submission_payload={"submitted_at": (now_utc - timedelta(days=10)).isoformat()},
    )
    db_session.add(pre_sess)
    db_session.flush()
    db_session.add(CompetitiveAssessmentResponse(session_id=pre_sess.id, question_id=q_app.id, question_order=1, selected_options=["B"], status="ANSWERED"))
    db_session.commit()

    scoped_nav = LearningNavigatorService(db_session).recommend_pathway(
        student_id=s1_prof.id,
        allowed_grade_numbers=[10],
        topic_id=top_app.id,
        since_dt=now_utc - timedelta(days=1),
        subject_id=phy.id,
    )
    assert scoped_nav["primary_action"]["action_type"] != "TARGETED_REMEDIATION"

    # 2. Unauthorized teacher / unassigned subject / draft content rejections
    unauth = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_a.id,
        "section_id": sec_a.id,
        "subject_id": phy.id,
        "intervention_kind": "TARGETED_PRACTICE",
        "assignment_scope": "INDIVIDUAL",
        "student_id": s1_prof.id,
        "topic_id": top_app.id,
        "reason": "Unauthorized attempt",
    }, headers=h_t2)
    assert unauth.status_code == 403

    unassigned_subj = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_a.id,
        "section_id": sec_a.id,
        "subject_id": chem.id,
        "intervention_kind": "TARGETED_PRACTICE",
        "assignment_scope": "INDIVIDUAL",
        "student_id": s1_prof.id,
        "topic_id": top_chem.id,
        "reason": "Wrong subject",
    }, headers=h_t1)
    assert unassigned_subj.status_code == 403

    draft_rej = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_a.id,
        "section_id": sec_a.id,
        "subject_id": phy.id,
        "intervention_kind": "TARGETED_PRACTICE",
        "assignment_scope": "INDIVIDUAL",
        "student_id": s1_prof.id,
        "topic_id": top_draft.id,
        "reason": "Draft content",
    }, headers=h_t1)
    assert draft_rej.status_code == 400

    # 3. Authorized individual intervention creation + duplicate prevention
    cr = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_a.id,
        "section_id": sec_a.id,
        "subject_id": phy.id,
        "intervention_kind": "TARGETED_PRACTICE",
        "assignment_scope": "INDIVIDUAL",
        "student_id": s1_prof.id,
        "topic_id": top_app.id,
        "reason": "Practice reflection laws",
    }, headers=h_t1)
    assert cr.status_code == 201
    act_id = cr.json()["interventions"][0]["id"]
    assert cr.json()["interventions"][0]["status"] == "ASSIGNED"
    assert cr.json()["interventions"][0]["research_consent_required"] is False

    dup = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_a.id,
        "section_id": sec_a.id,
        "subject_id": phy.id,
        "intervention_kind": "TARGETED_PRACTICE",
        "assignment_scope": "INDIVIDUAL",
        "student_id": s1_prof.id,
        "topic_id": top_app.id,
        "reason": "Duplicate attempt",
    }, headers=h_t1)
    assert dup.status_code == 409

    # 4. Student visibility (distinct in LearningNavigator & /student/interventions) + open + evidence-gated completion
    stu_list = client.get("/api/v1/student/interventions", headers=h_s1)
    assert stu_list.status_code == 200
    assert len(stu_list.json()) == 1
    assert stu_list.json()[0]["source"] == "TEACHER_ASSIGNED"

    opened = client.post(f"/api/v1/student/interventions/{act_id}/open", headers=h_s1)
    assert opened.status_code == 200
    assert opened.json()["status"] == "IN_PROGRESS"

    # Completion without learning evidence must fail (400)
    no_ev = client.post(f"/api/v1/student/interventions/{act_id}/complete", headers=h_s1)
    assert no_ev.status_code == 400

    # Record submitted assessment session after assignment creation -> completion succeeds
    post_sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=s1_prof.id,
        exam_code="GENERAL",
        mode="PRACTICE",
        started_at=now_utc + timedelta(seconds=1),
        expires_at=now_utc + timedelta(minutes=15),
        duration_seconds=900,
        status="SUBMITTED",
        question_snapshot=[{
            "question_id": q_app.id,
            "topic_id": top_app.id,
            "question_type": "SCQ",
            "question_text": "Q",
            "subject_name": "Physics",
            "chapter_id": ch_app.id,
            "chapter_title": "Light",
            "topic_title": "Reflection",
            "_correct_options": ["A"],
        }],
        submission_payload={"submitted_at": (now_utc + timedelta(seconds=5)).isoformat()},
    )
    db_session.add(post_sess)
    db_session.flush()
    db_session.add(CompetitiveAssessmentResponse(session_id=post_sess.id, question_id=q_app.id, question_order=1, selected_options=["A"], status="ANSWERED"))
    db_session.commit()

    comp = client.post(f"/api/v1/student/interventions/{act_id}/complete", headers=h_s1)
    assert comp.status_code == 200
    assert comp.json()["status"] == "COMPLETED"
    assert comp.json()["completion_evidence"]["type"] == "ASSESSMENT_SESSION_SUBMITTED"

    # 5. Classroom assignment + OVERDUE derived state + Cancel + Transfer isolation
    past_due = (now_utc - timedelta(days=1)).isoformat()
    cls_cr = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_a.id,
        "section_id": sec_a.id,
        "subject_id": phy.id,
        "intervention_kind": "REVISION_ASSIGNMENT",
        "assignment_scope": "CLASSROOM",
        "topic_id": top_app.id,
        "reason": "Classroom revision before test",
        "due_at": past_due,
    }, headers=h_t1)
    assert cls_cr.status_code == 201
    assert cls_cr.json()["created_count"] == 2
    assert cls_cr.json()["interventions"][0]["status"] == "OVERDUE"

    s1_rev_act_id = next(i["id"] for i in cls_cr.json()["interventions"] if i["student_id"] == s1_prof.id)
    s2_rev_act_id = next(i["id"] for i in cls_cr.json()["interventions"] if i["student_id"] == s2_prof.id)

    # Cancel s2's assignment
    canc = client.post(f"/api/v1/teacher/interventions/{s2_rev_act_id}/cancel", headers=h_t1)
    assert canc.status_code == 200
    assert canc.json()["status"] == "CANCELLED"

    # Transfer isolation: if s1 transfers out of inst_a (status='TRANSFERRED'), s1 can no longer open/see inst_a assignments
    enr_s1 = db_session.query(StudentEnrollment).filter(StudentEnrollment.student_id == s1_prof.id, StudentEnrollment.institution_id == inst_a.id).first()
    enr_s1.status = "TRANSFERRED"
    db_session.commit()

    assert client.post(f"/api/v1/student/interventions/{s1_rev_act_id}/open", headers=h_s1).status_code == 403
    assert client.get("/api/v1/student/interventions", headers=h_s1).json() == []

    # 6. Research consent separation: 0 research pseudonyms / longitudinal cycles created
    assert db_session.query(ResearchPseudonym).count() == 0
    assert db_session.query(LongitudinalCycle).count() == 0
