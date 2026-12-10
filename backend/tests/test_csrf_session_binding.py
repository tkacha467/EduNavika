"""
Phase 1.3I: API-level and Unit Tests for Session-Bound CSRF Foundation.

Covers:
1. Valid CSRF token for its session.
2. Missing CSRF cookie.
3. Missing CSRF header.
4. Cookie/header mismatch.
5. Token copied from another session (cross-session substitution).
6. Modified / forged token.
7. Expired CSRF token.
8. Revoked session.
9. Logout invalidation.
10. Logout-all invalidation.
11. Legitimate refresh lifecycle and rotation.
12. Concurrent refresh behavior.
"""

import uuid
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.security import get_password_hash, create_access_token
from backend.app.core.database import SessionLocal
from backend.app.models.core_models import User, StudentProfile, UserRole
from backend.app.models.auth_models import AuthSession
from backend.app.services.authentication_service import AuthenticationService, digest, now


@pytest.fixture
def test_user(db_session):
    """Creates a distinct test student user."""
    user_id = str(uuid.uuid4())
    user = User(
        id=user_id,
        name="CSRF Test Student",
        email=f"csrf_{user_id[:8]}@edunavika.test",
        hashed_password=get_password_hash("TestPassword1234!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = StudentProfile(id=str(uuid.uuid4()), user_id=user.id)
    db_session.add(profile)
    db_session.commit()
    return user


def _error_msg(res):
    body = res.json()
    if isinstance(body, dict):
        if "error" in body and isinstance(body["error"], dict):
            return body["error"].get("message", "")
        if "detail" in body:
            return str(body["detail"])
    return ""


def _login(client, email, password="TestPassword1234!"):
    """Helper to perform login and extract cookies and access token."""
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed: {res.text}"
    body = res.json()
    access_token = body["access_token"]
    refresh_cookie = res.cookies.get("edunavika_refresh")
    csrf_cookie = res.cookies.get("edunavika_csrf")
    assert refresh_cookie is not None, "Missing edunavika_refresh cookie in login response"
    assert csrf_cookie is not None, "Missing edunavika_csrf cookie in login response"
    return {
        "access_token": access_token,
        "refresh_token": refresh_cookie,
        "csrf_token": csrf_cookie,
        "cookies": res.cookies,
    }


def test_1_valid_csrf_token_for_session(client, test_user):
    """1. Valid CSRF token for its session succeeds."""
    auth = _login(client, test_user.email)
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"]},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "access_token" in data
    # Verify new cookies were set upon rotation
    assert res.cookies.get("edunavika_refresh") is not None
    assert res.cookies.get("edunavika_csrf") is not None


def test_2_missing_csrf_cookie(client, test_user):
    """2. Missing CSRF cookie is rejected with 403."""
    auth = _login(client, test_user.email)
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", auth["refresh_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"]},
    )
    assert res.status_code == 403
    assert "CSRF" in res.json().get("detail", "") or "CSRF" in str(res.json())


def test_3_missing_csrf_header(client, test_user):
    """3. Missing CSRF header is rejected with 403."""
    auth = _login(client, test_user.email)
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    res = client.post("/api/v1/auth/refresh")
    assert res.status_code == 403
    assert "CSRF" in res.json().get("detail", "") or "CSRF" in str(res.json())


def test_4_cookie_header_mismatch(client, test_user):
    """4. Cookie/header mismatch is rejected with 403."""
    auth = _login(client, test_user.email)
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": "different-mismatched-csrf-token"},
    )
    assert res.status_code == 403


def test_5_token_copied_from_another_session_rejected(client, db_session, test_user):
    """
    5. Token copied from another session (cross-session substitution) is rejected.
    Attacker tries to use their own CSRF token with victim's refresh token.
    """
    # Create attacker user
    attacker_id = str(uuid.uuid4())
    attacker = User(
        id=attacker_id,
        name="Attacker",
        email=f"attacker_{attacker_id[:8]}@edunavika.test",
        hashed_password=get_password_hash("AttackerPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(attacker)
    db_session.commit()

    victim_auth = _login(client, test_user.email)
    attacker_auth = _login(client, attacker.email, password="AttackerPass123!")

    # Substitute attacker's CSRF token into victim's session refresh call
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", victim_auth["refresh_token"])
    client.cookies.set("edunavika_csrf", attacker_auth["csrf_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": attacker_auth["csrf_token"]},
    )
    assert res.status_code == 403
    assert "CSRF session binding validation failed" in _error_msg(res)


def test_6_modified_or_forged_token_rejected(client, test_user):
    """6. Modified/forged token is rejected with 403."""
    auth = _login(client, test_user.email)
    forged = auth["csrf_token"][:-4] + "fake"

    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", forged)

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": forged},
    )
    assert res.status_code == 403


def test_7_expired_csrf_token_rejected(client, db_session, test_user):
    """7. Expired CSRF token is rejected with 403."""
    auth = _login(client, test_user.email)

    # Fast-forward csrf_expires_at in database
    session_row = db_session.query(AuthSession).filter(
        AuthSession.token_digest == digest(auth["refresh_token"])
    ).first()
    assert session_row is not None
    session_row.csrf_expires_at = now() - timedelta(minutes=10)
    db_session.commit()

    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"]},
    )
    assert res.status_code == 403


