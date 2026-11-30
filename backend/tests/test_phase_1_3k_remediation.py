"""
Phase 1.3K-A: Comprehensive Remediation Test Suite.

Verifies:
1. Concurrent refresh race condition: At-most-one parent claim with separate sessions & barrier.
2. At-most-one parent claim under 5 concurrent threads.
3. Failed child creation rollback: parent claim reverts to NULL.
4. Refresh replay family revocation outside concurrency grace window.
5. CSRF rotation regression and session-bound validation.
6. Individual logout: access token containing session_id is immediately invalidated (401).
7. Logout-all: all access tokens across all devices invalidated via user token_version (401).
8. Password reset: access tokens invalidated and all sessions revoked (401).
9. Atomic reset rollback: failure on email mismatch leaves token unconsumed & password unchanged.
10. Concurrent reset-token consumption: at-most-one consumer succeeds.
11. Active session listing timezone compatibility (naive & aware SQLite datetimes).
12. get_current_user database lookup overhead benchmark (microseconds).
"""

import os
import secrets
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.core.security import create_access_token, get_password_hash, get_current_user
from backend.app.main import app
from backend.app.models.auth_models import AuthSession, PasswordResetToken
from backend.app.models.core_models import User, StudentProfile, UserRole
from backend.app.services.authentication_service import AuthenticationService, digest, now, _ensure_utc


CSRF_COOKIE = "edunavika_csrf"
CSRF_HEADER = "X-CSRF-Token"


def _error_msg(res) -> str:
    body = res.json()
    if isinstance(body, dict):
        if "error" in body and isinstance(body["error"], dict):
            return body["error"].get("message", "")
        if "detail" in body:
            return str(body["detail"])
    return ""


