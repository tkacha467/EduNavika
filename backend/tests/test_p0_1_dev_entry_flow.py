"""
P0.1 End-to-End Development Database & Authentication Entry-Flow Tests.
Tests against isolated tmp SQLite clones — zero writes to protected DBs.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sqlite3

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models import Standard, StudentProfile, User
from backend.scripts.init_dev_db import init_and_seed_dev_db


def _make_seeded_dev_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "dev_entry.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    engine.dispose()

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DEV_STUDENT_PASSWORD", "DevStudentPass#2026!")
    monkeypatch.setenv("DEV_TEACHER_PASSWORD", "DevTeacherPass#2026!")
    monkeypatch.setenv("DEV_REVIEWER_PASSWORD", "DevReviewerPass#2026!")
    monkeypatch.setenv("DEV_ADMIN_PASSWORD", "DevAdminPass#2026!")

    r1 = init_and_seed_dev_db(db_file)
    assert r1 == {"standards_added": 3, "users_added": 4, "profiles_added": 2}
    # Idempotent Run 2
    r2 = init_and_seed_dev_db(db_file)
    assert r2 == {"standards_added": 0, "users_added": 0, "profiles_added": 0}
    return db_file


@pytest.mark.parametrize(
    "protected_path",
    [
        "D:/EduNavika/edunavika.db",
        "D:/EduNavika/data/edunavika_runtime.db",
        "D:/EduNavika/data/ce3b_staging.db",
    ],
)
def test_init_dev_db_refuses_protected_databases(protected_path: str) -> None:
    with pytest.raises(PermissionError, match="protected database"):
        init_and_seed_dev_db(Path(protected_path))


def test_full_entry_flow_signup_onboarding_logout_and_restart_persistence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = _make_seeded_dev_db(tmp_path, monkeypatch)
    persistent_secret = "persistent-dev-secret-at-least-32-chars-0123456789"
    monkeypatch.setattr(settings, "SECRET_KEY", persistent_secret)

    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def _override_db():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    try:
        # 1. Login with documented dev student account
        r_dev_login = client.post(
            "/api/v1/auth/login",
            json={"email": "dev.student@edunavika.local", "password": os.environ["DEV_STUDENT_PASSWORD"]},
        )
        assert r_dev_login.status_code == 200
        assert r_dev_login.json()["user"]["grade_number"] == 11
        dev_tok = r_dev_login.json()["access_token"]
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {dev_tok}"}).status_code == 200

        # 2. Register new student + duplicate rejected + wrong pw rejected
        new_email = "fresh_student@example.edu"
        new_pw = "FreshStudentPass#2026!"
        r_reg = client.post(
            "/api/v1/auth/register",
            json={"name": "Fresh Student", "email": new_email, "password": new_pw},
        )
        assert r_reg.status_code == 201
        assert r_reg.json()["requires_profile_correction"] is True

        r_dup = client.post(
            "/api/v1/auth/register",
            json={"name": "Fresh Student", "email": new_email, "password": new_pw},
        )
        assert r_dup.status_code == 400

        assert (
            client.post("/api/v1/auth/login", json={"email": new_email, "password": "WrongPassword#99"}).status_code
            == 401
        )

        # 3. Auto-login after registration
        r_login = client.post("/api/v1/auth/login", json={"email": new_email, "password": new_pw})
        assert r_login.status_code == 200
        tok = r_login.json()["access_token"]
        csrf = r_login.cookies.get("edunavika_csrf")

        # 4. Onboarding with Standard 11 and then Standard 12 (verify DB state!)
        r_s11 = client.post(
            "/api/v1/auth/profile/standard",
            json={"grade_number": 11},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert r_s11.status_code == 200
        assert r_s11.json()["grade_number"] == 11
        assert r_s11.json()["in_supported_scope"] is True

        r_s12 = client.post(
            "/api/v1/auth/profile/standard",
            json={"grade_number": 12},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert r_s12.status_code == 200
        assert r_s12.json()["grade_number"] == 12

        with SessionLocal() as db:
            u = db.query(User).filter(User.email == new_email).first()
            assert u is not None
            prof = db.query(StudentProfile).filter(StudentProfile.user_id == u.id).first()
            assert prof is not None and prof.standard_id is not None
            std = db.query(Standard).filter(Standard.id == prof.standard_id).first()
            assert std is not None and std.grade_number == 12

        # 5. Simulate restart: persistent SECRET_KEY keeps existing session valid!
        client_restarted = TestClient(app)
        assert (
            client_restarted.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
        )
        assert (
            client_restarted.post(
                "/api/v1/auth/login",
                json={"email": "dev.reviewer@edunavika.local", "password": os.environ["DEV_REVIEWER_PASSWORD"]},
            ).json()["user"]["role"]
            == "reviewer"
        )
        assert (
            client_restarted.post(
                "/api/v1/auth/login",
                json={"email": "dev.admin@edunavika.local", "password": os.environ["DEV_ADMIN_PASSWORD"]},
            ).json()["user"]["role"]
            == "admin"
        )

        # 6. Logout revokes session immediately
        r_out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
        assert r_out.status_code == 200
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_demo_db_init_idempotent_login_and_onboarding_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify isolated demo DB initialization seeds active standards & all 4 roles idempotently."""
    db_file = tmp_path / "isolated_demo_check.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("ENV", "demo")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("SECRET_KEY", "sync03-isolated-secret-key-0123456789abcdef0123456789")
    monkeypatch.setenv("DEV_STUDENT_PASSWORD", "StudentPass!2026")
    monkeypatch.setenv("DEV_TEACHER_PASSWORD", "TeacherPass!2026")
    monkeypatch.setenv("DEV_REVIEWER_PASSWORD", "ReviewerPass!2026")
    monkeypatch.setenv("DEV_ADMIN_PASSWORD", "AdminPass!2026")

    from backend.scripts.init_dev_db import init_and_seed_dev_db

    # Initialize schema on isolated temp DB via SQLAlchemy metadata
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    engine.dispose()

    # Run twice to verify idempotency and user preservation
    init_and_seed_dev_db(db_file)
    init_and_seed_dev_db(db_file)

    conn = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
    try:
        grades = sorted(r[0] for r in conn.execute("SELECT grade_number FROM standards WHERE is_active=1"))
        roles = {r[0] for r in conn.execute("SELECT role FROM users WHERE is_active=1")}
        emails = {r[0] for r in conn.execute("SELECT email FROM users WHERE is_active=1")}
    finally:
        conn.close()

    assert {11, 12}.issubset(set(grades))
    assert {"STUDENT", "TEACHER", "REVIEWER", "ADMIN"}.issubset(roles)
    assert len(emails) >= 4


@pytest.mark.local_database
def test_real_demo_db_clone_login_and_onboarding_ready(tmp_path: Path) -> None:
    """Optional real-DB check: only runs when EDUNAVIKA_DEMO_DB_PATH is explicitly configured."""
    raw_demo_db = os.environ.get("EDUNAVIKA_DEMO_DB_PATH", "").strip()
    if not raw_demo_db:
        pytest.skip("EDUNAVIKA_DEMO_DB_PATH not configured; real demo DB check skipped (portable isolation).")
    demo_db = Path(raw_demo_db)
    if not demo_db.exists():
        pytest.skip(f"Configured demo DB does not exist: {demo_db}")
    clone = tmp_path / "demo_clone.db"
    shutil.copy2(demo_db, clone)
    c = sqlite3.connect(f"file:{clone.as_posix()}?mode=ro", uri=True)
    try:
        grades = sorted(r[0] for r in c.execute("SELECT grade_number FROM standards WHERE is_active=1"))
        roles = {r[0] for r in c.execute("SELECT role FROM users WHERE is_active=1")}
    finally:
        c.close()
    assert {11, 12}.issubset(set(grades))
    assert {"STUDENT", "TEACHER", "REVIEWER", "ADMIN"}.issubset(roles)
