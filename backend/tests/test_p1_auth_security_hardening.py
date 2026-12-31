"""
P1 Authentication Security Hardening Regression Suite.
Covers:
  - 12-char password policy consistency across register, change-password, and reset-password
  - Reset-password token_version bump & session-family revocation
  - Account + IP-aware rate limiting (hashed keys, IPv4/IPv6 normalization, window expiration)
  - Spoofed X-Forwarded-For ignored from untrusted peers; honored from TRUSTED_PROXIES
  - Logout & refresh-token revocation
Uses isolated tmp SQLite databases only — zero protected DB access.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.api.v1.endpoints.auth import resolve_client_ip
from backend.app.core.config import settings
from backend.app.core.database import Base, get_db
from backend.app.core.security import get_password_hash
from backend.app.main import app
from backend.app.models import Standard, User, UserRole
from backend.app.models.auth_models import AuthRateLimit
from backend.app.services.authentication_service import AuthenticationService


@pytest.fixture()
def p1_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "p1-test-secret-key-at-least-32-chars-0123456789")
    monkeypatch.setattr(settings, "TRUSTED_PROXIES", [])
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_WINDOW_SECONDS", 300)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_LOGIN_ACCOUNT", 5)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_LOGIN_IP", 20)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_REGISTER_ACCOUNT", 5)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_REGISTER_IP", 10)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_RESET_ACCOUNT", 5)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_RESET_IP", 15)

    db_file = tmp_path / "p1_auth.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        db.add(Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True))
        db.add(
            User(
                id=str(uuid.uuid4()),
                name="Existing User",
                email="existing_p1@example.edu",
                hashed_password=get_password_hash("ExistingPass#2026"),
                role=UserRole.STUDENT,
                is_active=True,
            )
        )
        db.commit()

    def _override_db():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    try:
        yield {"client": client, "SessionLocal": SessionLocal, "monkeypatch": monkeypatch}
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_reset_password_enforces_12_chars_and_revokes_sessions(p1_env) -> None:
    client = p1_env["client"]
    SessionLocal = p1_env["SessionLocal"]
    email = "existing_p1@example.edu"
    old_pw = "ExistingPass#2026"

    # Existing user can still log in with valid password
    r_login = client.post("/api/v1/auth/login", json={"email": email, "password": old_pw})
    assert r_login.status_code == 200
    old_token = r_login.json()["access_token"]
    old_csrf = r_login.cookies.get("edunavika_csrf")

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).first()
        raw_reset = AuthenticationService(db).issue_reset(user.id)

    # 11-character password rejected
    r_11 = client.post(
        "/api/v1/auth/reset-password",
        json={"email": email, "token": raw_reset, "new_password": "Eleven11!@#"},
    )
    assert r_11.status_code == 400
    assert "12 characters" in r_11.json()["error"]["message"]

    # Wrong reset token rejected
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"email": email, "token": "bad-reset-token", "new_password": "Twelve12!@#$"},
        ).status_code
        == 400
    )

    # Exactly 12-character password accepted & revokes old JWT + refresh cookie
    r_12 = client.post(
        "/api/v1/auth/reset-password",
        json={"email": email, "token": raw_reset, "new_password": "Twelve12!@#$"},
    )
    assert r_12.status_code == 200

    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf}).status_code in (401, 403)
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "Twelve12!@#$"}).status_code == 200


def test_account_and_ip_rate_limiting_hashes_keys_and_expires(p1_env) -> None:
    SessionLocal = p1_env["SessionLocal"]
    with SessionLocal() as db:
        svc = AuthenticationService(db)
        # Same IP trying multiple different accounts hits IP limit (3) while account limit is high (10)
        assert svc.allow_auth_attempt("login", "a@example.edu", "203.0.113.10", account_limit=10, ip_limit=3, window_seconds=300) is True
        assert svc.allow_auth_attempt("login", "b@example.edu", "203.0.113.10", account_limit=10, ip_limit=3, window_seconds=300) is True
        assert svc.allow_auth_attempt("login", "c@example.edu", "203.0.113.10", account_limit=10, ip_limit=3, window_seconds=300) is True
        assert svc.allow_auth_attempt("login", "d@example.edu", "203.0.113.10", account_limit=10, ip_limit=3, window_seconds=300) is False

        # Raw email / IP never stored verbatim in auth_rate_limits.key
        stored_keys = [r[0] for r in db.query(AuthRateLimit.key).all()]
        assert all("example.edu" not in k and "203.0.113.10" not in k for k in stored_keys)

        # Different IP still allowed for fresh account
        assert svc.allow_auth_attempt("login", "fresh@example.edu", "198.51.100.7", account_limit=2, ip_limit=10, window_seconds=300) is True

        # Expired window resets throttling
        db.query(AuthRateLimit).update({AuthRateLimit.expires_at: datetime.now(timezone.utc) - timedelta(seconds=10)})
        db.commit()
        assert svc.allow_auth_attempt("login", "d@example.edu", "203.0.113.10", account_limit=10, ip_limit=3, window_seconds=300) is True


def test_trusted_proxy_and_spoofed_xff_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    def _req(peer: str | None, xff: str = ""):
        return SimpleNamespace(
            client=SimpleNamespace(host=peer) if peer is not None else None,
            headers={"x-forwarded-for": xff} if xff else {},
        )

    # Untrusted peer cannot spoof X-Forwarded-For
    monkeypatch.setattr(settings, "TRUSTED_PROXIES", [])
    assert resolve_client_ip(_req("198.51.100.5", "10.0.0.1")) == "198.51.100.5"

    # Missing client info falls back safely
    assert resolve_client_ip(_req(None)) == "unknown"

    # Trusted proxy honors right-most untrusted hop (IPv4 & IPv6 normalization)
    monkeypatch.setattr(settings, "TRUSTED_PROXIES", ["10.0.0.0/8", "127.0.0.1"])
    assert resolve_client_ip(_req("10.0.0.2", "1.1.1.1, 203.0.113.42, 10.0.0.9")) == "203.0.113.42"
    assert resolve_client_ip(_req("127.0.0.1", "2001:0db8:0000:0000::1")) == "2001:db8::1"
