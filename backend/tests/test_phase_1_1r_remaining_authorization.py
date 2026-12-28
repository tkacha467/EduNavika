"""
Phase 1.1R — Adversarial Security Test Suite for Remaining Authorization Gaps.
Covers:
- POST /api/v1/topics/{id}/study (Topic Study IDOR + curriculum boundary)
- POST /api/v1/mcqs/{id}/practice (MCQ Practice IDOR + curriculum boundary)
- POST /api/v1/students, POST /api/v1/teachers, GET /api/v1/teachers/{id}
- POST /api/v1/assessments, GET /api/v1/assessments/{id}, POST /api/v1/assessments/{id}/publish
- Teacher-to-student default-deny scope vs Admin explicit oversight
- POST /api/v1/competitive/coverage/seed (Admin-only)
"""

import pytest
from backend.app.core.config import settings
from backend.app.core.security import get_password_hash
from backend.app.models import (
    User,
    UserRole,
    StudentProfile,
    TeacherProfile,
    Standard,
    Subject,
    Chapter,
    Topic,
    MCQQuestion,
)


def _register_and_login(client, email: str, name: str, password: str = "StrongPass123!"):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": name,
            "role": "student",
            "grade": "Grade 10",
        },
    )
    assert reg.status_code in (200, 201), f"Register failed: {reg.text}"
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, f"Login failed: {login.text}"
    data = login.json()
    return {
        "access_token": data["access_token"],
        "user": data["user"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


@pytest.fixture
def p11r_ctx(client, db_session):
    assert "test" in settings.DATABASE_URL.lower() or "edunavika_test_" in settings.DATABASE_URL.lower()
    assert not settings.DATABASE_URL.endswith("edunavika.db")

    std10 = Standard(grade_number=12, name="Standard 12", description="Class 12", is_active=True)
    std11 = Standard(grade_number=10, name="Retired Standard 10", description="Retired Class 10", is_active=False)
    db_session.add_all([std10, std11])
    db_session.flush()

    subj10 = Subject(standard_id=std10.id, name="Chemistry", code="CHEM-12", description="Class 12 Chemistry", is_active=True)
    subj11 = Subject(standard_id=std11.id, name="Physics", code="PHY-11", description="Class 11 Physics")
    db_session.add_all([subj10, subj11])
    db_session.flush()

    chap10 = Chapter(subject_id=subj10.id, chapter_number=1, title="Chemical Reactions", source_reference="Std10.pdf")
    chap11 = Chapter(subject_id=subj11.id, chapter_number=1, title="Kinematics", source_reference="Std11.pdf")
    db_session.add_all([chap10, chap11])
    db_session.flush()

    topic10 = Topic(chapter_id=chap10.id, topic_order=1, title="Balancing Equations", learning_objectives="Balance")
    topic11 = Topic(chapter_id=chap11.id, topic_order=1, title="Motion in 1D", learning_objectives="Kinematics")
    db_session.add_all([topic10, topic11])
    db_session.flush()

    from backend.app.domain.enums import QuestionStatus
    mcq10 = MCQQuestion(
        topic_id=topic10.id,
        question_text="Which gas evolves with Zn + H2SO4?",
        option_a="O2",
        option_b="H2",
        option_c="N2",
        option_d="Cl2",
        correct_option="B",
        difficulty="EASY",
        status=QuestionStatus.APPROVED,
    )
    mcq11 = MCQQuestion(
        topic_id=topic11.id,
        question_text="SI unit of acceleration?",
        option_a="m/s",
        option_b="m/s^2",
        option_c="m",
        option_d="s",
        correct_option="B",
        difficulty="EASY",
    )
    db_session.add_all([mcq10, mcq11])
    db_session.flush()

    # Teacher A (with profile), Teacher B (with profile), Teacher C (without profile yet), Admin
    t_a_user = User(name="Teacher A", email="ta_11r@edunavika.org", hashed_password=get_password_hash("Pass123!"), role=UserRole.TEACHER, is_active=True)
    t_b_user = User(name="Teacher B", email="tb_11r@edunavika.org", hashed_password=get_password_hash("Pass123!"), role=UserRole.TEACHER, is_active=True)
    t_c_user = User(name="Teacher C", email="tc_11r@edunavika.org", hashed_password=get_password_hash("Pass123!"), role=UserRole.TEACHER, is_active=True)
    admin_user = User(name="Admin", email="admin_11r@edunavika.org", hashed_password=get_password_hash("Admin123!"), role=UserRole.ADMIN, is_active=True)
    db_session.add_all([t_a_user, t_b_user, t_c_user, admin_user])
    db_session.flush()

    t_a_prof = TeacherProfile(user_id=t_a_user.id, employee_id="EMP-A")
    t_b_prof = TeacherProfile(user_id=t_b_user.id, employee_id="EMP-B")
    db_session.add_all([t_a_prof, t_b_prof])
    db_session.commit()

    student_a = _register_and_login(client, "sa_11r@edunavika.org", "Student A")
    student_b = _register_and_login(client, "sb_11r@edunavika.org", "Student B")
    prof_a = db_session.query(StudentProfile).filter(StudentProfile.user_id == student_a["user"]["id"]).first()
    prof_b = db_session.query(StudentProfile).filter(StudentProfile.user_id == student_b["user"]["id"]).first()
    prof_a.standard_id = std10.id
    prof_b.standard_id = std10.id
    db_session.commit()

    ta_tok = client.post("/api/v1/auth/login", json={"email": "ta_11r@edunavika.org", "password": "Pass123!"}).json()["access_token"]
    tb_tok = client.post("/api/v1/auth/login", json={"email": "tb_11r@edunavika.org", "password": "Pass123!"}).json()["access_token"]
    adm_tok = client.post("/api/v1/auth/login", json={"email": "admin_11r@edunavika.org", "password": "Admin123!"}).json()["access_token"]

    return {
        "student_a": student_a,
        "student_b": student_b,
        "prof_a": prof_a,
        "prof_b": prof_b,
        "ta_headers": {"Authorization": f"Bearer {ta_tok}"},
        "tb_headers": {"Authorization": f"Bearer {tb_tok}"},
        "admin_headers": {"Authorization": f"Bearer {adm_tok}"},
        "ta_prof": t_a_prof,
        "tb_prof": t_b_prof,
        "tc_user": t_c_user,
        "topic10": topic10,
        "topic11": topic11,
        "chap10": chap10,
        "mcq10": mcq10,
        "mcq11": mcq11,
    }


def test_topic_study_authorization_and_idor(client, p11r_ctx):
    ha = p11r_ctx["student_a"]["headers"]
    sid_a = p11r_ctx["prof_a"].id
    sid_b = p11r_ctx["prof_b"].id
    t10 = p11r_ctx["topic10"].id
    t11 = p11r_ctx["topic11"].id

    # Anonymous rejected
    assert client.post(f"/api/v1/topics/{t10}/study", json={"student_id": sid_a, "dwell_time_seconds": 30}).status_code == 401
    # Student A own study succeeds (same standard: Grade 12)
    r_ok = client.post(f"/api/v1/topics/{t10}/study", json={"student_id": sid_a, "dwell_time_seconds": 30}, headers=ha)
    assert r_ok.status_code == 201
    assert r_ok.json()["student_id"] == sid_a
    # Cross-student / forged student_id rejected
    assert client.post(f"/api/v1/topics/{t10}/study", json={"student_id": sid_b, "dwell_time_seconds": 30}, headers=ha).status_code == 403
    assert client.post(f"/api/v1/topics/{t10}/study", json={"student_id": "forged-id", "dwell_time_seconds": 30}, headers=ha).status_code == 403
    # Invalid topic rejected
    assert client.post("/api/v1/topics/nonexistent-topic/study", json={"student_id": sid_a}, headers=ha).status_code == 404
    # Retired Class 10 topic rejected
    assert client.post(f"/api/v1/topics/{t11}/study", json={"student_id": sid_a}, headers=ha).status_code in (403, 404)


def test_mcq_practice_authorization_and_idor(client, p11r_ctx):
    ha = p11r_ctx["student_a"]["headers"]
    sid_a = p11r_ctx["prof_a"].id
    sid_b = p11r_ctx["prof_b"].id
    m10 = p11r_ctx["mcq10"].id
    m11 = p11r_ctx["mcq11"].id

    # Anonymous rejected
    assert client.post(f"/api/v1/mcqs/{m10}/practice", json={"student_id": sid_a, "selected_option": "B"}).status_code == 401
    # Student A legitimate practice succeeds (same standard: Grade 12)
    r_ok = client.post(f"/api/v1/mcqs/{m10}/practice", json={"student_id": sid_a, "selected_option": "B"}, headers=ha)
    assert r_ok.status_code == 200
    assert r_ok.json()["is_correct"] is True
    # Cross-student / forged ownership rejected
    assert client.post(f"/api/v1/mcqs/{m10}/practice", json={"student_id": sid_b, "selected_option": "B"}, headers=ha).status_code == 403
    assert client.post(f"/api/v1/mcqs/{m10}/practice", json={"student_id": "forged-id", "selected_option": "B"}, headers=ha).status_code == 403
    # Invalid question rejected
    assert client.post("/api/v1/mcqs/nonexistent-mcq/practice", json={"student_id": sid_a, "selected_option": "B"}, headers=ha).status_code == 404
    # Retired Class 10 MCQ rejected
    assert client.post(f"/api/v1/mcqs/{m11}/practice", json={"student_id": sid_a, "selected_option": "B"}, headers=ha).status_code in (403, 404)


def test_users_student_and_teacher_security(client, p11r_ctx):
    ha = p11r_ctx["student_a"]["headers"]
    hta = p11r_ctx["ta_headers"]
    htb = p11r_ctx["tb_headers"]
    hadm = p11r_ctx["admin_headers"]
    uid_b = p11r_ctx["student_b"]["user"]["id"]
    uid_tc = p11r_ctx["tc_user"].id
    ta_prof_id = p11r_ctx["ta_prof"].id

    # Student profile creation: anonymous -> 401, Student A for Student B -> 403, duplicate -> 400
    assert client.post("/api/v1/students", json={"user_id": uid_b}).status_code == 401
    assert client.post("/api/v1/students", json={"user_id": uid_b}, headers=ha).status_code == 403
    assert client.post("/api/v1/students", json={"user_id": p11r_ctx["student_a"]["user"]["id"]}, headers=ha).status_code == 400

    # Teacher profile creation: anonymous -> 401, student -> 403, teacher -> 403, admin -> 201
    assert client.post("/api/v1/teachers", json={"user_id": uid_tc, "employee_id": "EMP-C"}).status_code == 401
    assert client.post("/api/v1/teachers", json={"user_id": uid_tc, "employee_id": "EMP-C"}, headers=ha).status_code == 403
    assert client.post("/api/v1/teachers", json={"user_id": uid_tc, "employee_id": "EMP-C"}, headers=hta).status_code == 403
    r_adm = client.post("/api/v1/teachers", json={"user_id": uid_tc, "employee_id": "EMP-C"}, headers=hadm)
    assert r_adm.status_code == 201
    # Duplicate teacher profile prevented
    assert client.post("/api/v1/teachers", json={"user_id": uid_tc, "employee_id": "EMP-C"}, headers=hadm).status_code == 400

    # Teacher profile retrieval: anonymous -> 401, student -> 403, Teacher B -> 403, Teacher A -> 200, Admin -> 200
    assert client.get(f"/api/v1/teachers/{ta_prof_id}").status_code == 401
    assert client.get(f"/api/v1/teachers/{ta_prof_id}", headers=ha).status_code == 403
    assert client.get(f"/api/v1/teachers/{ta_prof_id}", headers=htb).status_code == 403
    assert client.get(f"/api/v1/teachers/{ta_prof_id}", headers=hta).status_code == 200
    assert client.get(f"/api/v1/teachers/{ta_prof_id}", headers=hadm).status_code == 200


def test_assessments_authorization_and_visibility(client, p11r_ctx):
    ha = p11r_ctx["student_a"]["headers"]
    hta = p11r_ctx["ta_headers"]
    htb = p11r_ctx["tb_headers"]
    hadm = p11r_ctx["admin_headers"]
    ta_prof_id = p11r_ctx["ta_prof"].id
    tb_prof_id = p11r_ctx["tb_prof"].id
    t10 = p11r_ctx["topic10"].id
    m10 = p11r_ctx["mcq10"].id

    payload = {
        "title": "Quiz 1",
        "topic_id": t10,
        "teacher_id": ta_prof_id,
        "questions": [{"question_id": m10, "question_order": 1, "points": 2.0}],
    }
    # Anonymous & Student rejected
    assert client.post("/api/v1/assessments", json=payload).status_code == 401
    assert client.post("/api/v1/assessments", json=payload, headers=ha).status_code == 403
    # Teacher A cannot create on behalf of Teacher B
    assert client.post("/api/v1/assessments", json={**payload, "teacher_id": tb_prof_id}, headers=hta).status_code == 403
    # Teacher A creates own draft assessment
    r_create = client.post("/api/v1/assessments", json=payload, headers=hta)
    assert r_create.status_code == 201
    aid = r_create.json()["id"]

    # Draft visibility: Student -> 403, Teacher B -> 403, Teacher A -> 200, Admin -> 200
    assert client.get(f"/api/v1/assessments/{aid}", headers=ha).status_code == 403
    assert client.get(f"/api/v1/assessments/{aid}", headers=htb).status_code == 403
    assert client.get(f"/api/v1/assessments/{aid}", headers=hta).status_code == 200
    assert client.get(f"/api/v1/assessments/{aid}", headers=hadm).status_code == 200

    # Publishing: Student -> 403, Teacher B -> 403, Teacher A -> 200
    assert client.post(f"/api/v1/assessments/{aid}/publish", headers=ha).status_code == 403
    assert client.post(f"/api/v1/assessments/{aid}/publish", headers=htb).status_code == 403
    assert client.post(f"/api/v1/assessments/{aid}/publish", headers=hta).status_code == 200

    # Published assessment visible to Student A
    assert client.get(f"/api/v1/assessments/{aid}", headers=ha).status_code == 200


def test_teacher_scope_and_competitive_seed_and_regression(client, p11r_ctx):
    ha = p11r_ctx["student_a"]["headers"]
    hta = p11r_ctx["ta_headers"]
    hadm = p11r_ctx["admin_headers"]
    sid_a = p11r_ctx["prof_a"].id
    uid_a = p11r_ctx["student_a"]["user"]["id"]
    chap10 = p11r_ctx["chap10"].id

    # Teacher cannot access unrelated students by default (no cohort assignment in schema)
    assert client.get(f"/api/v1/students/{sid_a}", headers=hta).status_code == 403
    assert client.get(f"/api/v1/students/{sid_a}/performance", headers=hta).status_code == 403
    assert client.get(f"/api/v1/adaptive/progress/{sid_a}", headers=hta).status_code == 403
    assert client.get(f"/api/v1/users/{uid_a}", headers=hta).status_code == 403

    # Admin retains explicit oversight
    assert client.get(f"/api/v1/students/{sid_a}/performance", headers=hadm).status_code == 200
    assert client.get(f"/api/v1/users/{uid_a}", headers=hadm).status_code == 200

    # Competitive coverage seed: anonymous -> 401, student -> 403, teacher -> 403, admin -> 200
    seed_body = {"chapter_id": chap10, "target_count": 5}
    assert client.post("/api/v1/competitive/coverage/seed", json=seed_body).status_code == 401
    assert client.post("/api/v1/competitive/coverage/seed", json=seed_body, headers=ha).status_code == 403
    assert client.post("/api/v1/competitive/coverage/seed", json=seed_body, headers=hta).status_code == 403
    assert client.post("/api/v1/competitive/coverage/seed", json=seed_body, headers=hadm).status_code == 200

    # Public curriculum APIs remain available
    assert client.get("/api/v1/standards").status_code == 200
    assert client.get("/api/v1/curriculum/hierarchy?grade=12").status_code == 200
    assert client.get("/api/v1/competitive/exams").status_code == 200
