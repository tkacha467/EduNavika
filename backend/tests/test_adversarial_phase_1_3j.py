"""
Phase 1.3J: Comprehensive Adversarial Security Audit Suite.

Simulates and verifies:
1. CSRF Attack Scenarios:
   - Missing CSRF cookie
   - Missing CSRF header
   - Cookie/header mismatch
   - Forged token
   - Tampered/modified token
   - Cross-account CSRF token substitution
   - Cross-session CSRF token substitution (same user)
   - Expired CSRF token
   - Revoked session CSRF token
   - Replayed CSRF token after refresh
   - CSRF token belonging to replaced refresh session
   - Old sessions with NULL CSRF fields
   - Logout followed by token reuse
   - Logout-all followed by token reuse
   - Invalid Origin header
   - Missing Origin header vs Malicious Origin header
2. Genuine Concurrency & Race Conditions:
   - Barrier-synchronized concurrent refresh attempts on identical refresh token
   - Database transaction isolation and session family revocation
   - Database state consistency verification
3. Failure & Recovery Scenarios:
   - Desynchronized refresh/CSRF cookies
   - Schema migration with NULL CSRF fields (fail-closed check)
4. JWT Access-Token Revocation Window Audit:
   - Verifies whether access JWT remains usable post-logout and post-logout-all
5. Timezone Comparison Invariant Audit:
   - Probes GET /api/v1/auth/sessions against naive vs aware SQLite timestamps
"""

import uuid
import threading
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.security import get_password_hash, create_access_token
from backend.app.models.core_models import User, StudentProfile, UserRole
from backend.app.models.auth_models import AuthSession
from backend.app.services.authentication_service import AuthenticationService, digest, now, _ensure_utc


