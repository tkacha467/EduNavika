"""
Test migration lifecycle for Phase 1.3I: Session-Bound CSRF.

Verifies:
1. Revision d4e5f6a7b8c9 upgrades cleanly from c3d4e5f6a7b8 on a clean disposable database.
2. csrf_digest and csrf_expires_at columns and index exist on auth_sessions after upgrade.
3. Revision d4e5f6a7b8c9 downgrades cleanly back to c3d4e5f6a7b8.
4. Dropped columns and index no longer exist after downgrade.
5. Canonical database is NEVER touched.
"""

import os
import tempfile
import sqlite3
import pytest
from alembic.config import Config
from alembic import command
from sqlalchemy import create_engine, MetaData, Table, Column, String, DateTime, ForeignKey, Integer


def test_csrf_migration_upgrade_and_downgrade():
    """Verifies reversible migration lifecycle on a temporary disposable database."""
    # Create temporary database
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", prefix="alembic_csrf_test_", delete=False)
    tmp_path = os.path.realpath(tmp_db.name)
    tmp_db.close()

    old_env_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_path}"

    try:
        # Prepare schema at revision c3d4e5f6a7b8
        engine = create_engine(f"sqlite:///{tmp_path}")
        meta = MetaData()
        Table(
            "users",
            meta,
            Column("id", String(36), primary_key=True),
            Column("email", String(255), nullable=False),
        )
        Table(
            "auth_sessions",
            meta,
            Column("id", String(36), primary_key=True),
            Column("token_digest", String(64), nullable=False, unique=True),
            Column("family_id", String(36), nullable=False),
            Column("parent_session_id", String(36), ForeignKey("auth_sessions.id", ondelete="SET NULL")),
            Column("user_id", String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            Column("expires_at", DateTime(timezone=True), nullable=False),
            Column("revoked_at", DateTime(timezone=True)),
            Column("replaced_at", DateTime(timezone=True)),
            Column("reuse_detected_at", DateTime(timezone=True)),
            Column("created_at", DateTime(timezone=True), nullable=False),
            Column("updated_at", DateTime(timezone=True), nullable=False),
        )
        meta.create_all(engine)
        engine.dispose()

        # Prepare alembic config pointing to disposable DB
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        alembic_ini_path = os.path.join(repo_root, "backend", "alembic.ini")
        alembic_cfg = Config(alembic_ini_path)
        alembic_cfg.set_main_option("script_location", os.path.join(repo_root, "backend", "alembic"))
        alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{tmp_path}")

        # Stamp DB at c3d4e5f6a7b8
        command.stamp(alembic_cfg, "c3d4e5f6a7b8")

        # Verify columns before CSRF migration
        conn = sqlite3.connect(tmp_path)
        c = conn.cursor()
        c.execute("PRAGMA table_info(auth_sessions)")
        cols_before = [row[1] for row in c.fetchall()]
        conn.close()

        assert "token_digest" in cols_before
        assert "csrf_digest" not in cols_before
        assert "csrf_expires_at" not in cols_before

        # 1. Upgrade to revision d4e5f6a7b8c9 (adds CSRF binding)
        command.upgrade(alembic_cfg, "d4e5f6a7b8c9")

        # Verify columns after CSRF migration
        conn = sqlite3.connect(tmp_path)
        c = conn.cursor()
        c.execute("PRAGMA table_info(auth_sessions)")
        cols_after = [row[1] for row in c.fetchall()]
        c.execute("PRAGMA index_list(auth_sessions)")
        indexes = [row[1] for row in c.fetchall()]
        conn.close()

        assert "csrf_digest" in cols_after
        assert "csrf_expires_at" in cols_after
        assert "ix_auth_sessions_csrf_digest" in indexes

        # 2. Downgrade back to c3d4e5f6a7b8
        command.downgrade(alembic_cfg, "c3d4e5f6a7b8")

        # Verify columns after downgrade
        conn = sqlite3.connect(tmp_path)
        c = conn.cursor()
        c.execute("PRAGMA table_info(auth_sessions)")
        cols_downgrade = [row[1] for row in c.fetchall()]
        c.execute("PRAGMA index_list(auth_sessions)")
        indexes_downgrade = [row[1] for row in c.fetchall()]
        conn.close()

        assert "csrf_digest" not in cols_downgrade
        assert "csrf_expires_at" not in cols_downgrade
        assert "ix_auth_sessions_csrf_digest" not in indexes_downgrade

    finally:
        if old_env_db is not None:
            os.environ["DATABASE_URL"] = old_env_db
        else:
            os.environ.pop("DATABASE_URL", None)
        # Cleanup temporary database
        for f in [tmp_path, f"{tmp_path}-wal", f"{tmp_path}-shm"]:
            if os.path.exists(f):
                try:
                    os.unlink(f)
                except Exception:
                    pass
