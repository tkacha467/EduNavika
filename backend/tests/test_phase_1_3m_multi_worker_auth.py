"""
Phase 1.3M-A: Multi-Worker Authentication Verification Suite.

Tests the remediation of Phase 1.3L findings L1, L2, and L3:
1. Multi-process/multi-worker refresh race condition handling (Finding L1).
2. Same-parent multiple rotation attempts.
3. Delayed refresh replay triggering family revocation.
4. In-flight concurrent race preserving winner child session without false family revocation.
5. Failed child insertion atomic rollback of parent claim.
6. Session-bound CSRF rotation under concurrent refresh.
7. Cookie preservation: losing concurrent request returns 401 without deleting cookies.
8. JWT session ownership mismatch rejection with 401 (Finding L2).
9. JWT missing session lookup rejection with 401 (Finding L2).
10. JWT fabricated/malformed UUID rejection with 401 (Finding L3).
11. JWT missing sid or v claim rejection with 401 (Finding L3).
12. Individual vs global logout differential behavior.
"""

import os
import secrets
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.core.security import create_access_token, get_password_hash, get_current_user
from backend.app.main import app
from backend.app.models.auth_models import AuthSession, AuthRateLimit, PasswordResetToken
from backend.app.models.core_models import User, StudentProfile, UserRole
from backend.app.services.authentication_service import (
    AuthenticationService,
    digest,
    now,
    _ensure_utc,
)


@pytest.fixture
def m_db():
    """Provides a completely isolated disposable SQLite database for Phase 1.3M-A tests."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", prefix="auth_1_3m_", delete=False)
    tmp_path = os.path.realpath(tmp.name)
    tmp.close()

    engine = create_engine(
        f"sqlite:///{tmp_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    # Seed User 1 and User 2
    seed_db = TestingSession()
    user_1 = User(
        id="user-1-uuid",
        name="Student Alpha",
        email="alpha@test.edunavika",
        hashed_password=get_password_hash("Password123!"),
        role=UserRole.STUDENT,
        is_active=True,
        token_version=1,
    )
    user_2 = User(
        id="user-2-uuid",
        name="Student Beta",
        email="beta@test.edunavika",
        hashed_password=get_password_hash("Password123!"),
        role=UserRole.STUDENT,
        is_active=True,
        token_version=1,
    )
    seed_db.add_all([user_1, user_2])
    seed_db.flush()
    seed_db.add_all([
        StudentProfile(id=user_1.id, user_id=user_1.id),
        StudentProfile(id=user_2.id, user_id=user_2.id),
    ])
    seed_db.commit()

    u1_id = user_1.id
    u2_id = user_2.id
    seed_db.close()

    yield {
        "engine": engine,
        "Session": TestingSession,
        "db_path": tmp_path,
        "user_1_id": u1_id,
        "user_2_id": u2_id,
    }

    try:
        engine.dispose()
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
    except Exception:
        pass


def test_1_multi_worker_refresh_race_condition(m_db):
    """
    Simulates concurrent refresh requests hitting independent database sessions
    (as in a multi-worker uvicorn deployment). Exactly one must claim the parent session.
    The loser must not revoke the family.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]
    engine = m_db["engine"]

    with engine.connect() as conn:
        conn.execute(text("PRAGMA journal_mode=WAL;"))
        conn.commit()

    db_setup = Session()
    auth_svc = AuthenticationService(db_setup)
    parent_session, raw_refresh, raw_csrf = auth_svc.create_session(u1_id)
    db_setup.commit()
    family_id = parent_session.family_id
    db_setup.close()

    barrier = threading.Barrier(2, timeout=5.0)
    loser_checked_in_flight = threading.Event()
    results = [None] * 2

    def worker_rotate(idx):
        worker_db = Session()
        try:
            barrier.wait(timeout=5.0)
            svc = AuthenticationService(worker_db)
            res = svc.rotate(raw_refresh)
            if res is not None:
                results[idx] = (str(res[0].id), res[1], res[2])
            else:
                results[idx] = None
        finally:
            worker_db.close()

    orig_create = AuthenticationService.create_session
    orig_ensure_utc = _ensure_utc
    ensure_lock = threading.Lock()
    ensure_calls = 0

    def _tracked_ensure_utc(dt):
        nonlocal ensure_calls
        res = orig_ensure_utc(dt)
        with ensure_lock:
            ensure_calls += 1
            # Both workers have passed in-flight detection (lines 73-88) and
            # read the AuthSession row before either acquires the write lock.
            if ensure_calls >= 2:
                loser_checked_in_flight.set()
        return res

    def _coordinated_create(self, user_id, parent_session=None):
        assert loser_checked_in_flight.wait(timeout=5.0), (
            "Timed out waiting for concurrent worker to reach in-flight detection."
        )
        return orig_create(self, user_id, parent_session)

    with (
        patch("backend.app.services.authentication_service._ensure_utc", _tracked_ensure_utc),
        patch.object(AuthenticationService, "create_session", _coordinated_create),
    ):
        with ThreadPoolExecutor(max_workers=2) as executor:
            f1 = executor.submit(worker_rotate, 0)
            f2 = executor.submit(worker_rotate, 1)
            f1.result(timeout=15.0)
            f2.result(timeout=15.0)

    # Exactly one worker should succeed
    successes = [r for r in results if r is not None]
    failures = [r for r in results if r is None]

    assert len(successes) == 1, f"Expected 1 winner, got {len(successes)}: {results}"
    assert len(failures) == 1, f"Expected 1 loser, got {len(failures)}: {results}"

    winner_child_id, winner_refresh, winner_csrf = successes[0]

    # Verify database state
    verify_db = Session()
    child_in_db = verify_db.query(AuthSession).filter(AuthSession.id == winner_child_id).first()
    assert child_in_db is not None
    assert child_in_db.revoked_at is None
    assert child_in_db.family_id == family_id

    # Verify family is NOT revoked
    revoked_count = (
        verify_db.query(AuthSession)
        .filter(AuthSession.family_id == family_id, AuthSession.revoked_at.is_not(None))
        .count()
    )
    assert revoked_count == 0, "Losing concurrent requests must NOT revoke the session family"
    verify_db.close()


