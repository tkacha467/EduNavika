import uuid
from datetime import datetime, timedelta, timezone
import jwt
import pytest

from backend.app.core.config import settings
from backend.app.core.security import create_access_token, _get_validated_jwt_algorithm
from backend.app.models import User, UserRole
from backend.app.models.auth_models import AuthSession
from backend.app.services.authentication_service import AuthenticationService


def _make_user_and_session(db_session, email="pyjwt.sec@edunavika.org"):
    u = User(
        id=str(uuid.uuid4()),
        name="PyJWT Sec User",
        email=email,
        hashed_password="hashed_pw_not_used_here",
        role=UserRole.STUDENT,
        is_active=True,
        token_version=1,
    )
    db_session.add(u)
    db_session.flush()
    sess = AuthSession(
        id=str(uuid.uuid4()),
        user_id=u.id,
        token_digest=f"digest-{uuid.uuid4()}",
        family_id=str(uuid.uuid4()),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db_session.add(sess)
    db_session.commit()
    return u, sess


def test_pyjwt_valid_token_and_claim_contract(client, db_session):
    u, sess = _make_user_and_session(db_session)
    token = create_access_token(u.id, session_id=sess.id, token_version=u.token_version)
    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert {"exp", "iat", "sub", "sid", "v"}.issubset(decoded.keys())
    assert decoded["sub"] == u.id
    assert decoded["sid"] == sess.id
    assert decoded["v"] == 1

    res = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert any(s["id"] == sess.id for s in res.json())


@pytest.mark.parametrize(
    "case",
    [
        "expired",
        "missing_sub",
        "missing_sid",
        "missing_v",
        "missing_exp",
        "bool_v",
        "malformed",
        "wrong_key",
        "bad_sig",
        "alg_none",
        "unsupported_alg_hs512",
        "invalid_sid_uuid",
    ],
)
def test_pyjwt_rejects_invalid_and_forged_tokens(client, db_session, case):
    u, sess = _make_user_and_session(db_session, email=f"{case}@edunavika.org")
    now = datetime.now(timezone.utc)
    base = {
        "exp": now + timedelta(minutes=10),
        "iat": now,
        "sub": u.id,
        "sid": sess.id,
        "v": 1,
    }
    if case == "expired":
        base["exp"] = now - timedelta(seconds=5)
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
    elif case == "missing_sub":
        del base["sub"]
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
    elif case == "missing_sid":
        del base["sid"]
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
    elif case == "missing_v":
        del base["v"]
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
    elif case == "missing_exp":
        del base["exp"]
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
    elif case == "bool_v":
        base["v"] = True
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
    elif case == "malformed":
        tok = "not.a.valid.jwt.string"
    elif case == "wrong_key":
        tok = jwt.encode(base, "completely-different-signing-key-32chars!", algorithm="HS256")
    elif case == "bad_sig":
        good = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")
        parts = good.split(".")
        tok = f"{parts[0]}.{parts[1]}.tampered_sig"
    elif case == "alg_none":
        tok = jwt.encode(base, "", algorithm="none")
    elif case == "unsupported_alg_hs512":
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS512")
    elif case == "invalid_sid_uuid":
        base["sid"] = "not-a-uuid"
        tok = jwt.encode(base, settings.SECRET_KEY, algorithm="HS256")

    res = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {tok}"})
    assert res.status_code == 401


def test_pyjwt_session_revocation_version_and_purpose_isolation(client, db_session):
    u1, sess1 = _make_user_and_session(db_session, email="u1.iso@edunavika.org")
    u2, sess2 = _make_user_and_session(db_session, email="u2.iso@edunavika.org")

    # 1. Cross-user session mismatch
    cross_tok = create_access_token(u1.id, session_id=sess2.id, token_version=1)
    assert client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {cross_tok}"}).status_code == 401

    # 2. Password reset token cannot be used as Bearer token
    raw_reset = AuthenticationService(db_session).issue_reset(u1.id)
    db_session.commit()
    assert client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {raw_reset}"}).status_code == 401

    # 3. Token version bump invalidates old access token
    valid_tok = create_access_token(u1.id, session_id=sess1.id, token_version=1)
    u1.token_version = 2
    db_session.commit()
    assert client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {valid_tok}"}).status_code == 401

    # 4. Revoked session invalidates access token
    valid_u2 = create_access_token(u2.id, session_id=sess2.id, token_version=1)
    sess2.revoked_at = datetime.now(timezone.utc)
    db_session.commit()
    assert client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {valid_u2}"}).status_code == 401


def test_configured_algorithm_validation_rejects_unsupported(monkeypatch):
    monkeypatch.setattr(settings, "ALGORITHM", "none")
    with pytest.raises(ValueError, match="Unsupported JWT algorithm"):
        _get_validated_jwt_algorithm()
