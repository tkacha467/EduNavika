"""
Phase 1.1 — Adversarial Security & Authorization Test Suite for Student APIs.
Verifies authentication, horizontal IDOR prevention, role enforcement,
and database isolation across /adaptive/*, /attempts/*, and telemetry endpoints.
"""

import os
import pytest
from datetime import datetime, timezone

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
    Assessment,
    AssessmentQuestion,
    AssessmentStatus,
    Attempt,
    AttemptStatus,
)


def _register_and_login(client, email: str, name: str, role: str = "student", password: str = "StrongPass123!"):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": name,
            "role": role,
            "grade": "Grade 10",
        },
    )
    assert reg.status_code in (200, 201), f"Registration failed: {reg.text}"
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, f"Login failed: {login.text}"
    data = login.json()
    return {
        "access_token": data["access_token"],
        "user": data["user"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "cookies": login.cookies,
    }


@pytest.fixture
def auth_context(client, db_session):
    """Creates isolated Student A, Student B, Teacher, Admin, and curriculum/assessment fixtures."""
    assert "test" in settings.DATABASE_URL.lower() or "edunavika_test_" in settings.DATABASE_URL.lower()
    assert not settings.DATABASE_URL.endswith("edunavika.db")

    std = db_session.query(Standard).filter(Standard.grade_number == 11).first()
    if not std:
        std = Standard(grade_number=11, name="Standard 11", description="GSEB Class 11", is_active=True)
        db_session.add(std)
        db_session.flush()

    subj = Subject(standard_id=std.id, name="Science", code="SCI-10", description="Class 10 Science")
    db_session.add(subj)
    db_session.flush()

    chap = Chapter(subject_id=subj.id, chapter_number=1, title="Chemical Reactions", source_reference="Std10.pdf")
    db_session.add(chap)
    db_session.flush()

    topic = Topic(
        chapter_id=chap.id,
        topic_order=1,
        title="Balancing Equations",
        learning_objectives="Balance chemical equations.",
    )
    db_session.add(topic)
    db_session.flush()

    mcq = MCQQuestion(
        topic_id=topic.id,
        question_text="Which gas is evolved when zinc reacts with dilute H2SO4?",
        option_a="Oxygen",
        option_b="Hydrogen",
        option_c="Nitrogen",
        option_d="Chlorine",
        correct_option="B",
        difficulty="EASY",
    )
    db_session.add(mcq)
    db_session.flush()

    # Teacher user + profile
    teacher_user = User(
        name="Prof. Teacher",
        email="teacher_p11@edunavika.test",
        hashed_password=get_password_hash("TeacherPass123!"),
        role=UserRole.TEACHER,
        is_active=True,
    )
    db_session.add(teacher_user)
    db_session.flush()
    teacher_profile = TeacherProfile(user_id=teacher_user.id, employee_id="T-P11")
    db_session.add(teacher_profile)
    db_session.flush()

    # Admin user
    admin_user = User(
        name="Admin User",
        email="admin_p11@edunavika.test",
        hashed_password=get_password_hash("AdminPass123!"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(admin_user)
    db_session.flush()

    # Published assessment
    assessment = Assessment(
        title="Unit Test 1",
        topic_id=topic.id,
        teacher_id=teacher_profile.id,
        status=AssessmentStatus.PUBLISHED,
    )
    db_session.add(assessment)
    db_session.flush()

    aq = AssessmentQuestion(assessment_id=assessment.id, question_id=mcq.id, points=4.0, question_order=1)
    db_session.add(aq)
    db_session.commit()

    student_a = _register_and_login(client, "student_a_p11@edunavika.test", "Student A")
    student_b = _register_and_login(client, "student_b_p11@edunavika.test", "Student B")

    prof_a = db_session.query(StudentProfile).filter(StudentProfile.user_id == student_a["user"]["id"]).first()
    prof_b = db_session.query(StudentProfile).filter(StudentProfile.user_id == student_b["user"]["id"]).first()
    assert prof_a is not None and prof_b is not None

    teacher_login = client.post(
        "/api/v1/auth/login",
        json={"email": "teacher_p11@edunavika.test", "password": "TeacherPass123!"},
    ).json()
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin_p11@edunavika.test", "password": "AdminPass123!"},
    ).json()

    return {
        "student_a": student_a,
        "student_b": student_b,
        "prof_a": prof_a,
        "prof_b": prof_b,
        "teacher_headers": {"Authorization": f"Bearer {teacher_login['access_token']}"},
        "admin_headers": {"Authorization": f"Bearer {admin_login['access_token']}"},
        "teacher_profile": teacher_profile,
        "topic": topic,
        "mcq": mcq,
        "assessment": assessment,
    }


# =====================================================================
# A. Unauthenticated Access Tests (Must Return 401)
# =====================================================================

def test_unauthenticated_access_blocked(client, auth_context):
    sid_a = auth_context["prof_a"].id
    topic_id = auth_context["topic"].id
    assessment_id = auth_context["assessment"].id

    protected_gets = [
        f"/api/v1/attempts/nonexistent-id",
        f"/api/v1/students/{sid_a}/learning-events",
        f"/api/v1/students/{sid_a}/performance",
        f"/api/v1/students/{sid_a}/topics/{topic_id}/performance",
        f"/api/v1/students/{sid_a}/forgetting-signals",
        f"/api/v1/students/{sid_a}/revision-plan",
        f"/api/v1/revision/plans?student_id={sid_a}",
        f"/api/v1/adaptive/schedule/{sid_a}",
        f"/api/v1/adaptive/knowledge-profile/{sid_a}",
        f"/api/v1/adaptive/recommendations/{sid_a}",
        f"/api/v1/adaptive/next-practice/{sid_a}",
        f"/api/v1/adaptive/practice/{sid_a}",
        f"/api/v1/adaptive/progress/{sid_a}",
        f"/api/v1/adaptive/revision-plan/{sid_a}",
        f"/api/v1/adaptive/gamification/{sid_a}",
    ]
    for url in protected_gets:
        r = client.get(url)
        assert r.status_code == 401, f"GET {url} leaked without auth: {r.status_code}"

    protected_posts = [
        ("/api/v1/attempts", {"student_id": sid_a, "assessment_id": assessment_id}),
        ("/api/v1/attempts/fake-id/answers", {"question_id": auth_context["mcq"].id, "selected_option": "B"}),
        ("/api/v1/attempts/fake-id/submit", {}),
        ("/api/v1/attempts/fake-id/review", {"student_id": sid_a}),
        ("/api/v1/learning-events", {"student_id": sid_a, "topic_id": topic_id, "event_type": "PRACTICE", "score": 80.0}),
        ("/api/v1/forgetting-signals", {"student_id": sid_a, "topic_id": topic_id, "evidence_type": "ACCURACY_DROP"}),
        ("/api/v1/revision-plans", {"student_id": sid_a, "topic_id": topic_id, "recommended_revision_at": datetime.now(timezone.utc).isoformat(), "priority": "HIGH", "reason": "test"}),
        (f"/api/v1/adaptive/detect-decay/{sid_a}", {}),
        ("/api/v1/adaptive/explanation", {"student_id": sid_a, "topic_id": topic_id}),
        ("/api/v1/adaptive/revision-outcome", {"student_id": sid_a, "topic_id": topic_id, "score": 90.0, "correctness": True}),
        ("/api/v1/adaptive/complete-assessment", {"student_id": sid_a, "topic_id": topic_id, "score": 50.0, "total_questions": 5, "correct_answers": 2}),
        ("/api/v1/adaptive/practice/submit", {"student_id": sid_a, "topic_id": topic_id, "question_id": "q1", "selected_answer": "A"}),
    ]
    for url, body in protected_posts:
        r = client.post(url, json=body)
        assert r.status_code == 401, f"POST {url} allowed without auth: {r.status_code}"


# =====================================================================
# B. Cross-Student IDOR Tests (Student A attacking Student B)
# =====================================================================

def test_cross_student_idor_attempts(client, auth_context):
    headers_a = auth_context["student_a"]["headers"]
    headers_b = auth_context["student_b"]["headers"]
    sid_b = auth_context["prof_b"].id
    assessment_id = auth_context["assessment"].id
    mcq_id = auth_context["mcq"].id

    # Student B creates an attempt
    res_b = client.post("/api/v1/attempts", json={"student_id": sid_b, "assessment_id": assessment_id}, headers=headers_b)
    assert res_b.status_code == 201
    attempt_b_id = res_b.json()["id"]

    # Student A tries to read Student B's attempt -> 404 (filtered by ownership at SQL level)
    assert client.get(f"/api/v1/attempts/{attempt_b_id}", headers=headers_a).status_code == 404

    # Student A tries to answer Student B's attempt -> 404
    assert client.post(
        f"/api/v1/attempts/{attempt_b_id}/answers",
        json={"question_id": mcq_id, "selected_option": "B", "response_time_ms": 1200},
        headers=headers_a,
    ).status_code == 404

    # Student A tries to finalize Student B's attempt -> 404
    assert client.post(f"/api/v1/attempts/{attempt_b_id}/submit", headers=headers_a).status_code == 404

    # Student A tries to review Student B's attempt (with forged student_id or own student_id) -> 403/404
    r_rev1 = client.post(f"/api/v1/attempts/{attempt_b_id}/review", json={"student_id": sid_b}, headers=headers_a)
    assert r_rev1.status_code == 403
    r_rev2 = client.post(
        f"/api/v1/attempts/{attempt_b_id}/review",
        json={"student_id": auth_context["prof_a"].id},
        headers=headers_a,
    )
    assert r_rev2.status_code == 404

    # Student A tries to start an attempt pretending to be Student B -> 403
    assert client.post(
        "/api/v1/attempts",
        json={"student_id": sid_b, "assessment_id": assessment_id},
        headers=headers_a,
    ).status_code == 403


def test_cross_student_idor_telemetry_and_adaptive(client, auth_context):
    headers_a = auth_context["student_a"]["headers"]
    sid_b = auth_context["prof_b"].id
    uid_b = auth_context["student_b"]["user"]["id"]
    topic_id = auth_context["topic"].id

    # Try both StudentProfile.id and User.id of Student B
    for target_b in (sid_b, uid_b):
        for url in [
            f"/api/v1/students/{target_b}/learning-events",
            f"/api/v1/students/{target_b}/performance",
            f"/api/v1/students/{target_b}/topics/{topic_id}/performance",
            f"/api/v1/students/{target_b}/forgetting-signals",
            f"/api/v1/students/{target_b}/revision-plan",
            f"/api/v1/revision/plans?student_id={target_b}",
            f"/api/v1/adaptive/schedule/{target_b}",
            f"/api/v1/adaptive/knowledge-profile/{target_b}",
            f"/api/v1/adaptive/recommendations/{target_b}",
            f"/api/v1/adaptive/next-practice/{target_b}",
            f"/api/v1/adaptive/practice/{target_b}",
            f"/api/v1/adaptive/progress/{target_b}",
            f"/api/v1/adaptive/revision-plan/{target_b}",
            f"/api/v1/adaptive/gamification/{target_b}",
        ]:
            r = client.get(url, headers=headers_a)
            assert r.status_code == 403, f"IDOR GET {url} returned {r.status_code}"

    # Forged POST bodies targeting Student B
    for url, body in [
        ("/api/v1/learning-events", {"student_id": sid_b, "topic_id": topic_id, "event_type": "PRACTICE", "score": 80.0}),
        ("/api/v1/forgetting-signals", {"student_id": sid_b, "topic_id": topic_id, "evidence_type": "ACCURACY_DROP"}),
        ("/api/v1/revision-plans", {"student_id": sid_b, "topic_id": topic_id, "recommended_revision_at": datetime.now(timezone.utc).isoformat(), "priority": "HIGH", "reason": "idor"}),
        (f"/api/v1/adaptive/detect-decay/{sid_b}", {}),
        ("/api/v1/adaptive/explanation", {"student_id": sid_b, "topic_id": topic_id}),
        ("/api/v1/adaptive/revision-outcome", {"student_id": sid_b, "topic_id": topic_id, "score": 90.0, "correctness": True}),
        ("/api/v1/adaptive/complete-assessment", {"student_id": sid_b, "topic_id": topic_id, "score": 50.0, "total_questions": 5, "correct_answers": 2}),
        ("/api/v1/adaptive/practice/submit", {"student_id": sid_b, "topic_id": topic_id, "question_id": "q1", "selected_answer": "A"}),
    ]:
        r = client.post(url, json=body, headers=headers_a)
        assert r.status_code == 403, f"IDOR POST {url} returned {r.status_code}"


# =====================================================================
# C. Ownership Enforcement & Scoring Regression
# =====================================================================

def test_student_own_access_and_scoring_regression(client, auth_context):
    headers_a = auth_context["student_a"]["headers"]
    sid_a = auth_context["prof_a"].id
    topic_id = auth_context["topic"].id
    assessment_id = auth_context["assessment"].id
    mcq_id = auth_context["mcq"].id

    # 1. Start attempt, answer correctly, submit, verify score = 4.0 (100%)
    r_start = client.post("/api/v1/attempts", json={"student_id": sid_a, "assessment_id": assessment_id}, headers=headers_a)
    assert r_start.status_code == 201
    attempt_id = r_start.json()["id"]

    r_ans = client.post(
        f"/api/v1/attempts/{attempt_id}/answers",
        json={"question_id": mcq_id, "selected_option": "B", "response_time_ms": 1500},
        headers=headers_a,
    )
    assert r_ans.status_code == 201
    assert r_ans.json()["is_correct"] is True

    r_sub = client.post(f"/api/v1/attempts/{attempt_id}/submit", headers=headers_a)
    assert r_sub.status_code == 200
    assert r_sub.json()["total_score"] == 4.0
    assert r_sub.json()["percentage"] == 100.0

    # 2. Read own attempt & telemetry
    assert client.get(f"/api/v1/attempts/{attempt_id}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/students/{sid_a}/learning-events", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/students/{sid_a}/performance", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/students/{sid_a}/topics/{topic_id}/performance", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/students/{sid_a}/forgetting-signals", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/students/{sid_a}/revision-plan", headers=headers_a).status_code == 200

    # 3. Read own adaptive analytics
    assert client.get(f"/api/v1/adaptive/progress/{sid_a}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/adaptive/knowledge-profile/{sid_a}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/adaptive/gamification/{sid_a}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/adaptive/revision-plan/{sid_a}", headers=headers_a).status_code == 200


# =====================================================================
# D. Role Enforcement & E. Public Curriculum / Auth Regression
# =====================================================================

def test_role_enforcement_and_public_regression(client, auth_context):
    headers_a = auth_context["student_a"]["headers"]
    headers_teacher = auth_context["teacher_headers"]
    headers_admin = auth_context["admin_headers"]
    sid_a = auth_context["prof_a"].id

    # Student cannot access teacher/reviewer-only endpoints
    assert client.get("/api/v1/competitive/review/unverified", headers=headers_a).status_code == 403
    assert client.post(
        "/api/v1/teacher-actions",
        json={"teacher_id": auth_context["teacher_profile"].id, "student_id": sid_a, "action_type": "NOTE", "notes": "hi"},
        headers=headers_a,
    ).status_code == 403

    # Teacher & Admin can access reviewer endpoints
    assert client.get("/api/v1/competitive/review/unverified", headers=headers_teacher).status_code == 200
    assert client.get("/api/v1/competitive/review/unverified", headers=headers_admin).status_code == 200

    # Public curriculum endpoints remain accessible
    assert client.get("/api/v1/standards").status_code == 200
    assert client.get("/api/v1/curriculum/hierarchy").status_code == 200
    assert client.get("/api/v1/competitive/exams").status_code == 200

    # Auth refresh + logout regression (fresh login so shared client cookie jar holds Student A's refresh cookie)
    fresh_login = client.post(
        "/api/v1/auth/login",
        json={"email": "student_a_p11@edunavika.test", "password": "StrongPass123!"},
    )
    assert fresh_login.status_code == 200
    csrf_cookie = fresh_login.cookies.get("edunavika_csrf")
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": csrf_cookie} if csrf_cookie else {},
    )
    assert refresh_res.status_code == 200
    new_csrf = refresh_res.cookies.get("edunavika_csrf") or csrf_cookie
    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": new_csrf} if new_csrf else {},
    )
    assert logout_res.status_code == 200
