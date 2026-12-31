"""Transactional persistence primitives for authentication lifecycle endpoints."""
import hashlib
import secrets
import threading
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from backend.app.models.auth_models import AuthSession, PasswordResetToken, AuthRateLimit


# Deprecated legacy tracker: preserved only as a backward-compatible alias.
# Concurrency and replay correctness in Phase 1.3M-A is entirely database-driven.
_IN_FLIGHT_LOCK = threading.Lock()
_IN_FLIGHT_ROTATIONS: set[str] = set()


def now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthenticationService:
    def __init__(self, db: Session):
        self.db = db

    def create_session(
        self,
        user_id: str,
        parent: AuthSession | None = None,
        csrf_ttl: timedelta = timedelta(days=30),
    ) -> tuple[AuthSession, str, str]:
        raw_refresh = secrets.token_urlsafe(48)
        raw_csrf = secrets.token_urlsafe(32)
        session = AuthSession(
            id=str(uuid.uuid4()),
            user_id=user_id,
            token_digest=digest(raw_refresh),
            csrf_digest=digest(raw_csrf),
            csrf_expires_at=now() + csrf_ttl,
            family_id=parent.family_id if parent else str(uuid.uuid4()),
            parent_session_id=parent.id if parent else None,
            expires_at=now() + timedelta(days=30),
        )
        self.db.add(session)
        return session, raw_refresh, raw_csrf

    def rotate(self, raw: str) -> tuple[AuthSession, str, str] | None:
        """
        Rotates an existing refresh session using atomic conditional claim and
        both database-backed and memory in-flight concurrency tracking.
        
        Ensures that only one concurrent request can claim the parent session.
        If a race is detected, the losing request does not create a child session.
        If replay is detected after in-flight rotation completes, revokes the session family.
        Works across independent application worker processes as well as threads.
        """
        if not raw:
            return None
        tok_digest = digest(raw)

        # 1. Check in-process tracker
        with _IN_FLIGHT_LOCK:
            mem_in_flight = tok_digest in _IN_FLIGHT_ROTATIONS
            if not mem_in_flight:
                _IN_FLIGHT_ROTATIONS.add(tok_digest)

        # 2. Check cross-worker database tracker
        db_in_flight = (
            self.db.query(AuthRateLimit)
            .filter(
                AuthRateLimit.scope == "in_flight_rotation",
                AuthRateLimit.key == tok_digest,
                AuthRateLimit.expires_at > now(),
            )
            .first()
        )
        was_in_flight = mem_in_flight or (db_in_flight is not None)
        is_tracker_owner = False

        if not db_in_flight and not mem_in_flight:
            try:
                new_in_flight = AuthRateLimit(
                    id=str(uuid.uuid4()),
                    scope="in_flight_rotation",
                    key=tok_digest,
                    window_started_at=now(),
                    expires_at=now() + timedelta(seconds=15),
                    attempts=1,
                )
                self.db.add(new_in_flight)
                self.db.commit()
                is_tracker_owner = True
            except Exception:
                self.db.rollback()
                in_flight_check = (
                    self.db.query(AuthRateLimit)
                    .filter(
                        AuthRateLimit.scope == "in_flight_rotation",
                        AuthRateLimit.key == tok_digest,
                        AuthRateLimit.expires_at > now(),
                    )
                    .first()
                )
                if in_flight_check:
                    was_in_flight = True

        try:
            session = (
                self.db.query(AuthSession)
                .filter(AuthSession.token_digest == tok_digest)
                .first()
            )
            if not session:
                return None

            # Revoked or expired session rejection
            if session.revoked_at is not None or _ensure_utc(session.expires_at) <= now():
                self.revoke_family(session.family_id)
                return None

            # Already replaced session handling: Replay detection vs in-flight concurrency
            if session.replaced_at is not None:
                if not was_in_flight:
                    self.revoke_family(session.family_id)
                    session.reuse_detected_at = now()
                    self.db.commit()
                return None

            # Atomic conditional claim of parent session
            claim_time = now()
            claimed = (
                self.db.query(AuthSession)
                .filter(
                    AuthSession.id == session.id,
                    AuthSession.replaced_at.is_(None),
                    AuthSession.revoked_at.is_(None),
                    AuthSession.expires_at > claim_time,
                )
                .update({AuthSession.replaced_at: claim_time}, synchronize_session=False)
            )

            if claimed != 1:
                # Losing concurrent request in an active race:
                self.db.rollback()
                return None

            # Same transaction: create child session and commit atomically
            try:
                created = self.create_session(session.user_id, session)
                self.db.commit()
                return created
            except Exception:
                self.db.rollback()
                raise
        finally:
            if not mem_in_flight:
                with _IN_FLIGHT_LOCK:
                    _IN_FLIGHT_ROTATIONS.discard(tok_digest)
            if is_tracker_owner:
                try:
                    self.db.query(AuthRateLimit).filter(
                        AuthRateLimit.scope == "in_flight_rotation",
                        AuthRateLimit.key == tok_digest,
                    ).delete(synchronize_session=False)
                    self.db.commit()
                except Exception:
                    self.db.rollback()

    def validate_csrf(self, raw_refresh: str, raw_csrf: str) -> AuthSession | None:
        """
        Validates that raw_csrf matches the session bound to raw_refresh,
        the session is unrevoked and unexpired, and the CSRF token has not expired.
        """
        if not raw_refresh or not raw_csrf:
            return None
        session = self.db.query(AuthSession).filter(
            AuthSession.token_digest == digest(raw_refresh)
        ).first()
        if not session:
            return None
        if session.revoked_at is not None:
            # Replay of a superseded/revoked token with its bound CSRF token must
            # trigger full family revocation even before rotate() is reached.
            if session.csrf_digest and secrets.compare_digest(session.csrf_digest, digest(raw_csrf)):
                self.revoke_family(session.family_id)
            return None
        if _ensure_utc(session.expires_at) <= now():
            return None
        if not session.csrf_digest or not session.csrf_expires_at or _ensure_utc(session.csrf_expires_at) <= now():
            return None
        if not secrets.compare_digest(session.csrf_digest, digest(raw_csrf)):
            return None
        return session

    def reset_password_atomic(
        self, email: str, raw_token: str, new_password: str
    ) -> tuple[bool, str, any]:
        """
        Atomically validates reset token and email match, consumes reset token,
        updates user password hash, increments user token_version, and revokes
        all active refresh sessions.
        
        All mutations occur within a single database transaction and commit once.
        Any failure rolls back all changes, leaving token unconsumed and password unchanged.
        """
        token_str = (raw_token or "").strip()
        email_str = (email or "").strip().lower()

        if not token_str:
            return False, "Missing reset token", None
        if not email_str:
            return False, "Missing email address", None
        if len(new_password) < 12:
            return False, "New password must be at least 12 characters in length.", None

        from backend.app.models.core_models import User
        from backend.app.core.security import get_password_hash

        tok_digest = digest(token_str)
        now_utc = now()

        # 1. Fetch token record
        reset_entry = (
            self.db.query(PasswordResetToken)
            .filter(PasswordResetToken.token_digest == tok_digest)
            .first()
        )
        if not reset_entry:
            return False, "Invalid or expired password reset link. Please request a new link.", None

        # 2. Validate expiry and consumption state
        if reset_entry.consumed_at is not None:
            return False, "Invalid or expired password reset link. Please request a new link.", None
        if reset_entry.revoked_at is not None:
            return False, "Invalid or expired password reset link. Please request a new link.", None
        if _ensure_utc(reset_entry.expires_at) <= now_utc:
            return False, "Password reset token has expired. Please request a new reset link.", None

        # 3. Validate account identity BEFORE consuming token!
        user = self.db.query(User).filter(User.id == reset_entry.user_id, User.is_active == True).first()
        if not user or user.email.lower() != email_str:
            return False, "Token email mismatch.", None

        # 4. Atomic conditional claim of reset token consumption
        claimed = (
            self.db.query(PasswordResetToken)
            .filter(
                PasswordResetToken.id == reset_entry.id,
                PasswordResetToken.consumed_at.is_(None),
                PasswordResetToken.revoked_at.is_(None),
            )
            .update({PasswordResetToken.consumed_at: now_utc}, synchronize_session=False)
        )
        if claimed != 1:
            self.db.rollback()
            return False, "Reset token was already consumed by a concurrent request", None

        try:
            # 5. Update user password
            user.hashed_password = get_password_hash(new_password)

            # 6. Apply JWT revocation policy (increment token_version)
            user.token_version = (getattr(user, "token_version", 1) or 1) + 1

            # 7. Revoke all active refresh sessions for this user
            self.db.query(AuthSession).filter(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            ).update({AuthSession.revoked_at: now_utc}, synchronize_session=False)

            # 8. Single commit for all operations
            self.db.commit()
            return True, "Password successfully reset.", user
        except Exception:
            self.db.rollback()
            raise

    def revoke_family(self, family_id: str) -> None:
        self.db.query(AuthSession).filter(
            AuthSession.family_id == family_id,
            AuthSession.revoked_at.is_(None)
        ).update({AuthSession.revoked_at: now()}, synchronize_session=False)
        self.db.commit()

    def revoke_all(self, user_id: str) -> None:
        self.db.query(AuthSession).filter(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None)
        ).update({AuthSession.revoked_at: now()}, synchronize_session=False)
        self.db.commit()

    def issue_reset(self, user_id: str) -> str:
        raw = secrets.token_urlsafe(48)
        self.db.add(PasswordResetToken(id=str(uuid.uuid4()), user_id=user_id, token_digest=digest(raw), expires_at=now() + timedelta(minutes=15)))
        self.db.commit()
        return raw

    def consume_reset(self, raw: str) -> PasswordResetToken | None:
        token = self.db.query(PasswordResetToken).filter(PasswordResetToken.token_digest == digest(raw)).with_for_update().first()
        if not token or token.consumed_at or token.revoked_at or _ensure_utc(token.expires_at) <= now():
            return None
        token.consumed_at = now()
        self.db.commit()
        return token

    def allow(self, scope: str, key: str, limit: int = 5, seconds: int = 300) -> bool:
        """
        Increment and evaluate a fixed-window database-backed rate-limit bucket.
        Note: `.with_for_update()` enforces row-level locking on PostgreSQL; on SQLite
        it is a no-op and concurrency relies on SQLite write serialization + the
        UNIQUE(scope, key, window_started_at) constraint.
        """
        current_time = now()
        row = (
            self.db.query(AuthRateLimit)
            .filter(
                AuthRateLimit.scope == scope,
                AuthRateLimit.key == key,
                AuthRateLimit.expires_at > current_time,
            )
            .with_for_update()
            .first()
        )
        if not row:
            row = AuthRateLimit(
                id=str(uuid.uuid4()),
                scope=scope,
                key=key,
                attempts=0,
                window_started_at=current_time,
                expires_at=current_time + timedelta(seconds=seconds),
            )
            self.db.add(row)
        row.attempts += 1
        self.db.commit()
        return row.attempts <= limit

    def allow_auth_attempt(
        self,
        scope: str,
        identifier: str,
        client_ip: str,
        *,
        account_limit: int = 5,
        ip_limit: int = 20,
        window_seconds: int = 300,
    ) -> bool:
        """
        Combined account + client-IP rate limiter using SHA-256 hashed bucket keys
        so raw email addresses and IPs are not stored verbatim in `auth_rate_limits`.
        Returns True only when both the account bucket and IP bucket are within limits.
        """
        norm_id = (identifier or "").strip().lower()
        norm_ip = (client_ip or "unknown").strip().lower() or "unknown"
        acct_key = digest(f"acct:{norm_id}")
        ip_key = digest(f"ip:{norm_ip}")

        acct_ok = self.allow(f"{scope}_acct", acct_key, limit=account_limit, seconds=window_seconds)
        ip_ok = self.allow(f"{scope}_ip", ip_key, limit=ip_limit, seconds=window_seconds)
        return acct_ok and ip_ok