def test_2_same_parent_multiple_rotation_attempts(m_db):
    """
    Sequential rotation attempts using the same parent token after rotation is complete
    must be detected as an unauthorized replay and revoke the entire family.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]

    db1 = Session()
    svc1 = AuthenticationService(db1)
    session1, raw1, csrf1 = svc1.create_session(u1_id)
    db1.commit()
    parent_id = str(session1.id)

    # Legitimate first rotation
    rotated1 = svc1.rotate(raw1)
    assert rotated1 is not None
    child_session, raw2, csrf2 = rotated1
    child_id = str(child_session.id)
    db1.close()

    # Attempt second rotation with now-replaced parent token
    db2 = Session()
    svc2 = AuthenticationService(db2)
    rotated2 = svc2.rotate(raw1)
    assert rotated2 is None, "Replaying a replaced parent token must fail"

    # Verify family revocation
    child_in_db = db2.query(AuthSession).filter(AuthSession.id == child_id).first()
    assert child_in_db.revoked_at is not None, "Child session must be revoked upon parent replay"

    parent_in_db = db2.query(AuthSession).filter(AuthSession.id == parent_id).first()
    assert parent_in_db.reuse_detected_at is not None, "reuse_detected_at must be populated on replay"
    db2.close()


def test_3_delayed_refresh_replay_triggers_family_revocation(m_db):
    """
    A delayed replay of a superseded refresh token (well outside any concurrency race)
    must immediately trigger family revocation and mark reuse_detected_at.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]

    db = Session()
    svc = AuthenticationService(db)
    s1, r1, c1 = svc.create_session(u1_id)
    db.commit()

    # Rotate s1 -> s2
    res1 = svc.rotate(r1)
    assert res1 is not None
    s2, r2, c2 = res1

    # Rotate s2 -> s3
    res2 = svc.rotate(r2)
    assert res2 is not None
    s3, r3, c3 = res2

    # Verify s3 is active
    assert s3.revoked_at is None

    # Now replay old token r1
    replay_res = svc.rotate(r1)
    assert replay_res is None

    # Entire family (s1, s2, s3) must now be revoked
    all_sessions = db.query(AuthSession).filter(AuthSession.family_id == s1.family_id).all()
    for s in all_sessions:
        assert s.revoked_at is not None, f"Session {s.id} in family was not revoked"

    s1_fresh = db.query(AuthSession).filter(AuthSession.id == s1.id).first()
    assert s1_fresh.reuse_detected_at is not None
    db.close()


