"""ED-ARCH-01: Production CORS, CSRF, Logout, and Development Fixture Isolation tests."""
from __future__ import annotations

import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings, _DEV_DEFAULT_CORS_ORIGINS
from backend.app.main import app


VALID_SECRET = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
PG_URL = "postgresql+psycopg://app:secret@db.internal:5432/edunavika"


def test_cors_development_defaults() -> None:
    s = Settings(ENV="development", SECRET_KEY=VALID_SECRET)
    assert s.BACKEND_CORS_ORIGINS == _DEV_DEFAULT_CORS_ORIGINS
    assert "http://localhost:3000" in s.BACKEND_CORS_ORIGINS


def test_cors_explicit_isolated_e2e_configuration() -> None:
    s = Settings(
        ENV="testing",
        SECRET_KEY=VALID_SECRET,
        BACKEND_CORS_ORIGINS=["http://127.0.0.1:3015"],
    )
    assert s.BACKEND_CORS_ORIGINS == ["http://127.0.0.1:3015"]


def test_cors_production_missing_origins_fails_closed() -> None:
    s = Settings(
        ENV="production",
        SECRET_KEY=VALID_SECRET,
        DATABASE_URL=PG_URL,
    )
    assert s.BACKEND_CORS_ORIGINS == []


def test_cors_production_approved_origins() -> None:
    s = Settings(
        ENV="production",
        SECRET_KEY=VALID_SECRET,
        DATABASE_URL=PG_URL,
        BACKEND_CORS_ORIGINS=["https://app.edunavika.org"],
    )
    assert s.BACKEND_CORS_ORIGINS == ["https://app.edunavika.org"]


def test_cors_production_rejects_loopback_and_wildcard() -> None:
    with pytest.raises(ValueError, match="loopback"):
        Settings(
            ENV="production",
            SECRET_KEY=VALID_SECRET,
            DATABASE_URL=PG_URL,
            BACKEND_CORS_ORIGINS=["http://localhost:3000"],
        )
    with pytest.raises(ValueError, match="Wildcard"):
        Settings(
            ENV="production",
            SECRET_KEY=VALID_SECRET,
            DATABASE_URL=PG_URL,
            BACKEND_CORS_ORIGINS=["*"],
        )
    with pytest.raises(ValueError, match="Wildcard"):
        Settings(
            ENV="development",
            SECRET_KEY=VALID_SECRET,
            BACKEND_CORS_ORIGINS=["*"],
        )


def test_cors_and_csrf_runtime_rejection_and_logout(db_session, monkeypatch: pytest.MonkeyPatch) -> None:
    import uuid
    from backend.app.core import config as cfg
    from backend.app.core.database import get_db
    from backend.app.core.security import get_password_hash
    from backend.app.models.core_models import User, StudentProfile, UserRole

    uid = str(uuid.uuid4())
    email = f"cors_csrf_{uid[:8]}@edunavika.test"
    pw = "TestPassword1234!"
    u = User(id=uid, name="CORS CSRF Student", email=email, hashed_password=get_password_hash(pw), role=UserRole.STUDENT, is_active=True)
    db_session.add(u)
    db_session.flush()
    db_session.add(StudentProfile(user_id=uid))
    db_session.commit()

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(cfg.settings, "BACKEND_CORS_ORIGINS", ["https://app.edunavika.org"])
    try:
        with TestClient(app) as client:
            # Unexpected cross-origin preflight/GET should not echo Access-Control-Allow-Origin
            resp = client.get("/health", headers={"Origin": "https://evil.example.com"})
            assert resp.status_code == 200
            assert "access-control-allow-origin" not in {k.lower() for k in resp.headers.keys()}

            # Login to obtain refresh + CSRF cookies
            login_resp = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": pw},
            )
            assert login_resp.status_code == 200
            csrf_token = client.cookies.get("edunavika_csrf")
            assert csrf_token

            # Untrusted Origin on CSRF-protected logout must be rejected (403)
            bad_origin = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "https://evil.example.com", "X-CSRF-Token": csrf_token},
            )
            assert bad_origin.status_code == 403

            # Missing CSRF header must be rejected (403)
            no_csrf = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "https://app.edunavika.org"},
            )
            assert no_csrf.status_code == 403

            # Valid trusted Origin + valid CSRF token succeeds
            ok_logout = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "https://app.edunavika.org", "X-CSRF-Token": csrf_token},
            )
            assert ok_logout.status_code == 200
            assert ok_logout.json().get("success") is True
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_allow_dev_demo_fixtures_path_and_alias_hardening(tmp_path: Path) -> None:
    # Default is False
    assert Settings(ENV="development", SECRET_KEY=VALID_SECRET).ALLOW_DEV_DEMO_FIXTURES is False

    # Rejected on relative traversal alias to runtime DB
    with pytest.raises(ValueError, match="protected"):
        Settings(
            ENV="demo",
            SECRET_KEY=VALID_SECRET,
            DATABASE_URL="sqlite:///./data/../data/edunavika_runtime.db",
            ALLOW_DEV_DEMO_FIXTURES=True,
        )

    # Rejected on protected staging DB filename
    with pytest.raises(ValueError, match="protected"):
        Settings(
            ENV="demo",
            SECRET_KEY=VALID_SECRET,
            DATABASE_URL="sqlite:///./data/recovery/validated/nl03r/ce3b_staging_reconstructed.db",
            ALLOW_DEV_DEMO_FIXTURES=True,
        )

    # Rejected on PostgreSQL
    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            ENV="demo",
            SECRET_KEY=VALID_SECRET,
            DATABASE_URL=PG_URL,
            ALLOW_DEV_DEMO_FIXTURES=True,
        )

    # Symlink to protected runtime DB (if OS allows symlink creation in tmp_path)
    runtime_db = Path(__file__).resolve().parents[2] / "data" / "edunavika_runtime.db"
    link_path = tmp_path / "alias_demo.db"
    try:
        os.symlink(runtime_db, link_path)
        with pytest.raises(ValueError, match="protected"):
            Settings(
                ENV="demo",
                SECRET_KEY=VALID_SECRET,
                DATABASE_URL=f"sqlite:///{link_path.as_posix()}",
                ALLOW_DEV_DEMO_FIXTURES=True,
            )
    except (OSError, NotImplementedError):
        pass

    # Explicit cross-platform protected filename checks (POSIX and Windows separators)
    for protected_url in (
        "sqlite:///tmp/edunavika_runtime.db",
        r"sqlite:///D:\EduNavika\data\edunavika_runtime.db",
    ):
        with pytest.raises(ValueError, match="protected"):
            Settings(
                ENV="demo",
                SECRET_KEY=VALID_SECRET,
                DATABASE_URL=protected_url,
                ALLOW_DEV_DEMO_FIXTURES=True,
            )

    # Positive verification on disposable demo DB
    ok = Settings(
        ENV="demo",
        SECRET_KEY=VALID_SECRET,
        DATABASE_URL="sqlite:///./data/demo/edunavika_release_candidate.db",
        ALLOW_DEV_DEMO_FIXTURES=True,
    )
    assert ok.ALLOW_DEV_DEMO_FIXTURES is True
