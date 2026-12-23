"""
Sprint 10B.1: Database Portability, PostgreSQL Pool Configuration,
Fail-Closed URL Validation, Protected DB Guards & Migration Compatibility Tests.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from backend.app.core.config import Settings
from backend.app.core.database import build_engine_kwargs


def test_settings_fail_closed_on_invalid_or_sqlite_production_urls():
    with pytest.raises(ValueError, match="non-empty"):
        Settings(DATABASE_URL="   ")

    with pytest.raises(ValueError, match="invalid or unparseable"):
        Settings(DATABASE_URL="not a valid url :::")

    with pytest.raises(ValueError, match="Unsupported DATABASE_URL dialect"):
        Settings(DATABASE_URL="mysql://user:pass@localhost:3306/edunavika")

    with pytest.raises(ValueError, match="PostgreSQL DATABASE_URL"):
        Settings(
            ENV="production",
            SECRET_KEY="x" * 40,
            DATABASE_URL="sqlite+pysqlite:///./data/test_prod.db",
        )

    prod = Settings(
        ENV="production",
        SECRET_KEY="x" * 40,
        DATABASE_URL="postgresql+psycopg://app:secret@db.internal:5432/edunavika",
        DB_POOL_SIZE=16,
        DB_MAX_OVERFLOW=32,
        DB_POOL_TIMEOUT=45,
        DB_POOL_RECYCLE=900,
        DB_POOL_PRE_PING=True,
    )
    assert prod.DB_POOL_SIZE == 16
    assert prod.DB_MAX_OVERFLOW == 32
    assert prod.DB_POOL_TIMEOUT == 45
    assert prod.DB_POOL_RECYCLE == 900
    assert prod.DB_POOL_PRE_PING is True


def test_build_engine_kwargs_dialect_selection_and_protected_db_guard():
    sqlite_kwargs = build_engine_kwargs("sqlite:///./data/disposable_10b1_test.db")
    assert sqlite_kwargs["connect_args"] == {"check_same_thread": False, "timeout": 30.0}
    assert "pool_size" not in sqlite_kwargs

    prod_settings = Settings(
        ENV="production",
        SECRET_KEY="x" * 40,
        DATABASE_URL="postgresql+psycopg://app:secret@db.internal:5432/edunavika",
        DB_POOL_SIZE=12,
        DB_MAX_OVERFLOW=24,
        DB_POOL_TIMEOUT=20,
        DB_POOL_RECYCLE=1200,
        DB_POOL_PRE_PING=True,
    )
    pg_kwargs = build_engine_kwargs(prod_settings.DATABASE_URL, prod_settings)
    assert pg_kwargs["pool_size"] == 12
    assert pg_kwargs["max_overflow"] == 24
    assert pg_kwargs["pool_timeout"] == 20
    assert pg_kwargs["pool_recycle"] == 1200
    assert pg_kwargs["pool_pre_ping"] is True
    assert "connect_args" not in pg_kwargs

    with pytest.raises(RuntimeError, match="protected"):
        build_engine_kwargs("sqlite:///./edunavika.db")


def test_disposable_alembic_upgrade_downgrade_portability(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "sprint10b1_portable.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config("backend/alembic.ini")
    command.upgrade(cfg, "head")
    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    try:
        with eng.connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert rev == "l8a9b0c1d2e3"
    finally:
        eng.dispose()

    # Verify downgrade through e025394444f5 (portable sa.JSON) and back to head
    command.downgrade(cfg, "7bc787ffc064")
    command.upgrade(cfg, "head")
    eng2 = create_engine(db_url, connect_args={"check_same_thread": False})
    try:
        with eng2.connect() as conn:
            rev2 = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert rev2 == "l8a9b0c1d2e3"
    finally:
        eng2.dispose()


def test_alembic_percent_encoded_url_roundtrip_and_credential_masking():
    from urllib.parse import quote
    from sqlalchemy.engine.url import make_url
    from backend.app.core.db_guard import mask_db_credentials, validate_migration_target

    raw_secret = "p@ss#word%100:?/"
    encoded_secret = quote(raw_secret, safe="")
    pg_url = f"postgresql+psycopg://edunavika_migrator:{encoded_secret}@127.0.0.1:5432/edunavika_pg_test"

    validated = validate_migration_target(pg_url)
    cfg = Config("backend/alembic.ini")
    cfg.set_main_option("sqlalchemy.url", validated.replace("%", "%%"))
    roundtripped = cfg.get_main_option("sqlalchemy.url")
    assert roundtripped == pg_url
    assert make_url(roundtripped).password == raw_secret

    masked = mask_db_credentials(pg_url)
    assert encoded_secret not in masked
    assert "p@ss" not in masked
    assert masked == "postgresql+psycopg://edunavika_migrator:***@127.0.0.1:5432/edunavika_pg_test"

    # Also verify unencoded '@' / '#' in a raw error string is masked completely
    unencoded = f"postgresql+psycopg://edunavika_migrator:{raw_secret}@127.0.0.1:5432/edunavika_pg_test"
    masked_unencoded = mask_db_credentials(unencoded)
    assert "word" not in masked_unencoded
    assert masked_unencoded == "postgresql+psycopg://edunavika_migrator:***@127.0.0.1:5432/edunavika_pg_test"

    # Malformed URL with secret must not echo secret in ValueError
    with pytest.raises(ValueError) as exc_info:
        build_engine_kwargs(f"postgresql+psycopg://user:{encoded_secret}@127.0.0.1:badport/db")
    assert encoded_secret not in str(exc_info.value)


def test_dual_dialect_guard_and_offline_postgresql_ddl(monkeypatch: pytest.MonkeyPatch):
    import contextlib
    import io
    import os
    from types import SimpleNamespace
    from backend.app.core.db_guard import DEFAULT_REPO_ROOT, validate_test_dbapi_connection

    persistent_db_path = os.path.normcase(os.path.realpath(str(DEFAULT_REPO_ROOT / "edunavika.db")))

    # Fake psycopg connection on exact allowlisted DB + loopback host must pass without calling PRAGMA
    class _FakePsycopgConn:
        __module__ = "psycopg.pq"
        info = SimpleNamespace(dbname="edunavika_pg_test", host="127.0.0.1")

        def cursor(self):
            raise AssertionError("PRAGMA cursor() should not be called on non-SQLite connections")

    validate_test_dbapi_connection(_FakePsycopgConn(), persistent_db_path)

    # Substring DB name, non-loopback host, and unsupported driver must all fail closed
    class _SubstringPgConn:
        __module__ = "psycopg.pq"
        info = SimpleNamespace(dbname="edunavika_test_prod", host="127.0.0.1")

    with pytest.raises(RuntimeError, match="DATABASE ISOLATION VIOLATION"):
        validate_test_dbapi_connection(_SubstringPgConn(), persistent_db_path)

    class _RemotePgConn:
        __module__ = "psycopg.pq"
        info = SimpleNamespace(dbname="edunavika_pg_test", host="10.0.0.5")

    with pytest.raises(RuntimeError, match="DATABASE ISOLATION VIOLATION"):
        validate_test_dbapi_connection(_RemotePgConn(), persistent_db_path)

    class _UnsupportedConn:
        __module__ = "pymysql.connections"
        info = SimpleNamespace(dbname="edunavika_pg_test", host="127.0.0.1")

    with pytest.raises(RuntimeError, match="DATABASE ISOLATION VIOLATION"):
        validate_test_dbapi_connection(_UnsupportedConn(), persistent_db_path)

    # Generate offline PostgreSQL DDL through b2c3d4e5f6a7 (pre-live-inspector migrations) and verify zero PRAGMAs
    buf = io.StringIO()
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:5432/edunavika_pg_test")
    cfg = Config("backend/alembic.ini")
    with contextlib.redirect_stdout(buf):
        command.upgrade(cfg, "b2c3d4e5f6a7", sql=True)
    ddl = buf.getvalue()
    assert "CREATE TABLE" in ddl
    assert "PRAGMA" not in ddl.upper()


def test_authentication_service_create_and_rotate_contract(db_session):
    import uuid
    from backend.app.domain.enums import UserRole
    from backend.app.models.core_models import User
    from backend.app.services.authentication_service import AuthenticationService

    uid = str(uuid.uuid4())
    db_session.add(
        User(
            id=uid,
            name="Contract User",
            email=f"contract_{uuid.uuid4().hex[:6]}@example.com",
            hashed_password="x",
            role=UserRole.STUDENT,
            is_active=True,
        )
    )
    db_session.commit()

    svc = AuthenticationService(db_session)
    sess, raw_refresh, raw_csrf = svc.create_session(uid)
    assert sess.user_id == uid
    assert raw_refresh and raw_csrf

    rotated = svc.rotate(raw_refresh)
    assert rotated is not None
    child_sess, new_refresh, new_csrf = rotated
    assert child_sess.parent_session_id == sess.id
    assert new_refresh != raw_refresh
    assert new_csrf != raw_csrf

    # Replay of superseded refresh token must fail closed (None)
    assert svc.rotate(raw_refresh) is None


def test_reverse_table_cleanup_allows_consecutive_unique_inserts(db_session):
    import uuid
    from backend.app.models import Base
    from backend.app.models.curriculum_models import Standard

    for _run in range(2):
        std = Standard(grade_number=11, name=f"Std 11 Repeat {uuid.uuid4().hex[:4]}", is_active=True)
        db_session.add(std)
        db_session.commit()
        assert db_session.query(Standard).filter(Standard.grade_number == 11).count() == 1

        # Same FK-safe reverse-order cleanup used by PostgreSQL integration fixture
        for table in reversed(Base.metadata.sorted_tables):
            db_session.execute(table.delete())
        db_session.commit()
        assert db_session.query(Standard).count() == 0