def test_4_in_flight_concurrent_race_preserves_winner_child_session(m_db):
    """
    Simulates a race where Request A claims the session and is actively in-flight,
    and Request B arrives during the in-flight window.
    Request B must get None, but must NOT revoke the family.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]

    db_setup = Session()
    svc_setup = AuthenticationService(db_setup)
    s1, r1, c1 = svc_setup.create_session(u1_id)
    db_setup.commit()
    r1_digest = digest(r1)
    db_setup.close()

    # Step 1: Worker A claims the session and writes in-flight record
    db_worker_a = Session()
    svc_a = AuthenticationService(db_worker_a)
    winner_res = svc_a.rotate(r1)
    assert winner_res is not None
    s2, r2, c2 = winner_res
    s2_id = str(s2.id)

    # Simulate Request B arriving while an in-flight marker exists for this token digest
    db_worker_b = Session()
    db_worker_b.add(
        AuthRateLimit(
            scope="in_flight_rotation",
            key=r1_digest,
            attempts=1,
            expires_at=now() + timedelta(seconds=15),
        )
    )
    db_worker_b.commit()

    svc_b = AuthenticationService(db_worker_b)
    loser_res = svc_b.rotate(r1)
    assert loser_res is None, "Losing request should receive None"

    # Verify Worker A's child session s2 is STILL active and unrevoked
    s2_check = db_worker_b.query(AuthSession).filter(AuthSession.id == s2_id).first()
    assert s2_check.revoked_at is None, "In-flight concurrency must not revoke winner's child session"
    db_worker_a.close()
    db_worker_b.close()


def test_5_failed_child_insertion_rolls_back_parent_claim(m_db):
    """
    If child session creation fails after the parent claim update,
    the entire transaction must roll back, leaving parent un-replaced.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]

    db = Session()
    svc = AuthenticationService(db)
    s1, r1, c1 = svc.create_session(u1_id)
    db.commit()
    s1_id = str(s1.id)

    # Mock create_session to fail during rotate
    with patch.object(svc, "create_session", side_effect=RuntimeError("DB constraint violation")):
        with pytest.raises(RuntimeError):
            svc.rotate(r1)

    # Verify parent session s1 was rolled back and is NOT replaced
    db.rollback()
    parent_check = db.query(AuthSession).filter(AuthSession.id == s1_id).first()
    assert parent_check.replaced_at is None, "Failed child insertion must roll back parent replaced_at claim"
    assert parent_check.revoked_at is None

    # Parent should now be successfully rotatable
    clean_rotate = svc.rotate(r1)
    assert clean_rotate is not None, "Parent must remain rotatable after rollback"
    db.close()