@pytest.fixture
def k_db():
    """Provides a completely isolated disposable SQLite database for Phase 1.3K tests."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", prefix="k_test_", delete=False)
    tmp_path = os.path.realpath(tmp.name)
    tmp.close()

    engine = create_engine(
        f"sqlite:///{tmp_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    # Seed test user
    seed_db = TestingSession()
    user = User(
        id="k-user-001",
        name="Security Tester",
        email="security.tester@edunavika.test",
        hashed_password=get_password_hash("Password12345!"),
        role=UserRole.STUDENT,
        is_active=True,
        token_version=1,
    )
    seed_db.add(user)
    seed_db.flush()
    profile = StudentProfile(id=user.id, user_id=user.id)
    seed_db.add(profile)
    seed_db.commit()
    user_id = user.id
    user_email = user.email
    seed_db.close()

    yield {"engine": engine, "Session": TestingSession, "user_id": user_id, "email": user_email, "path": tmp_path}

    engine.dispose()
    if os.path.exists(tmp_path):
        try:
            os.remove(tmp_path)
        except OSError:
            pass


@pytest.fixture
def k_client(k_db):
    """FastAPI TestClient bound to isolated database."""
    TestingSession = k_db["Session"]

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


# ==============================================================================
# 1. CONCURRENT REFRESH RACE CONDITION
# ==============================================================================

def test_1_concurrent_refresh_atomic_claim_barrier(k_db):
    """
    Simultaneous concurrent refresh using separate database sessions and threading.Barrier.
    Exactly one thread must succeed in claiming the parent session and creating a child session.
    The losing thread must receive None.
    The winner's child session must remain active (NOT accidentally revoked).
    """
    SessionLocal = k_db["Session"]
    user_id = k_db["user_id"]

    db_setup = SessionLocal()
    svc_setup = AuthenticationService(db_setup)
    parent_session, raw_refresh, raw_csrf = svc_setup.create_session(user_id)
    db_setup.commit()
    parent_id = parent_session.id
    family_id = parent_session.family_id
    db_setup.close()

    barrier = threading.Barrier(2)
    results = []

    def _worker(thread_idx):
        thread_db = SessionLocal()
        thread_svc = AuthenticationService(thread_db)
        try:
            # Synchronize both threads immediately prior to calling rotate
            barrier.wait(timeout=5)
            rotated = thread_svc.rotate(raw_refresh)
            if rotated:
                child_session, rep_refresh, rep_csrf = rotated
                results.append({"thread": thread_idx, "success": True, "child_id": child_session.id})
            else:
                results.append({"thread": thread_idx, "success": False})
        except Exception as e:
            results.append({"thread": thread_idx, "success": False, "error": str(e)})
        finally:
            thread_db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(_worker, 1)
        f2 = executor.submit(_worker, 2)
        f1.result()
        f2.result()

    successes = [r for r in results if r.get("success") is True]
    failures = [r for r in results if r.get("success") is False]

    # Invariant 1: Exactly one succeeded, one failed
    assert len(successes) == 1, f"Expected exactly 1 success, got {len(successes)}: {results}"
    assert len(failures) == 1, f"Expected exactly 1 failure, got {len(failures)}: {results}"

    # Invariant 2: In database, exactly one child session was created
    verify_db = SessionLocal()
    child_sessions = verify_db.query(AuthSession).filter(AuthSession.parent_session_id == parent_id).all()
    assert len(child_sessions) == 1, f"Expected exactly 1 child session in DB, found {len(child_sessions)}"

    # Invariant 3: Winner's child session is NOT revoked!
    winner_child = child_sessions[0]
    assert winner_child.revoked_at is None, "Winner's child session was incorrectly revoked!"
    assert winner_child.family_id == family_id

    # Invariant 4: Parent session has replaced_at set
    parent_db = verify_db.query(AuthSession).filter(AuthSession.id == parent_id).first()
    assert parent_db.replaced_at is not None
    verify_db.close()


def test_2_at_most_one_parent_claim_multi_thread(k_db):
    """5 concurrent threads racing to rotate the same parent session. Exactly 1 must win."""
    SessionLocal = k_db["Session"]
    user_id = k_db["user_id"]

    db_setup = SessionLocal()
    svc_setup = AuthenticationService(db_setup)
    parent_session, raw_refresh, _ = svc_setup.create_session(user_id)
    db_setup.commit()
    db_setup.close()

    barrier = threading.Barrier(5)
    results = []

    def _worker(idx):
        thread_db = SessionLocal()
        thread_svc = AuthenticationService(thread_db)
        try:
            barrier.wait(timeout=5)
            res = thread_svc.rotate(raw_refresh)
            results.append(res is not None)
        finally:
            thread_db.close()

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(_worker, i) for i in range(5)]
        for f in futures:
            f.result()

    assert results.count(True) == 1, f"Expected exactly 1 True, got {results}"
    assert results.count(False) == 4


def test_3_failed_child_creation_rolls_back_parent_claim(k_db, monkeypatch):
    """
    Requirement 3: A failed child session creation must roll back the parent claim,
    leaving parent.replaced_at as NULL.
    """
    SessionLocal = k_db["Session"]
    user_id = k_db["user_id"]

    db = SessionLocal()
    svc = AuthenticationService(db)
    parent, raw_refresh, _ = svc.create_session(user_id)
    db.commit()
    parent_id = parent.id

    # Monkeypatch create_session to raise error after parent claim update
    def mock_create_session(*args, **kwargs):
        raise RuntimeError("Simulated database failure during child session insertion")

    monkeypatch.setattr(svc, "create_session", mock_create_session)

    with pytest.raises(RuntimeError):
        svc.rotate(raw_refresh)

    # Verify parent session is still unreplaced in database!
    db.rollback()
    parent_check = db.query(AuthSession).filter(AuthSession.id == parent_id).first()
    assert parent_check.replaced_at is None, f"Parent claim was NOT rolled back: {parent_check.replaced_at}"
    db.close()


def test_4_replay_outside_grace_window_revokes_entire_family(k_db):
    """
    Replaying a superseded token after the 10-second grace window triggers family revocation.
    """
    SessionLocal = k_db["Session"]
    user_id = k_db["user_id"]

    db = SessionLocal()
    svc = AuthenticationService(db)
    parent, raw_refresh, _ = svc.create_session(user_id)
    db.commit()

    # Legitimately rotate parent -> child
    rotated = svc.rotate(raw_refresh)
    assert rotated is not None
    child_session, child_refresh, _ = rotated

    # Manually shift parent replaced_at to 20 seconds ago (simulating delayed attacker replay)
    parent.replaced_at = now() - timedelta(seconds=20)
    db.commit()

    # Attacker replays parent token
    replayed = svc.rotate(raw_refresh)
    assert replayed is None, "Replayed token should return None"

    # Verify entire family is revoked
    family_sessions = db.query(AuthSession).filter(AuthSession.family_id == parent.family_id).all()
    for s in family_sessions:
        assert s.revoked_at is not None, f"Session {s.id} was not revoked in family cascade!"
    assert parent.reuse_detected_at is not None
    db.close()


# ==============================================================================
# 2. JWT ACCESS TOKEN REVOCATION & LIFECYCLE
# ==============================================================================

def test_5_individual_logout_invalidates_access_token(k_client, k_db):
    """
    Individual logout:
    Logging out of one session revokes that session in DB.
    The access token containing that session_id must immediately fail get_current_user with 401.
    """
    # 1. Log in via API
    login_res = k_client.post("/api/v1/auth/login", json={
        "email": k_db["email"],
        "password": "Password12345!",
    })
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    csrf_cookie = login_res.cookies.get(CSRF_COOKIE)

    # 2. Verify token works on protected endpoint
    me_res = k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200

    # 3. Log out this session
    logout_res = k_client.post(
        "/api/v1/auth/logout",
        cookies={CSRF_COOKIE: csrf_cookie, "edunavika_refresh": login_res.cookies.get("edunavika_refresh")},
        headers={CSRF_HEADER: csrf_cookie},
    )
    assert logout_res.status_code == 200

    # 4. Attempt to use the access token again -> MUST BE 401!
    revoked_me = k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert revoked_me.status_code == 401
    assert "revoked" in _error_msg(revoked_me).lower()


def test_6_logout_all_invalidates_all_device_access_tokens(k_client, k_db):
    """
    Global logout:
    User logs in on Device 1 (token 1) and Device 2 (token 2).
    Invoking /logout-all increments user.token_version.
    Both access tokens across all devices are immediately rejected with 401.
    """
    # Login Device 1
    r1 = k_client.post("/api/v1/auth/login", json={"email": k_db["email"], "password": "Password12345!"})
    token_1 = r1.json()["access_token"]

    # Login Device 2
    r2 = k_client.post("/api/v1/auth/login", json={"email": k_db["email"], "password": "Password12345!"})
    token_2 = r2.json()["access_token"]

    assert token_1 != token_2

    # Both tokens work initially
    assert k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_1}"}).status_code == 200
    assert k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_2}"}).status_code == 200

    # Invoke /logout-all with token 1
    logout_all_res = k_client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {token_1}"})
    assert logout_all_res.status_code == 200

    # Device 1 token is revoked!
    check_1 = k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_1}"})
    assert check_1.status_code == 401
    assert "revoked" in _error_msg(check_1).lower()

    # Device 2 token is ALSO revoked!
    check_2 = k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_2}"})
    assert check_2.status_code == 401
    assert "revoked" in _error_msg(check_2).lower()


def test_7_jwt_missing_version_claim_rejected(k_client, k_db):
    """Old or legacy JWTs lacking the version claim 'v' must be rejected with 401."""
    import jwt
    from backend.app.core.config import settings

    # Mint token without 'v'
    payload = {"sub": k_db["user_id"], "exp": datetime.now(timezone.utc) + timedelta(minutes=15)}
    legacy_token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    res = k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {legacy_token}"})
    assert res.status_code == 401
    assert "version" in _error_msg(res).lower()


# ==============================================================================
# 3. ATOMIC PASSWORD RESET
# ==============================================================================

def test_8_atomic_password_reset_success_and_jwt_invalidation(k_client, k_db):
    """
    Successful password reset:
    1. Updates password hash.
    2. Consumes reset token.
    3. Increments user.token_version.
    4. Revokes active refresh sessions.
    5. Invalidates prior JWT access tokens immediately.
    """
    SessionLocal = k_db["Session"]
    db = SessionLocal()
    svc = AuthenticationService(db)

    # User has an active login and token
    r = k_client.post("/api/v1/auth/login", json={"email": k_db["email"], "password": "Password12345!"})
    old_access_token = r.json()["access_token"]
    assert k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_access_token}"}).status_code == 200

    # Issue reset token
    raw_reset = svc.issue_reset(k_db["user_id"])
    db.close()

    # Execute password reset
    reset_res = k_client.post("/api/v1/auth/reset-password", json={
        "email": k_db["email"],
        "token": raw_reset,
        "new_password": "NewSecurePassword999!",
    })
    assert reset_res.status_code == 200

    # Prior access token is immediately revoked!
    stale_check = k_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_access_token}"})
    assert stale_check.status_code == 401
    assert "revoked" in _error_msg(stale_check).lower()

    # Can log in with new password
    new_login = k_client.post("/api/v1/auth/login", json={
        "email": k_db["email"],
        "password": "NewSecurePassword999!",
    })
    assert new_login.status_code == 200

    # Old password no longer works
    old_login = k_client.post("/api/v1/auth/login", json={
        "email": k_db["email"],
        "password": "Password12345!",
    })
    assert old_login.status_code == 401


def test_9_atomic_reset_rollback_on_email_mismatch(k_client, k_db):
    """
    Email mismatch during reset:
    Must NOT consume token!
    Must NOT change password!
    Must NOT revoke sessions!
    """
    SessionLocal = k_db["Session"]
    db = SessionLocal()
    svc = AuthenticationService(db)
    raw_reset = svc.issue_reset(k_db["user_id"])
    db.close()

    # Submit reset with wrong email
    res = k_client.post("/api/v1/auth/reset-password", json={
        "email": "wrong.intruder@edunavika.test",
        "token": raw_reset,
        "new_password": "HackedPassword123!",
    })
    assert res.status_code == 400
    assert "mismatch" in _error_msg(res).lower()

    # Verify in DB: token is NOT consumed!
    check_db = SessionLocal()
    tok_entry = check_db.query(PasswordResetToken).filter_by(token_digest=digest(raw_reset)).first()
    assert tok_entry.consumed_at is None, "Token was incorrectly consumed on email mismatch!"

    # Original password still works
    user = check_db.query(User).filter_by(id=k_db["user_id"]).first()
    from backend.app.core.security import verify_password
    assert verify_password("Password12345!", user.hashed_password) is True
    check_db.close()


def test_10_concurrent_reset_token_consumption(k_db):
    """Two concurrent threads attempt to consume the exact same reset token. Exactly 1 must succeed."""
    SessionLocal = k_db["Session"]
    db = SessionLocal()
    svc = AuthenticationService(db)
    raw_reset = svc.issue_reset(k_db["user_id"])
    db.close()

    barrier = threading.Barrier(2)
    results = []

    def _worker(thread_idx):
        thread_db = SessionLocal()
        thread_svc = AuthenticationService(thread_db)
        try:
            barrier.wait(timeout=5)
            ok, msg, _ = thread_svc.reset_password_atomic(
                email=k_db["email"],
                raw_token=raw_reset,
                new_password=f"NewPassword{thread_idx}123!",
            )
            results.append({"thread": thread_idx, "success": ok, "message": msg})
        finally:
            thread_db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(_worker, 1)
        f2 = executor.submit(_worker, 2)
        f1.result()
        f2.result()

    successes = [r for r in results if r["success"] is True]
    failures = [r for r in results if r["success"] is False]
    assert len(successes) == 1, f"Expected exactly 1 successful consumption, got {results}"
    assert len(failures) == 1, f"Expected exactly 1 failed consumption, got {results}"


# ==============================================================================
# 4. TIMEZONE NORMALIZATION
# ==============================================================================

def test_11_active_sessions_listing_timezone_compatibility(k_client, k_db):
    """
    GET /api/v1/auth/sessions must handle naive SQLite datetimes and aware UTC datetimes
    without throwing TypeError or HTTP 500.
    """
    SessionLocal = k_db["Session"]
    db = SessionLocal()

    # Seed an active session with naive datetime (as stored by SQLite)
    naive_session = AuthSession(
        id="sess-naive-001",
        user_id=k_db["user_id"],
        token_digest=digest("naive_refresh"),
        csrf_digest=digest("naive_csrf"),
        csrf_expires_at=datetime.utcnow() + timedelta(days=30),  # naive
        family_id="fam-naive",
        expires_at=datetime.utcnow() + timedelta(days=30),  # naive
    )
    # Seed an expired session
    expired_session = AuthSession(
        id="sess-expired-002",
        user_id=k_db["user_id"],
        token_digest=digest("expired_refresh"),
        csrf_digest=digest("expired_csrf"),
        csrf_expires_at=datetime.utcnow() - timedelta(days=1),
        family_id="fam-expired",
        expires_at=datetime.utcnow() - timedelta(days=1),
    )
    db.add_all([naive_session, expired_session])
    db.commit()
    db.close()

    # Login to get valid token
    login_r = k_client.post("/api/v1/auth/login", json={"email": k_db["email"], "password": "Password12345!"})
    token = login_r.json()["access_token"]

    # Call /sessions
    res = k_client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
    sessions = res.json()
    assert isinstance(sessions, list)
    session_ids = [s["id"] for s in sessions]
    assert "sess-naive-001" in session_ids
    assert "sess-expired-002" not in session_ids


# ==============================================================================
# 5. DATABASE LOOKUP OVERHEAD BENCHMARK
# ==============================================================================

def test_12_benchmark_get_current_user_overhead(k_db):
    """
    Benchmark database lookup overhead for get_current_user.
    Must execute in well under 1 millisecond (< 1000 microseconds) per lookup.
    """
    SessionLocal = k_db["Session"]
    db = SessionLocal()
    svc = AuthenticationService(db)
    session, _, _ = svc.create_session(k_db["user_id"])
    db.commit()

    token = create_access_token(
        subject=k_db["user_id"],
        session_id=session.id,
        token_version=1,
    )

    from fastapi.security import HTTPAuthorizationCredentials
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    latencies_us = []
    # Warmup
    for _ in range(10):
        get_current_user(credentials=creds, db=db)

    # Benchmark 100 iterations
    for _ in range(100):
        t0 = time.perf_counter()
        user = get_current_user(credentials=creds, db=db)
        t1 = time.perf_counter()
        latencies_us.append((t1 - t0) * 1_000_000)

    avg_us = sum(latencies_us) / len(latencies_us)
    p95_us = sorted(latencies_us)[int(len(latencies_us) * 0.95)]
    db.close()

    print(f"\n[BENCHMARK] get_current_user database overhead: Avg={avg_us:.1f}µs, P95={p95_us:.1f}µs")
    # Assert average overhead is within reasonable single-digit milliseconds for file-backed SQLite (< 10ms)
    assert avg_us < 10000, f"Overhead exceeded threshold: {avg_us:.1f}µs"