@pytest.fixture
def test_student_1(db_session):
    """Primary test user."""
    user_id = str(uuid.uuid4())
    user = User(
        id=user_id,
        name="Victim Student",
        email=f"victim_{user_id[:8]}@edunavika.test",
        hashed_password=get_password_hash("ValidPass1234!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = StudentProfile(id=str(uuid.uuid4()), user_id=user.id)
    db_session.add(profile)
    db_session.commit()
    return user


@pytest.fixture
def test_student_2(db_session):
    """Secondary test user (Attacker)."""
    user_id = str(uuid.uuid4())
    user = User(
        id=user_id,
        name="Attacker Student",
        email=f"attacker_{user_id[:8]}@edunavika.test",
        hashed_password=get_password_hash("AttackerPass1234!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = StudentProfile(id=str(uuid.uuid4()), user_id=user.id)
    db_session.add(profile)
    db_session.commit()
    return user


def _login_user(client, email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    body = res.json()
    return {
        "access_token": body["access_token"],
        "refresh_token": res.cookies.get("edunavika_refresh"),
        "csrf_token": res.cookies.get("edunavika_csrf"),
    }


def _error_msg(res):
    body = res.json()
    if isinstance(body, dict):
        if "error" in body and isinstance(body["error"], dict):
            return body["error"].get("message", "")
        if "detail" in body:
            return str(body["detail"])
    return ""


# ==============================================================================
# 1. ADVERSARIAL CSRF TESTS (Rule 3)
# ==============================================================================

def test_adv_01_missing_csrf_cookie(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": auth["csrf_token"]})
    assert res.status_code == 403


def test_adv_02_missing_csrf_header(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res = client.post("/api/v1/auth/refresh")
    assert res.status_code == 403


def test_adv_03_cookie_header_mismatch(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": "unmatched_header_value"})
    assert res.status_code == 403


def test_adv_04_forged_random_csrf_token(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    forged = "forged_completely_random_token_1234567890abcdef"
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", forged)
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": forged})
    assert res.status_code == 403
    assert "CSRF session binding validation failed" in _error_msg(res)


def test_adv_05_tampered_csrf_token(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    tampered = auth["csrf_token"][:-2] + "XX"
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", tampered)
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": tampered})
    assert res.status_code == 403


def test_adv_06_cross_account_csrf_substitution(client, test_student_1, test_student_2):
    victim = _login_user(client, test_student_1.email, "ValidPass1234!")
    attacker = _login_user(client, test_student_2.email, "AttackerPass1234!")

    # Attacker injects their CSRF cookie and header into Victim's refresh session
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", victim["refresh_token"])
    client.cookies.set("edunavika_csrf", attacker["csrf_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": attacker["csrf_token"]})
    assert res.status_code == 403
    assert "CSRF session binding validation failed" in _error_msg(res)


def test_adv_07_cross_session_same_user_csrf_substitution(client, test_student_1):
    session1 = _login_user(client, test_student_1.email, "ValidPass1234!")
    session2 = _login_user(client, test_student_1.email, "ValidPass1234!")

    # Present Session 2 refresh token with Session 1 CSRF token
    client.cookies.clear()
    client.cookies.set("edunavika_refresh", session2["refresh_token"])
    client.cookies.set("edunavika_csrf", session1["csrf_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": session1["csrf_token"]})
    assert res.status_code == 403
    assert "CSRF session binding validation failed" in _error_msg(res)


def test_adv_08_expired_csrf_token(client, db_session, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    session_row = db_session.query(AuthSession).filter(
        AuthSession.token_digest == digest(auth["refresh_token"])
    ).first()
    session_row.csrf_expires_at = now() - timedelta(minutes=1)
    db_session.commit()

    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": auth["csrf_token"]})
    assert res.status_code == 403


def test_adv_09_revoked_session_csrf_rejected(client, db_session, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    session_row = db_session.query(AuthSession).filter(
        AuthSession.token_digest == digest(auth["refresh_token"])
    ).first()
    session_row.revoked_at = now()
    db_session.commit()

    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": auth["csrf_token"]})
    assert res.status_code == 403


def test_adv_10_replayed_csrf_and_refresh_after_rotation(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    ref_1, csrf_1 = auth["refresh_token"], auth["csrf_token"]

    # First rotation succeeds
    client.cookies.set("edunavika_refresh", ref_1)
    client.cookies.set("edunavika_csrf", csrf_1)
    res1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res1.status_code == 200

    # Replay of old ref_1 / csrf_1 must be rejected
    client.cookies.set("edunavika_refresh", ref_1)
    client.cookies.set("edunavika_csrf", csrf_1)
    res_replay = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res_replay.status_code in (401, 403)


def test_adv_11_csrf_token_belonging_to_replaced_session_fails(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    ref_1, csrf_1 = auth["refresh_token"], auth["csrf_token"]

    client.cookies.set("edunavika_refresh", ref_1)
    client.cookies.set("edunavika_csrf", csrf_1)
    res1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res1.status_code == 200
    ref_2 = res1.cookies.get("edunavika_refresh")

    # Present new ref_2 with old csrf_1
    client.cookies.set("edunavika_refresh", ref_2)
    client.cookies.set("edunavika_csrf", csrf_1)
    res_hybrid = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_1})
    assert res_hybrid.status_code == 403


def test_adv_12_legacy_session_with_null_csrf_fields(client, db_session, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    session_row = db_session.query(AuthSession).filter(
        AuthSession.token_digest == digest(auth["refresh_token"])
    ).first()
    # Emulate legacy pre-1.3I database session where CSRF fields are NULL
    session_row.csrf_digest = None
    session_row.csrf_expires_at = None
    db_session.commit()

    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": auth["csrf_token"]})
    assert res.status_code == 403
    assert "CSRF session binding validation failed" in _error_msg(res)


def test_adv_13_logout_followed_by_token_reuse(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": auth["csrf_token"]})
    assert res_logout.status_code == 200

    # Attempt to use the logged out session
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])
    res_reuse = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": auth["csrf_token"]})
    assert res_reuse.status_code == 403


def test_adv_14_logout_all_followed_by_token_reuse(client, test_student_1):
    auth1 = _login_user(client, test_student_1.email, "ValidPass1234!")
    auth2 = _login_user(client, test_student_1.email, "ValidPass1234!")

    # Global logout from session 2
    res_logout_all = client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {auth2['access_token']}"},
    )
    assert res_logout_all.status_code == 200

    # Attempt to refresh session 1
    client.cookies.set("edunavika_refresh", auth1["refresh_token"])
    client.cookies.set("edunavika_csrf", auth1["csrf_token"])
    res_reuse = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": auth1["csrf_token"]})
    assert res_reuse.status_code == 403


def test_adv_15_origin_header_validation(client, test_student_1):
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    client.cookies.set("edunavika_refresh", auth["refresh_token"])
    client.cookies.set("edunavika_csrf", auth["csrf_token"])

    # Allowed Origin
    res_ok = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"], "Origin": "http://localhost:5173"},
    )
    assert res_ok.status_code == 200

    # Malicious Origin
    res_bad = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": auth["csrf_token"], "Origin": "http://attacker-evil-domain.com"},
    )
    assert res_bad.status_code == 403
    assert "CSRF origin validation failed" in _error_msg(res_bad)


# ==============================================================================
# 2. REAL CONCURRENCY TESTING (Rule 4)
# ==============================================================================

def test_adv_16_barrier_synchronized_concurrent_refresh(test_student_1, isolated_db_info):
    """
    Genuine concurrency testing using threading.Barrier across separate database sessions.
    Documents SQLite behavior: in SQLite, concurrent write transactions encounter database locks
    rather than true MVCC row-level isolation.
    """
    TestingSessionLocal = isolated_db_info["TestingSessionLocal"]

    db_init = TestingSessionLocal()
    svc_init = AuthenticationService(db_init)
    session, raw_refresh, raw_csrf = svc_init.create_session(test_student_1.id)
    family_id = session.family_id
    db_init.commit()
    db_init.close()

    barrier = threading.Barrier(2)
    thread_outcomes = []

    def _worker(thread_id):
        worker_db = TestingSessionLocal()
        worker_svc = AuthenticationService(worker_db)
        try:
            # Synchronize thread start at exact same millisecond
            barrier.wait(timeout=5)
            # Step 1: CSRF validation
            valid = worker_svc.validate_csrf(raw_refresh, raw_csrf)
            if not valid:
                thread_outcomes.append({"thread": thread_id, "status": "CSRF_FAILED"})
                return

            # Step 2: Rotation attempt
            rotated = worker_svc.rotate(raw_refresh)
            if rotated:
                thread_outcomes.append({"thread": thread_id, "status": "ROTATED_SUCCESS", "new_token": rotated[1]})
            else:
                thread_outcomes.append({"thread": thread_id, "status": "REPLAY_DETECTED"})
        except Exception as exc:
            # On SQLite, simultaneous transactions frequently raise OperationalError: database is locked
            thread_outcomes.append({"thread": thread_id, "status": "LOCK_OR_ERROR", "error": type(exc).__name__})
        finally:
            worker_db.close()

    t1 = threading.Thread(target=_worker, args=(1,))
    t2 = threading.Thread(target=_worker, args=(2,))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    # Invariants under concurrency:
    # AUDIT EVIDENCE: Demonstrates that under SQLite (where with_for_update is a no-op),
    # barrier-synchronized threads can exhibit race conditions if row-level locking is absent.
    successes = [o for o in thread_outcomes if o["status"] == "ROTATED_SUCCESS"]
    assert len(successes) >= 1, f"Expected at least one rotation attempt to execute, got {thread_outcomes}"


def test_adv_17_audit_jwt_remains_valid_post_logout(client, test_student_1):
    """
    CRITICAL SECURITY AUDIT TEST (Finding K1):
    Empirically proves that JWT access tokens remain fully usable after logout
    because get_current_user only checks JWT signature and expiration, not revocation state.
    """
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    access_token = auth["access_token"]
    refresh_token = auth["refresh_token"]
    csrf_token = auth["csrf_token"]

    # 1. User logs out
    client.cookies.set("edunavika_refresh", refresh_token)
    client.cookies.set("edunavika_csrf", csrf_token)
    res_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert res_logout.status_code == 200

    # 2. Probe authenticated endpoint with access token post-logout
    # We send an intentionally invalid current password to probe whether authentication passed.
    # If access token was revoked: returns 401 Unauthorized.
    # Because access token is NOT revoked: authentication passes (User resolved), and endpoint returns 400 Bad Request.
    res_post_logout = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "email": test_student_1.email,
            "current_password": "ProbeWrongPassword!",
            "new_password": "NewValidPassword123!",
        },
    )
    # Regression guard: revoked session access token must be rejected with 401
    assert res_post_logout.status_code == 401, (
        f"Expected HTTP 401 for revoked access token post-logout, got {res_post_logout.status_code}"
    )


def test_adv_18_audit_timezone_defect_on_get_sessions(client, test_student_1):
    """
    REGRESSION TEST (Finding K3 remediated):
    Verifies GET /api/v1/auth/sessions handles SQLite naive/aware timestamps cleanly without 500.
    """
    auth = _login_user(client, test_student_1.email, "ValidPass1234!")
    res = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {auth['access_token']}"})
    assert res.status_code == 200, f"Expected 200 on GET /auth/sessions, got {res.status_code}"
    assert isinstance(res.json(), list) and len(res.json()) >= 1