def test_6_csrf_rotation_under_concurrent_refresh(m_db):
    """
    Upon rotation, the child session must have an entirely new CSRF digest and token,
    and the old parent CSRF token must not validate against the new child session.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]

    db = Session()
    svc = AuthenticationService(db)
    s1, r1, c1 = svc.create_session(u1_id)
    db.commit()

    # Validate parent CSRF
    valid_parent = svc.validate_csrf(r1, c1)
    assert valid_parent is not None
    assert valid_parent.id == s1.id

    # Rotate
    s2, r2, c2 = svc.rotate(r1)
    assert c2 != c1, "Child CSRF token must differ from parent CSRF token"
    assert s2.csrf_digest != s1.csrf_digest, "Child CSRF digest must differ from parent CSRF digest"

    # Validate new child CSRF
    valid_child = svc.validate_csrf(r2, c2)
    assert valid_child is not None
    assert valid_child.id == s2.id

    # Old CSRF token against new refresh token must fail
    invalid_cross = svc.validate_csrf(r2, c1)
    assert invalid_cross is None, "Old CSRF token must not validate against new child session"
    db.close()


def test_7_cookie_preservation_losing_request_does_not_clear_cookies(m_db):
    """
    When POST /refresh fails (e.g. losing concurrent race or already replaced token),
    it must return 401 without deleting cookies, preventing browser cookie destruction races.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]

    db = Session()
    svc = AuthenticationService(db)
    s1, r1, c1 = svc.create_session(u1_id)
    db.commit()

    # Step 1: Winning rotation consumes r1
    rotated = svc.rotate(r1)
    assert rotated is not None
    db.close()

    app.dependency_overrides[get_db] = lambda: Session()
    client = TestClient(app)
    try:
        # Step 2: Losing request arrives with already replaced r1 and matching c1.
        # CSRF check passes (s1 is not revoked, expires_at > now), but rotate(r1) returns None.
        res = client.post(
            "/api/v1/auth/refresh",
            headers={"X-CSRF-Token": c1},
            cookies={"edunavika_refresh": r1, "edunavika_csrf": c1},
        )
        assert res.status_code == 401, f"Expected 401, got {res.status_code}: {res.text}"

        # Verify response headers: must NOT contain Set-Cookie deleting edunavika_refresh
        set_cookie_headers = res.headers.get_list("set-cookie") if hasattr(res.headers, "get_list") else res.headers.get("set-cookie", "")
        if isinstance(set_cookie_headers, list):
            combined_cookies = " ".join(set_cookie_headers)
        else:
            combined_cookies = str(set_cookie_headers)

        assert 'edunavika_refresh=""' not in combined_cookies and 'Max-Age=0' not in combined_cookies, (
            "Failed refresh must NOT delete refresh cookies"
        )
    finally:
        app.dependency_overrides.clear()


def test_8_jwt_session_ownership_mismatch_rejected_with_401(m_db):
    """
    Finding L2: User B tries to authenticate with an access token bearing User A's session ID.
    get_current_user must reject with 401 ("Session user mismatch").
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]
    u2_id = m_db["user_2_id"]

    db = Session()
    svc = AuthenticationService(db)
    s1, r1, c1 = svc.create_session(u1_id)
    db.commit()

    # Create forged token: subject is user_2, but sid belongs to user_1
    forged_token = create_access_token(
        subject=u2_id,
        session_id=s1.id,
        token_version=1,
    )

    from fastapi import HTTPException
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=forged_token)
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=creds, db=db)

    assert exc_info.value.status_code == 401
    assert "Session user mismatch" in exc_info.value.detail
    db.close()


def test_9_jwt_missing_session_lookup_rejected_with_401(m_db):
    """
    Finding L2: Access token presents a valid UUID sid, but the session does not exist in DB.
    get_current_user must reject with 401 ("Session does not exist or has expired").
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]
    db = Session()

    non_existent_sid = str(uuid.uuid4())
    token = create_access_token(
        subject=u1_id,
        session_id=non_existent_sid,
        token_version=1,
    )

    from fastapi import HTTPException
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=creds, db=db)

    assert exc_info.value.status_code == 401
    assert "Session does not exist or has expired" in exc_info.value.detail
    db.close()


