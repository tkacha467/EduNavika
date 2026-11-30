"""
Test migration lifecycle for Phase 1.3K: User token_version.

Verifies:
1. Revision e5f6a7b8c9d0 upgrades cleanly from d4e5f6a7b8c9 on a clean disposable database.
2. token_version column exists on users after upgrade with server_default='1'.
3. Existing user records correctly receive token_version=1 upon upgrade.
4. Revision e5f6a7b8c9d0 downgrades cleanly back to d4e5f6a7b8c9.
5. Dropped column token_version no longer exists after downgrade.
6. Canonical database is NEVER touched.
"""

import os
import tempfile
import sqlite3
import pytest
from alembic.config import Config
from alembic import command
from sqlalchemy import create_engine, MetaData, Table, Column, String, Integer


def test_token_version_migration_upgrade_and_downgrade():
    """Verifies reversible token_version migration lifecycle on a temporary disposable database."""
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", prefix="alembic_token_ver_test_", delete=False)
    tmp_path = os.path.realpath(tmp_db.name)
    tmp_db.close()

    old_env_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_path}"

    try:
        # 1. Prepare schema representing prior state (up to d4e5f6a7b8c9)
        engine = create_engine(f"sqlite:///{tmp_path}")
        meta = MetaData()
        users_table = Table(
            "users",
            meta,
            Column("id", String(36), primary_key=True),
            Column("email", String(255), nullable=False),
        )
        meta.create_all(engine)

        # Seed existing user to test default value assignment
        with engine.begin() as conn:
            conn.execute(users_table.insert().values(id="pre-existing-user-1", email="user1@example.com"))

        engine.dispose()

        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        alembic_ini = os.path.join(repo_root, "backend", "alembic.ini")
        cfg = Config(alembic_ini)
        cfg.set_main_option("script_location", os.path.join(repo_root, "backend", "alembic"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{tmp_path}")

        # Stamp at d4e5f6a7b8c9
        command.stamp(cfg, "d4e5f6a7b8c9")

        # 2. Upgrade to e5f6a7b8c9d0
        command.upgrade(cfg, "e5f6a7b8c9d0")

        # Verify column and default on pre-existing row
        conn = sqlite3.connect(tmp_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(users)")
        columns = {row[1]: row for row in cursor.fetchall()}
        assert "token_version" in columns, "token_version column missing after upgrade!"

        cursor.execute("SELECT token_version FROM users WHERE id = 'pre-existing-user-1'")
        val = cursor.fetchone()[0]
        assert val == 1, f"Pre-existing user did not receive token_version=1 default, got {val}"
        conn.close()

        # 3. Downgrade back to d4e5f6a7b8c9
        command.downgrade(cfg, "d4e5f6a7b8c9")

        # Verify column is dropped
        conn = sqlite3.connect(tmp_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(users)")
        columns_after = {row[1]: row for row in cursor.fetchall()}
        assert "token_version" not in columns_after, "token_version was not removed after downgrade!"
        conn.close()

    finally:
        if old_env_db is not None:
            os.environ["DATABASE_URL"] = old_env_db
        else:
            os.environ.pop("DATABASE_URL", None)

        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

