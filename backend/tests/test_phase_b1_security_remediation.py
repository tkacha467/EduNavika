"""
Phase B.1 — Security Remediation Adversarial Tests:
1. Teacher ownership enforcement on POST /teacher-actions & GET /teachers/{id}/actions
2. Admin-only curriculum package export on GET /curriculum/package/export & /package/export
3. Input-bounds validation on public read-only endpoints (/mcqs/check-duplicate, /retrieval/search)
"""

import pytest
from backend.app.core.security import get_password_hash
from backend.app.models import (
    User,
    UserRole,
    StudentProfile,
    TeacherProfile,
    TeacherAction,
    Standard,
    Subject,
    Chapter,
    Topic,
    Institution,
    AcademicYear,
    ClassSection,
    InstitutionMembership,
    TeacherAssignment,
    StudentEnrollment,
)


def _login(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def b1_ctx(client, db_session):
    std10 = Standard(grade_number=10, name="Standard 10", description="Class 10")
    db_session.add(std10)
    db_session.flush()

    subj = Subject(standard_id=std10.id, name="Science", code="SCI-10", description="Science")
    db_session.add(subj)
    db_session.flush()

    chap = Chapter(subject_id=subj.id, chapter_number=1, title="Reactions", source_reference="Std10.pdf")
    db_session.add(chap)
    db_session.flush()

    topic = Topic(chapter_id=chap.id, topic_order=1, title="Balancing", learning_objectives="Balance")
    db_session.add(topic)
    db_session.flush()

    pw = "StrongB1Pass!2026"
    stu_u = User(name="Stu B1", email="stu_b1@edunavika.test", hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
    t1_u = User(name="Teacher One", email="t1_b1@edunavika.test", hashed_password=get_password_hash(pw), role=UserRole.TEACHER, is_active=True)
    t2_u = User(name="Teacher Two", email="t2_b1@edunavika.test", hashed_password=get_password_hash(pw), role=UserRole.TEACHER, is_active=True)
    rev_u = User(name="Reviewer B1", email="rev_b1@edunavika.test", hashed_password=get_password_hash(pw), role=UserRole.REVIEWER, is_active=True)
    adm_u = User(name="Admin B1", email="adm_b1@edunavika.test", hashed_password=get_password_hash(pw), role=UserRole.ADMIN, is_active=True)
    db_session.add_all([stu_u, t1_u, t2_u, rev_u, adm_u])
    db_session.flush()

    sp = StudentProfile(user_id=stu_u.id, standard_id=std10.id)
    tp1 = TeacherProfile(user_id=t1_u.id, employee_id="T-B1-1")
    tp2 = TeacherProfile(user_id=t2_u.id, employee_id="T-B1-2")
    db_session.add_all([sp, tp1, tp2])
    db_session.flush()

    from datetime import date
    inst = Institution(code="B1INST", name="B1 School", board="GSEB", is_active=True)
    db_session.add(inst)
    db_session.flush()
    ay = AcademicYear(institution_id=inst.id, label="2026-2027", starts_on=date(2026, 6, 1), ends_on=date(2027, 4, 30), is_current=True, is_active=True)
    db_session.add(ay)
    db_session.flush()
    sec = ClassSection(institution_id=inst.id, academic_year_id=ay.id, standard_id=std10.id, name="10-A", is_active=True)
    db_session.add(sec)
    db_session.flush()
    db_session.add_all([
        InstitutionMembership(institution_id=inst.id, user_id=t1_u.id, institutional_role="TEACHER", is_active=True),
        TeacherAssignment(institution_id=inst.id, teacher_id=tp1.id, section_id=sec.id, subject_id=subj.id, assignment_role="PRIMARY", is_active=True),
        StudentEnrollment(institution_id=inst.id, academic_year_id=ay.id, student_id=sp.id, section_id=sec.id, status="ACTIVE"),
    ])
    db_session.commit()

    return {
        "student_headers": _login(client, stu_u.email, pw),
        "t1_headers": _login(client, t1_u.email, pw),
        "t2_headers": _login(client, t2_u.email, pw),
        "reviewer_headers": _login(client, rev_u.email, pw),
        "admin_headers": _login(client, adm_u.email, pw),
        "sp": sp,
        "tp1": tp1,
        "tp2": tp2,
        "topic": topic,
    }


def test_teacher_actions_ownership_and_non_mutation(client, db_session, b1_ctx):
    payload_t1 = {
        "teacher_id": b1_ctx["tp1"].id,
        "student_id": b1_ctx["sp"].id,
        "topic_id": b1_ctx["topic"].id,
        "action_type": "RECOMMEND_REVISION",
        "note": "Review balancing steps.",
    }
    before = db_session.query(TeacherAction).count()

    # Anonymous -> 401, Student -> 403, Reviewer -> 403, Teacher 2 impersonating Teacher 1 -> 403
    assert client.post("/api/v1/teacher-actions", json=payload_t1).status_code == 401
    assert client.post("/api/v1/teacher-actions", json=payload_t1, headers=b1_ctx["student_headers"]).status_code == 403
    assert client.post("/api/v1/teacher-actions", json=payload_t1, headers=b1_ctx["reviewer_headers"]).status_code == 403
    assert client.post("/api/v1/teacher-actions", json=payload_t1, headers=b1_ctx["t2_headers"]).status_code == 403
    assert db_session.query(TeacherAction).count() == before

    # Owner Teacher 1 -> 201; Admin oversight -> 201
    assert client.post("/api/v1/teacher-actions", json=payload_t1, headers=b1_ctx["t1_headers"]).status_code == 201
    assert client.post("/api/v1/teacher-actions", json=payload_t1, headers=b1_ctx["admin_headers"]).status_code == 201
    assert db_session.query(TeacherAction).count() == before + 2

    # GET /teachers/{id}/actions: Anonymous -> 401, Student -> 403, Teacher 2 -> 403, Owner -> 200, Admin -> 200
    t1_id = b1_ctx["tp1"].id
    assert client.get(f"/api/v1/teachers/{t1_id}/actions").status_code == 401
    assert client.get(f"/api/v1/teachers/{t1_id}/actions", headers=b1_ctx["student_headers"]).status_code == 403
    assert client.get(f"/api/v1/teachers/{t1_id}/actions", headers=b1_ctx["t2_headers"]).status_code == 403
    r_own = client.get(f"/api/v1/teachers/{t1_id}/actions", headers=b1_ctx["t1_headers"])
    assert r_own.status_code == 200 and len(r_own.json()) == 2
    assert client.get(f"/api/v1/teachers/{t1_id}/actions", headers=b1_ctx["admin_headers"]).status_code == 200


def test_curriculum_package_export_admin_only_all_aliases(client, b1_ctx):
    for url in ("/api/v1/curriculum/package/export?grade=10", "/api/v1/package/export?grade=10"):
        assert client.get(url).status_code == 401
        assert client.get(url, headers=b1_ctx["student_headers"]).status_code == 403
        assert client.get(url, headers=b1_ctx["t1_headers"]).status_code == 403
        assert client.get(url, headers=b1_ctx["reviewer_headers"]).status_code == 403
        r_ok = client.get(url, headers=b1_ctx["admin_headers"])
        assert r_ok.status_code == 200
        assert "manifest" in r_ok.json() and "payload" in r_ok.json()


def test_public_endpoints_input_validation_bounds(client, b1_ctx):
    # Oversized query rejected with 422
    assert client.post("/api/v1/mcqs/check-duplicate", params={"question_text": "x" * 2001}).status_code == 422
    assert client.post("/api/v1/retrieval/search", json={"query": "x" * 501}).status_code == 422
    # Valid bounded queries succeed
    assert client.post("/api/v1/mcqs/check-duplicate", params={"question_text": "What is mass conservation?"}).status_code == 200
    assert client.post("/api/v1/retrieval/search", json={"query": "balancing equations"}).status_code == 200
