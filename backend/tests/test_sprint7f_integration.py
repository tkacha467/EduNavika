"""
Sprint 7F: Final Institutional Integration, Intervention Integrity,
Privacy Isolation, and Alembic Upgrade/Downgrade/Re-Upgrade Validation.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import os
import sqlite3
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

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
from backend.tests.test_sprint1_batch2_batch5_exams import _auth_headers

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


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


def test_sprint7f_migration_upgrade_downgrade_reupgrade_and_parity(tmp_path, monkeypatch):
    db_path = tmp_path / "sprint7f_mig.db"
    url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr("backend.app.core.config.settings.DATABASE_URL", url)
    cfg = Config(os.path.join(ROOT, "backend", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)

    # 1. Upgrade to pre-Sprint 7 head (h4c5d6e7f8a9) and seed legacy user
    command.upgrade(cfg, "h4c5d6e7f8a9")
    conn = sqlite3.connect(db_path)
    uid = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO users (id, email, name, hashed_password, role, is_active, token_version, created_at, updated_at) "
        "VALUES (?, 'legacy@example.com', 'Legacy User', 'x', 'TEACHER', 1, 0, '2026-01-01', '2026-01-01')",
        (uid,),
    )
    conn.commit()
    conn.close()

    # 2. Upgrade through i5d6e7f8a9b0 -> j6e7f8a9b0c1
    command.upgrade(cfg, "i5d6e7f8a9b0")
    command.upgrade(cfg, "j6e7f8a9b0c1")

    eng = create_engine(f"sqlite:///{db_path}")
    insp = inspect(eng)
    tables = set(insp.get_table_names())
    for tbl in (
        "institutions",
        "academic_years",
        "class_sections",
        "teacher_assignments",
        "student_enrollments",
        "institution_memberships",
        "teacher_actions",
    ):
        assert tbl in tables
    ta_cols = {c["name"] for c in insp.get_columns("teacher_actions")}
    for col in ("institution_id", "section_id", "subject_id", "intervention_kind", "status", "classroom_batch_id", "completion_evidence"):
        assert col in ta_cols
    ta_idx = {i["name"] for i in insp.get_indexes("teacher_actions")}
    assert "uq_teacher_actions_active_intervention" in ta_idx
    eng.dispose()

    # 3. Downgrade j6e7f8a9b0c1 -> i5d6e7f8a9b0 -> h4c5d6e7f8a9 and re-upgrade
    command.downgrade(cfg, "i5d6e7f8a9b0")
    command.downgrade(cfg, "h4c5d6e7f8a9")
    command.upgrade(cfg, "j6e7f8a9b0c1")

    conn2 = sqlite3.connect(db_path)
    row = conn2.execute("SELECT email FROM users WHERE id = ?", (uid,)).fetchone()
    assert row is not None and row[0] == "legacy@example.com"
    conn2.close()


def test_sprint7f_full_workflow_integrity_and_privacy(client, db_session):
    now_utc = datetime.now(timezone.utc)

    std10 = Standard(grade_number=10, name="Std 10 S7F", is_active=True)
    db_session.add(std10)
    db_session.flush()
    phy = Subject(standard_id=std10.id, name="Physics", code=f"PHY-7F-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(phy)
    db_session.flush()
    ch1 = Chapter(subject_id=phy.id, chapter_number=1, title="Optics", is_active=True)
    ch2 = Chapter(subject_id=phy.id, chapter_number=2, title="Waves", is_active=True)
    db_session.add_all([ch1, ch2])
    db_session.flush()
    top1 = Topic(chapter_id=ch1.id, topic_order=1, title="Refraction", is_active=True)
    top2 = Topic(chapter_id=ch2.id, topic_order=1, title="Sound Waves", is_active=True)
    db_session.add_all([top1, top2])
    db_session.flush()

    q1 = MCQQuestion(
        topic_id=top1.id, question_text="Snell's law?", option_a="n1 sin i = n2 sin r", option_b="V=IR", option_c="F=ma", option_d="E=mc2",
        correct_option=OptionKey.A, difficulty=QuestionDifficulty.EASY, status=QuestionStatus.PUBLISHED,
    )
    q2 = MCQQuestion(
        topic_id=top2.id, question_text="Sound wave type?", option_a="Longitudinal", option_b="Transverse", option_c="EM", option_d="Matter",
        correct_option=OptionKey.A, difficulty=QuestionDifficulty.EASY, status=QuestionStatus.PUBLISHED,
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    admin_u, _ = _make_user(db_session, role=UserRole.ADMIN)
    t_u, t_prof = _make_user(db_session, role=UserRole.TEACHER)
    s1_u, s1_prof = _make_user(db_session, role=UserRole.STUDENT, standard_id=std10.id)
    s2_u, s2_prof = _make_user(db_session, role=UserRole.STUDENT, standard_id=std10.id)
    db_session.commit()

    h_admin = _auth_headers(db_session, admin_u)
    h_t = _auth_headers(db_session, t_u)
    h_s1 = _auth_headers(db_session, s1_u)

    # 1. Institutional hierarchy creation via APIs
    inst_res = client.post("/api/v1/institutional/institutions", json={"code": f"I7F-{uuid.uuid4().hex[:4]}", "name": "Sprint 7F Academy", "board": "NCERT"}, headers=h_admin)
    assert inst_res.status_code == 201
    inst_id = inst_res.json()["id"]

    ay_res = client.post(f"/api/v1/institutional/institutions/{inst_id}/academic-years", json={"label": "2026-27", "starts_on": "2026-01-01", "ends_on": "2027-12-31", "is_current": True}, headers=h_admin)
    assert ay_res.status_code == 201
    ay_id = ay_res.json()["id"]

    sec_res = client.post(f"/api/v1/institutional/institutions/{inst_id}/sections", json={"academic_year_id": ay_id, "standard_id": std10.id, "name": "10-A"}, headers=h_admin)
    assert sec_res.status_code == 201
    sec_id = sec_res.json()["id"]

    assert client.post(f"/api/v1/institutional/institutions/{inst_id}/memberships", json={"user_id": t_u.id, "institutional_role": "TEACHER"}, headers=h_admin).status_code == 201
    assert client.post(f"/api/v1/institutional/institutions/{inst_id}/assignments", json={"teacher_id": t_prof.id, "section_id": sec_id, "subject_id": phy.id, "assignment_role": "PRIMARY"}, headers=h_admin).status_code == 201
    assert client.post(f"/api/v1/institutional/institutions/{inst_id}/enrollments", json={"academic_year_id": ay_id, "section_id": sec_id, "student_id": s1_prof.id, "roll_number": "R-01"}, headers=h_admin).status_code == 201
    assert client.post(f"/api/v1/institutional/institutions/{inst_id}/enrollments", json={"academic_year_id": ay_id, "section_id": sec_id, "student_id": s2_prof.id, "roll_number": "R-02"}, headers=h_admin).status_code == 201

    # 2. Teacher analytics check (unassessed -> null, NOT_READY)
    an = client.get(f"/api/v1/teacher/cohorts/{sec_id}/analytics?institution_id={inst_id}&subject_id={phy.id}", headers=h_t)
    assert an.status_code == 200
    assert an.json()["observed_accuracy_pct"] is None
    assert an.json()["epistemic_contract"]["scientific_ml_predictions"]["model_status"] == "NOT_READY"

    # 3. Assign classroom intervention on top1 (Optics -> Refraction)
    cr = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_id, "section_id": sec_id, "subject_id": phy.id,
        "intervention_kind": "TARGETED_PRACTICE", "assignment_scope": "CLASSROOM",
        "topic_id": top1.id, "reason": "Optics refraction baseline",
    }, headers=h_t)
    assert cr.status_code == 201
    assert cr.json()["created_count"] == 2
    batch_id = cr.json()["classroom_batch_id"]
    assert batch_id is not None
    assert all(i["classroom_batch_id"] == batch_id for i in cr.json()["interventions"])
    s1_act_id = next(i["id"] for i in cr.json()["interventions"] if i["student_id"] == s1_prof.id)
    s2_act_id = next(i["id"] for i in cr.json()["interventions"] if i["student_id"] == s2_prof.id)

    # 4. Unrelated topic submission (top2) MUST NOT complete top1 assignment
    unrel_sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()), student_id=s1_prof.id, exam_code="GENERAL", mode="PRACTICE",
        started_at=now_utc + timedelta(seconds=1), expires_at=now_utc + timedelta(minutes=10), duration_seconds=600,
        status="SUBMITTED",
        question_snapshot=[{"question_id": q2.id, "topic_id": top2.id, "chapter_id": ch2.id, "_correct_options": ["A"]}],
        submission_payload={"submitted_at": (now_utc + timedelta(seconds=2)).isoformat()},
    )
    db_session.add(unrel_sess)
    db_session.flush()
    db_session.add(CompetitiveAssessmentResponse(session_id=unrel_sess.id, question_id=q2.id, question_order=1, selected_options=["A"], status="ANSWERED"))
    db_session.commit()

    assert client.post(f"/api/v1/student/interventions/{s1_act_id}/complete", headers=h_s1).status_code == 400

    # 5. Matching topic submission (top1) completes s1 assignment + idempotent re-complete
    rel_sess = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()), student_id=s1_prof.id, exam_code="GENERAL", mode="PRACTICE",
        started_at=now_utc + timedelta(seconds=3), expires_at=now_utc + timedelta(minutes=10), duration_seconds=600,
        status="SUBMITTED",
        question_snapshot=[{"question_id": q1.id, "topic_id": top1.id, "chapter_id": ch1.id, "_correct_options": ["A"]}],
        submission_payload={"submitted_at": (now_utc + timedelta(seconds=4)).isoformat()},
    )
    db_session.add(rel_sess)
    db_session.flush()
    db_session.add(CompetitiveAssessmentResponse(session_id=rel_sess.id, question_id=q1.id, question_order=1, selected_options=["A"], status="ANSWERED"))
    db_session.commit()

    c1 = client.post(f"/api/v1/student/interventions/{s1_act_id}/complete", headers=h_s1)
    assert c1.status_code == 200 and c1.json()["status"] == "COMPLETED"
    c2 = client.post(f"/api/v1/student/interventions/{s1_act_id}/complete", headers=h_s1)
    assert c2.status_code == 200 and c2.json()["status"] == "COMPLETED"

    # Cannot cancel COMPLETED; cancelling s2 is idempotent
    assert client.post(f"/api/v1/teacher/interventions/{s1_act_id}/cancel", headers=h_t).status_code == 400
    k1 = client.post(f"/api/v1/teacher/interventions/{s2_act_id}/cancel", headers=h_t)
    assert k1.status_code == 200 and k1.json()["status"] == "CANCELLED"
    k2 = client.post(f"/api/v1/teacher/interventions/{s2_act_id}/cancel", headers=h_t)
    assert k2.status_code == 200 and k2.json()["status"] == "CANCELLED"

    # 6. Subsequently drafted content cannot be opened
    cr2 = client.post("/api/v1/teacher/interventions", json={
        "institution_id": inst_id, "section_id": sec_id, "subject_id": phy.id,
        "intervention_kind": "MISTAKE_REMEDIATION", "assignment_scope": "INDIVIDUAL",
        "student_id": s1_prof.id, "topic_id": top1.id, "reason": "Follow-up",
    }, headers=h_t)
    assert cr2.status_code == 201
    act_demote_id = cr2.json()["interventions"][0]["id"]
    q1.status = QuestionStatus.DRAFT
    db_session.commit()
    assert client.post(f"/api/v1/student/interventions/{act_demote_id}/open", headers=h_s1).status_code == 400

    # 7. Revoked teacher cannot modify or create assignments
    assign = db_session.query(TeacherAssignment).filter(TeacherAssignment.teacher_id == t_prof.id).first()
    assign.is_active = False
    db_session.commit()
    assert client.post(f"/api/v1/teacher/interventions/{act_demote_id}/cancel", headers=h_t).status_code == 403

    # 8. Research consent separation
    assert db_session.query(ResearchPseudonym).count() == 0
    assert db_session.query(LongitudinalCycle).count() == 0
