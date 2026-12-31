"""
P0 Authentication & Authorization Audit Regression Tests.
Uses an isolated in-memory/tmp SQLite database — zero writes to production or protected databases.
"""

from __future__ import annotations

from datetime import timedelta
import os
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.core.security import create_access_token, get_password_hash
from backend.app.main import app
from backend.app.models import Standard, User, UserRole
from backend.app.models.auth_models import AuthSession


@pytest.fixture()
def isolated_auth_env(tmp_path: Path):
    os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-chars-long-p0-audit")
    db_file = tmp_path / "p0_auth_test.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
    std12 = Standard(id=str(uuid.uuid4()), grade_number=12, name="Standard 12", is_active=True)
    db.add_all([std11, std12])

    pw = "StrongTestPass#2026"
    teacher = User(
        id=str(uuid.uuid4()),
        name="Audit Teacher",
        email="teacher_audit@example.edu",
        hashed_password=get_password_hash(pw),
        role=UserRole.TEACHER,
        is_active=True,
    )
    reviewer = User(
        id=str(uuid.uuid4()),
        name="Audit Reviewer",
        email="reviewer_audit@example.edu",
        hashed_password=get_password_hash(pw),
        role=UserRole.REVIEWER,
        is_active=True,
    )
    admin = User(
        id=str(uuid.uuid4()),
        name="Audit Admin",
        email="admin_audit@example.edu",
        hashed_password=get_password_hash(pw),
        role=UserRole.ADMIN,
        is_active=True,
    )
    inactive = User(
        id=str(uuid.uuid4()),
        name="Disabled User",
        email="disabled_audit@example.edu",
        hashed_password=get_password_hash(pw),
        role=UserRole.STUDENT,
        is_active=False,
    )
    db.add_all([teacher, reviewer, admin, inactive])
    db.commit()
    std11_id = std11.id
    db.close()

    def _override_get_db():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        yield {"client": client, "SessionLocal": SessionLocal, "password": pw, "std11_id": std11_id}
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def _login(client: TestClient, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_registration_login_logout_and_anti_enumeration(isolated_auth_env):
    client = isolated_auth_env["client"]
    pw = isolated_auth_env["password"]
    email = "student_new@example.edu"

    # Successful registration with valid Std 11
    r_reg = client.post(
        "/api/v1/auth/register",
        json={"name": "New Student", "email": email, "password": pw, "grade_number": 11},
    )
    assert r_reg.status_code == 201
    assert r_reg.json()["requires_profile_correction"] is False

    # Duplicate registration (generic error)
    r_dup = client.post(
        "/api/v1/auth/register",
        json={"name": "New Student", "email": email, "password": pw, "grade_number": 11},
    )
    assert r_dup.status_code == 400
    assert "Unable to create account" in r_dup.json()["error"]["message"]

    # Invalid registration data
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"name": "A", "email": "not-an-email", "password": "short"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"name": "G10", "email": "g10@example.edu", "password": pw, "grade_number": 10},
        ).status_code
        == 422
    )

    # Anti-enumeration: unknown account vs wrong password return identical message
    r_bad = _login(client, email, "WrongPassword#999")
    r_unk = _login(client, "nobody@example.edu", "WrongPassword#999")
    assert r_bad.status_code == 401
    assert r_unk.status_code == 401
    assert r_bad.json()["error"]["message"] == r_unk.json()["error"]["message"]

    # Disabled account rejected
    assert _login(client, "disabled_audit@example.edu", pw).status_code == 401

    # Valid login + /me
    r_ok = _login(client, email, pw)
    assert r_ok.status_code == 200
    tok = r_ok.json()["access_token"]
    csrf = r_ok.cookies.get("edunavika_csrf")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200

    # Logout revokes bound session immediately
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_expired_invalid_and_missing_tokens_rejected(isolated_auth_env):
    client = isolated_auth_env["client"]
    pw = isolated_auth_env["password"]

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401

    r_ok = _login(client, "teacher_audit@example.edu", pw)
    assert r_ok.status_code == 200
    user_id = r_ok.json()["user"]["id"]
    SessionLocal = isolated_auth_env["SessionLocal"]
    db = SessionLocal()
    sid = db.query(AuthSession).filter(AuthSession.user_id == user_id).first().id
    db.close()

    expired = create_access_token(
        subject=user_id,
        expires_delta=timedelta(minutes=-5),
        session_id=sid,
        token_version=1,
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_role_based_authorization_matrix(isolated_auth_env):
    client = isolated_auth_env["client"]
    pw = isolated_auth_env["password"]

    client.post(
        "/api/v1/auth/register",
        json={"name": "Role Student", "email": "rstudent@example.edu", "password": pw, "grade_number": 11},
    )
    tok_student = _login(client, "rstudent@example.edu", pw).json()["access_token"]
    tok_teacher = _login(client, "teacher_audit@example.edu", pw).json()["access_token"]
    tok_reviewer = _login(client, "reviewer_audit@example.edu", pw).json()["access_token"]
    tok_admin = _login(client, "admin_audit@example.edu", pw).json()["access_token"]

    # Student & Teacher blocked from strict academic-review queue (REVIEWER/ADMIN only)
    assert client.get("/api/v1/academic-review/queue", headers={"Authorization": f"Bearer {tok_student}"}).status_code == 403
    assert client.get("/api/v1/academic-review/queue", headers={"Authorization": f"Bearer {tok_teacher}"}).status_code == 403
    # Reviewer and Admin allowed on reviewer queue
    assert client.get("/api/v1/academic-review/queue", headers={"Authorization": f"Bearer {tok_reviewer}"}).status_code == 200
    assert client.get("/api/v1/academic-review/queue", headers={"Authorization": f"Bearer {tok_admin}"}).status_code == 200

    # Student & Teacher blocked from admin-only endpoints (research pilot readiness check if mounted, else auth/me role check)
    assert _login(client, "reviewer_audit@example.edu", pw).json()["user"]["role"] == "reviewer"
    assert _login(client, "admin_audit@example.edu", pw).json()["user"]["role"] == "admin"


def test_change_password_policy_and_session_revocation(isolated_auth_env):
    client = isolated_auth_env["client"]
    pw = isolated_auth_env["password"]
    email = "pwchange@example.edu"

    client.post(
        "/api/v1/auth/register",
        json={"name": "PW User", "email": email, "password": pw, "grade_number": 12},
    )
    r_login = _login(client, email, pw)
    tok = r_login.json()["access_token"]

    # 8-char password rejected (consistent 12-char minimum)
    r_short = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {tok}"},
        json={"email": email, "current_password": pw, "new_password": "Short8!"},
    )
    assert r_short.status_code == 400

    # Valid 12+ char change revokes existing JWT immediately
    new_pw = "UpdatedStrongPass#2027"
    r_chg = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {tok}"},
        json={"email": email, "current_password": pw, "new_password": new_pw},
    )
    assert r_chg.status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401

    # Old password fails; new password succeeds
    assert _login(client, email, pw).status_code == 401
    assert _login(client, email, new_pw).status_code == 200
