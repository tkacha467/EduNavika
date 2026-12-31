"""SEC-01 Security Headers, Auth Cache-Control & Cross-Role/Cross-Student Authz Tests."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token, get_password_hash
from backend.app.domain.enums import UserRole
from backend.app.main import app
from backend.app.models import StudentProfile, User


def test_security_headers_and_auth_no_store(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("Permissions-Policy") == "geolocation=(), microphone=(), camera=()"

    auth_res = client.post("/api/v1/auth/login", json={"email": "nobody@example.test", "password": "wrong"})
    assert auth_res.headers.get("Cache-Control") == "no-store"


def test_cross_student_and_cross_role_authorization_enforced(client, db_session):
    s1 = User(
        id=str(uuid.uuid4()),
        email=f"sec01_s1_{uuid.uuid4().hex[:6]}@edunavika.local",
        hashed_password=get_password_hash("Student@12345"),
        name="Sec Student One",
        role=UserRole.STUDENT,
        is_active=True,
    )
    s2 = User(
        id=str(uuid.uuid4()),
        email=f"sec01_s2_{uuid.uuid4().hex[:6]}@edunavika.local",
        hashed_password=get_password_hash("Student@12345"),
        name="Sec Student Two",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([s1, s2])
    db_session.flush()
    db_session.add_all([
        StudentProfile(user_id=s1.id, preferred_language="en"),
        StudentProfile(user_id=s2.id, preferred_language="en"),
    ])
    db_session.commit()

    login_res = client.post("/api/v1/auth/login", json={"email": s1.email, "password": "Student@12345"})
    assert login_res.status_code == 200
    s1_token = login_res.json()["access_token"]

    # Student 1 cannot read Student 2's revision plan or progress (IDOR blocked)
    rev_res = client.get(
        f"/api/v1/adaptive/revision-plan/{s2.id}",
        headers={"Authorization": f"Bearer {s1_token}"},
    )
    assert rev_res.status_code == 403

    prog_res = client.get(
        f"/api/v1/adaptive/progress/{s2.id}",
        headers={"Authorization": f"Bearer {s1_token}"},
    )
    assert prog_res.status_code == 403

    # Student 1 cannot access reviewer or teacher endpoints
    review_res = client.get(
        "/api/v1/academic-review/queue",
        headers={"Authorization": f"Bearer {s1_token}"},
    )
    assert review_res.status_code == 403

    teacher_res = client.get(
        "/api/v1/teacher/my-cohorts",
        headers={"Authorization": f"Bearer {s1_token}"},
    )
    assert teacher_res.status_code == 403