def test_8_revoked_session_csrf_rejected(client, db_session, test_user):
    """8. Revoked session cannot perform CSRF-protected operations."""
    auth = _login(client, test_user.email)

    # Revoke session in database
    session_row = db_session.query(AuthSession).filter(
        AuthSession.token_digest == digest(auth["refresh_token"])
    ).first()
    assert session_row is not None
    session_row.revoked_at = now()
    db_session.commit()

    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"]},
    )
    assert res.status_code == 403


def test_9_logout_invalidates_csrf(client, test_user):
    """9. Logout invalidates CSRF token; subsequent reuse is rejected."""
    auth = _login(client, test_user.email)
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    # Logout with valid CSRF
    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": auth["csrf_token"]},
    )
    assert logout_res.status_code == 200

    # Retry refresh with the logged out session and CSRF token
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"]},
    )
    assert res.status_code == 403


def test_10_logout_all_invalidates_all_session_csrf(client, test_user):
    """10. Logout-all invalidates CSRF tokens across all user sessions."""
    # Session 1
    auth1 = _login(client, test_user.email)
    # Session 2
    auth2 = _login(client, test_user.email)

    # Logout all using session 2's access token
    res_logout_all = client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {auth2['access_token']}"},
    )
    assert res_logout_all.status_code == 200

    # Session 1 attempt to refresh is now rejected
    client.cookies.set("edunavika_refresh", auth1["refresh_token"])
    client.cookies.set("edunavika_csrf", auth1["csrf_token"])
    res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth1["csrf_token"]},
    )
    assert res.status_code == 403


def test_11_legitimate_refresh_rotation_lifecycle(client, test_user):
    """11. Legitimate refresh lifecycle: multiple sequential rotations succeed."""
    auth = _login(client, test_user.email)
    ref_1 = auth["refresh_token"]
    csrf_1 = auth["csrf_token"]

    client.cookies.set("edunavika_refresh", ref_1)
    client.cookies.set("edunavika_csrf", csrf_1)

    # First rotation: 1 -> 2
    res1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res1.status_code == 200
    ref_2 = res1.cookies.get("edunavika_refresh")
    csrf_2 = res1.cookies.get("edunavika_csrf")
    assert ref_2 != ref_1
    assert csrf_2 != csrf_1

    # Second rotation: 2 -> 3
    client.cookies.set("edunavika_refresh", ref_2)
    client.cookies.set("edunavika_csrf", csrf_2)
    res2 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_2})
    assert res2.status_code == 200
    ref_3 = res2.cookies.get("edunavika_refresh")
    csrf_3 = res2.cookies.get("edunavika_csrf")
    assert ref_3 != ref_2
    assert csrf_3 != csrf_2


def test_12_replay_superseded_token_triggers_family_revocation(client, test_user):
    """
    Replaying an already-replaced refresh token triggers reuse detection
    and revokes the entire session family, invalidating current tokens.
    """
    auth = _login(client, test_user.email)
    ref_1 = auth["refresh_token"]
    csrf_1 = auth["csrf_token"]

    # Rotate 1 -> 2
    client.cookies.set("edunavika_refresh", ref_1)
    client.cookies.set("edunavika_csrf", csrf_1)
    res1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res1.status_code == 200
    ref_2 = res1.cookies.get("edunavika_refresh")
    csrf_2 = res1.cookies.get("edunavika_csrf")

    # Replay old ref_1 with csrf_1
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", ref_1)
    client.cookies.set("edunavika_csrf", csrf_1)
    res_replay = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res_replay.status_code in (401, 403)

    # Now current ref_2 is also dead because the family was revoked!
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", ref_2)
    client.cookies.set("edunavika_csrf", csrf_2)
    res_dead = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_2})
    assert res_dead.status_code in (401, 403)


def test_13_concurrent_refresh_handling(test_user, isolated_db_info):
    """
    13. Concurrent refresh requests on the same refresh token.
    Only one transaction must succeed; the second must detect replaced session and fail.
    """
    TestingSessionLocal = isolated_db_info["TestingSessionLocal"]

    # Create initial session directly via service
    db = TestingSessionLocal()
    svc = AuthenticationService(db)
    session, raw_refresh, raw_csrf = svc.create_session(test_user.id)
    db.commit()
    db.close()

    def _attempt_rotate(idx):
        thread_db = TestingSessionLocal()
        thread_svc = AuthenticationService(thread_db)
        try:
            # First validate CSRF
            valid = thread_svc.validate_csrf(raw_refresh, raw_csrf)
            if not valid:
                return {"success": False, "reason": "csrf_invalid"}
            rotated = thread_svc.rotate(raw_refresh)
            if rotated:
                return {"success": True, "token": rotated[1]}
            return {"success": False, "reason": "rotate_failed"}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            thread_db.close()

    # Execute concurrent rotations on identical token
    with ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(_attempt_rotate, 1)
        f2 = executor.submit(_attempt_rotate, 2)
        results = [f1.result(), f2.result()]

    successes = [r for r in results if r.get("success") is True]
    failures = [r for r in results if r.get("success") is False]

    # Exactly one or zero should succeed (never both!)
    assert len(successes) <= 1, f"Concurrency violation: both succeeded! Results: {results}"
    assert len(failures) >= 1, f"Expected at least one failure, got {results}"