def test_10_jwt_fabricated_malformed_uuid_rejected_with_401(m_db):
    """
    Finding L3: Access token presents malformed/unparseable sid.
    get_current_user must reject with 401.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]
    db = Session()

    import jwt
    from backend.app.core.config import settings

    malformed_payload = {
        "sub": u1_id,
        "sid": "not-a-valid-uuid-12345",
        "v": 1,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    malformed_token = jwt.encode(malformed_payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    from fastapi import HTTPException
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=malformed_token)
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=creds, db=db)

    assert exc_info.value.status_code == 401
    assert "malformed session identifier" in exc_info.value.detail.lower()
    db.close()


def test_11_jwt_missing_claims_rejected_with_401(m_db):
    """
    Finding L3: Access token missing required 'sid' or 'v' claims.
    get_current_user must reject with 401.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]
    db = Session()

    import jwt
    from backend.app.core.config import settings
    from fastapi import HTTPException

    # Missing 'v' claim
    payload_no_v = {
        "sub": u1_id,
        "sid": str(uuid.uuid4()),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    token_no_v = jwt.encode(payload_no_v, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    creds_no_v = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_no_v)
    with pytest.raises(HTTPException) as exc_v:
        get_current_user(credentials=creds_no_v, db=db)
    assert exc_v.value.status_code == 401
    assert "version claim" in exc_v.value.detail

    # Missing 'sid' claim
    payload_no_sid = {
        "sub": u1_id,
        "v": 1,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    token_no_sid = jwt.encode(payload_no_sid, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    creds_no_sid = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_no_sid)
    with pytest.raises(HTTPException) as exc_sid:
        get_current_user(credentials=creds_no_sid, db=db)
    assert exc_sid.value.status_code == 401
    assert "session identifier" in exc_sid.value.detail
    db.close()


def test_12_individual_vs_global_logout_differential_behavior(m_db):
    """
    Verifies the differential behavior between individual session logout and global logout:
    - Individual logout: Revokes only the target session family. Other device sessions and JWTs remain valid.
    - Global logout: Revokes all sessions, bumps user token_version, immediately invalidating ALL access tokens.
    """
    Session = m_db["Session"]
    u1_id = m_db["user_1_id"]
    db = Session()
    svc = AuthenticationService(db)

    # User 1 logs in on Device A and Device B
    session_a, refresh_a, csrf_a = svc.create_session(u1_id)
    session_b, refresh_b, csrf_b = svc.create_session(u1_id)
    db.commit()

    token_a = create_access_token(subject=u1_id, session_id=session_a.id, token_version=1)
    token_b = create_access_token(subject=u1_id, session_id=session_b.id, token_version=1)

    creds_a = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_a)
    creds_b = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_b)

    # Both tokens are initially valid
    assert get_current_user(credentials=creds_a, db=db).id == u1_id
    assert get_current_user(credentials=creds_b, db=db).id == u1_id

    # Device A performs individual logout
    session_a.revoked_at = now()
    svc.revoke_family(session_a.family_id)
    db.commit()

    # Token A is now rejected because session_a is revoked
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc_a:
        get_current_user(credentials=creds_a, db=db)
    assert exc_a.value.status_code == 401
    assert "revoked" in exc_a.value.detail

    # Token B STILL SUCCEEDS! Device B is unaffected by Device A's individual logout.
    user_b_check = get_current_user(credentials=creds_b, db=db)
    assert user_b_check.id == u1_id

    # Device B can still rotate its refresh token
    rotated_b = svc.rotate(refresh_b)
    assert rotated_b is not None
    session_b_child, refresh_b_child, csrf_b_child = rotated_b
    token_b_child = create_access_token(subject=u1_id, session_id=session_b_child.id, token_version=1)
    creds_b_child = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_b_child)
    assert get_current_user(credentials=creds_b_child, db=db).id == u1_id

    # Now execute GLOBAL LOGOUT
    user = db.query(User).filter(User.id == u1_id).first()
    svc.revoke_all(user.id)
    user.token_version = (user.token_version or 1) + 1
    db.commit()

    # Now Token B child is IMMEDIATELY invalidated because token_version was incremented
    with pytest.raises(HTTPException) as exc_global:
        get_current_user(credentials=creds_b_child, db=db)
    assert exc_global.value.status_code == 401
    assert "revoked" in exc_global.value.detail

    # Refresh also fails
    assert svc.rotate(refresh_b_child) is None
    db.close()
