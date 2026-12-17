"""
Sprint 7B: Institutional Foundation, Migration i5d6e7f8a9b0,
Tenant & Cohort Authorization, and Privacy Boundary Tests.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from backend.app.domain.enums import TeacherActionType, UserRole
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import (
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)
from backend.app.models.longitudinal_models import LongitudinalCycle, ResearchPseudonym
from backend.tests.test_sprint1_batch2_batch5_exams import _auth_headers

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_TABLES = {
    "institutions",
    "academic_years",
    "class_sections",
    "teacher_assignments",
    "student_enrollments",
    "institution_memberships",
}


def test_alembic_upgrade_and_downgrade_i5d6e7f8a9b0(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "mig_7b.db"
    url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr("backend.app.core.config.settings.DATABASE_URL", url)
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)

    command.upgrade(cfg, "h4c5d6e7f8a9")
    eng = create_engine(f"sqlite:///{db_path}")
    assert EXPECTED_TABLES.isdisjoint(set(inspect(eng).get_table_names()))
    eng.dispose()

    command.upgrade(cfg, "i5d6e7f8a9b0")
    eng2 = create_engine(f"sqlite:///{db_path}")
    assert EXPECTED_TABLES.issubset(set(inspect(eng2).get_table_names()))
    eng2.dispose()

    command.downgrade(cfg, "h4c5d6e7f8a9")
    eng3 = create_engine(f"sqlite:///{db_path}")
    assert EXPECTED_TABLES.isdisjoint(set(inspect(eng3).get_table_names()))
    eng3.dispose()


def _create_user_with_profile(db_session, *, role: UserRole, standard_id: str | None = None):
    u = User(
        id=str(uuid.uuid4()),
        name=f"{role.value}_{uuid.uuid4().hex[:6]}",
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


def test_institutional_hierarchy_isolation_transfers_and_privacy(client, db_session):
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

    admin_user, _ = _create_user_with_profile(db_session, role=UserRole.ADMIN)
    inst_admin_a, _ = _create_user_with_profile(db_session, role=UserRole.TEACHER)
    t_user, t_prof = _create_user_with_profile(db_session, role=UserRole.TEACHER)
    s1_user, s1_prof = _create_user_with_profile(db_session, role=UserRole.STUDENT, standard_id=std11.id)
    indep_user, indep_prof = _create_user_with_profile(db_session, role=UserRole.STUDENT, standard_id=std11.id)
    db_session.commit()

    h_admin = _auth_headers(db_session, admin_user)
    h_inst_a = _auth_headers(db_session, inst_admin_a)
    h_teacher = _auth_headers(db_session, t_user)
    h_student = _auth_headers(db_session, s1_user)

    # Create two institutions (A and B) via platform ADMIN
    inst_a = client.post(
        "/api/v1/institutional/institutions",
        json={"code": f"INSTA_{uuid.uuid4().hex[:4]}", "name": "Academy Alpha", "board": "NCERT"},
        headers=h_admin,
    ).json()
    inst_b = client.post(
        "/api/v1/institutional/institutions",
        json={"code": f"INSTB_{uuid.uuid4().hex[:4]}", "name": "Academy Beta", "board": "GSEB"},
        headers=h_admin,
    ).json()

    # Existing users are NOT auto-assigned
    assert db_session.query(InstitutionMembership).count() == 0
    assert db_session.query(StudentEnrollment).count() == 0

    # Grant inst_admin_a INSTITUTION_ADMIN in A; grant t_user TEACHER in BOTH A and B (multi-institution)
    client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/memberships",
        json={"user_id": inst_admin_a.id, "institutional_role": "INSTITUTION_ADMIN"},
        headers=h_admin,
    )
    client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/memberships",
        json={"user_id": t_user.id, "institutional_role": "TEACHER"},
        headers=h_inst_a,
    )
    client.post(
        f"/api/v1/institutional/institutions/{inst_b['id']}/memberships",
        json={"user_id": t_user.id, "institutional_role": "TEACHER"},
        headers=h_admin,
    )

    # Cross-institution admin check: inst_admin_a cannot manage Inst B
    deny_cross = client.post(
        f"/api/v1/institutional/institutions/{inst_b['id']}/academic-years",
        json={"label": "2026-2027", "starts_on": str(date(2026, 6, 1)), "ends_on": str(date(2027, 4, 30))},
        headers=h_inst_a,
    )
    assert deny_cross.status_code == 403

    # Create academic years and sections
    ay_a = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/academic-years",
        json={"label": "2026-2027", "starts_on": str(date(2026, 6, 1)), "ends_on": str(date(2027, 4, 30))},
        headers=h_inst_a,
    ).json()
    ay_b = client.post(
        f"/api/v1/institutional/institutions/{inst_b['id']}/academic-years",
        json={"label": "2026-2027", "starts_on": str(date(2026, 6, 1)), "ends_on": str(date(2027, 4, 30))},
        headers=h_admin,
    ).json()

    # Cross-institution relationship rejection: Inst A section referencing Inst B academic year -> 403
    bad_sec = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/sections",
        json={"academic_year_id": ay_b["id"], "standard_id": std11.id, "name": "BadCross", "stream": "Science"},
        headers=h_inst_a,
    )
    assert bad_sec.status_code == 403

    sec_a1 = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/sections",
        json={"academic_year_id": ay_a["id"], "standard_id": std11.id, "name": "11-A", "stream": "Science"},
        headers=h_inst_a,
    ).json()
    sec_a2 = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/sections",
        json={"academic_year_id": ay_a["id"], "standard_id": std11.id, "name": "11-B", "stream": "Science"},
        headers=h_inst_a,
    ).json()
    sec_b1 = client.post(
        f"/api/v1/institutional/institutions/{inst_b['id']}/sections",
        json={"academic_year_id": ay_b["id"], "standard_id": std11.id, "name": "11-Beta", "stream": "Science"},
        headers=h_admin,
    ).json()

    # Assign teacher to Physics in sec_a1 and Chemistry in sec_b1
    a1 = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/assignments",
        json={"teacher_id": t_prof.id, "section_id": sec_a1["id"], "subject_id": phy.id},
        headers=h_inst_a,
    )
    assert a1.status_code == 201
    a2 = client.post(
        f"/api/v1/institutional/institutions/{inst_b['id']}/assignments",
        json={"teacher_id": t_prof.id, "section_id": sec_b1["id"], "subject_id": chem.id},
        headers=h_admin,
    )
    assert a2.status_code == 201

    # Enroll s1 in sec_a1; duplicate enrollment in same year/section rejected (409)
    enr1 = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/enrollments",
        json={"student_id": s1_prof.id, "section_id": sec_a1["id"], "roll_number": "11A-01"},
        headers=h_inst_a,
    )
    assert enr1.status_code == 201
    dup_enr = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/enrollments",
        json={"student_id": s1_prof.id, "section_id": sec_a1["id"], "roll_number": "11A-01"},
        headers=h_inst_a,
    )
    assert dup_enr.status_code == 409

    # Teacher can access sec_a1 roster and Inst B sec_b1 roster, but NOT sec_a2 (unassigned) or student role
    assert client.get(f"/api/v1/institutional/institutions/{inst_a['id']}/sections/{sec_a1['id']}/roster", headers=h_teacher).status_code == 200
    assert client.get(f"/api/v1/institutional/institutions/{inst_b['id']}/sections/{sec_b1['id']}/roster", headers=h_teacher).status_code == 200
    assert client.get(f"/api/v1/institutional/institutions/{inst_a['id']}/sections/{sec_a2['id']}/roster", headers=h_teacher).status_code == 403
    assert client.get(f"/api/v1/institutional/institutions/{inst_a['id']}/sections/{sec_a1['id']}/roster", headers=h_student).status_code == 403

    # Roster never creates or exposes LongitudinalCycle or ResearchPseudonym
    assert db_session.query(LongitudinalCycle).count() == 0
    assert db_session.query(ResearchPseudonym).count() == 0

    # Hardened teacher-actions:
    # 1. Allowed for assigned (sec_a1, Physics)
    ok_act = client.post(
        "/api/v1/teacher-actions",
        json={"teacher_id": t_prof.id, "student_id": s1_prof.id, "topic_id": top_phy.id, "action_type": TeacherActionType.RECOMMEND_REVISION.value, "note": "Review range formula"},
        headers=h_teacher,
    )
    assert ok_act.status_code == 201

    # 2. Denied for unassigned subject (Chemistry) in same section -> 403
    bad_subj_act = client.post(
        "/api/v1/teacher-actions",
        json={"teacher_id": t_prof.id, "student_id": s1_prof.id, "topic_id": top_chem.id, "action_type": TeacherActionType.RECOMMEND_REVISION.value, "note": "Cross-subject attempt"},
        headers=h_teacher,
    )
    assert bad_subj_act.status_code == 403

    # 3. Denied for independent student (no enrollment) -> 403
    bad_indep_act = client.post(
        "/api/v1/teacher-actions",
        json={"teacher_id": t_prof.id, "student_id": indep_prof.id, "topic_id": top_phy.id, "action_type": TeacherActionType.RECOMMEND_REVISION.value, "note": "Independent student"},
        headers=h_teacher,
    )
    assert bad_indep_act.status_code == 403

    # Student transfer preserves history (sec_a1 -> TRANSFERRED, sec_a2 -> ACTIVE)
    tr_enr = client.post(
        f"/api/v1/institutional/institutions/{inst_a['id']}/enrollments",
        json={"student_id": s1_prof.id, "section_id": sec_a2["id"], "roll_number": "11B-04", "transfer_from_section_id": sec_a1["id"]},
        headers=h_inst_a,
    )
    assert tr_enr.status_code == 201
    hist_rows = db_session.query(StudentEnrollment).filter(StudentEnrollment.student_id == s1_prof.id).all()
    assert len(hist_rows) == 2
    assert {r.status for r in hist_rows} == {"TRANSFERRED", "ACTIVE"}

    # Inactive assignment rejection: after transfer to sec_a2 (unassigned) or inactive assignment -> 403
    assert client.post(
        "/api/v1/teacher-actions",
        json={"teacher_id": t_prof.id, "student_id": s1_prof.id, "topic_id": top_phy.id, "action_type": TeacherActionType.RECOMMEND_REVISION.value, "note": "Post transfer"},
        headers=h_teacher,
    ).status_code == 403

    # Inactive membership rejection
    assign_obj = db_session.query(TeacherAssignment).filter(TeacherAssignment.id == a1.json()["id"]).first()
    assign_obj.is_active = False
    db_session.commit()
    assert client.get(f"/api/v1/institutional/institutions/{inst_a['id']}/sections/{sec_a1['id']}/roster", headers=h_teacher).status_code == 403
