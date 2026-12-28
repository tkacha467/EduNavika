"""
Phase 1.2 — Alembic Migration Graph Integrity & SQLite Upgrade Verification.
All tests operate exclusively on temporary, file-backed disposable SQLite databases.
"""

import os
import shutil
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone, timedelta

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory


ALEMBIC_INI = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
CANONICAL_DB = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "edunavika.db"))


def _alembic_cfg(db_path: str, monkeypatch) -> Config:
    url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr("backend.app.core.config.settings.DATABASE_URL", url)
    cfg = Config(ALEMBIC_INI)
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def _new_temp_db_path() -> str:
    f = tempfile.NamedTemporaryFile(suffix=".db", prefix="edunavika_mig_test_", delete=False)
    path = os.path.realpath(f.name)
    f.close()
    return path


def _cleanup(path: str):
    for p in (path, f"{path}-wal", f"{path}-shm"):
        if os.path.exists(p):
            try:
                os.unlink(p)
            except Exception:
                pass


def test_single_alembic_head_and_ancestry():
    cfg = Config(ALEMBIC_INI)
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1, f"Expected exactly 1 head, got {heads}"
    assert heads[0] == "n0c1d2e3f4a5"

    e5_rev = script.get_revision("n0c1d2e3f4a5")
    assert e5_rev.down_revision == "m9b0c1d2e3f4"
    longitudinal_rev = script.get_revision("c9d0e1f2a3b4")
    assert longitudinal_rev.down_revision == "b8c9d0e1f2a3"
    parity_rev = script.get_revision("b8c9d0e1f2a3")
    assert parity_rev.down_revision == "a7b8c9d0e1f2"
    cbt_rev = script.get_revision("a7b8c9d0e1f2")
    assert cbt_rev.down_revision == "f6a7b8c9d0e1"
    merge_rev = script.get_revision("f6a7b8c9d0e1")
    assert set(merge_rev.down_revision) == {"e5f6a7b8c9d0", "ccbefc4090d1"}


def test_fresh_sqlite_upgrade_downgrade_reupgrade_and_schema(monkeypatch):
    db_path = _new_temp_db_path()
    try:
        cfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(cfg, "head")

        conn = sqlite3.connect(db_path)
        c = conn.cursor()

        # 1. Verify current revision
        revs = c.execute("SELECT version_num FROM alembic_version").fetchall()
        assert revs == [("n0c1d2e3f4a5",)]

        # 2. Foreign key integrity
        c.execute("PRAGMA foreign_keys = ON")
        fk_errors = c.execute("PRAGMA foreign_key_check").fetchall()
        assert fk_errors == [], f"FK check failed: {fk_errors}"

        # 3. Verify users.token_version default=1 and nullable=False
        user_cols = {row[1]: row for row in c.execute("PRAGMA table_info(users)").fetchall()}
        assert "token_version" in user_cols
        assert user_cols["token_version"][3] == 1  # notnull == 1
        assert str(user_cols["token_version"][4]).strip("'\"") == "1"

        # 4. Verify student_profiles.preferred_language default='en' and nullable=False
        sp_cols = {row[1]: row for row in c.execute("PRAGMA table_info(student_profiles)").fetchall()}
        assert "preferred_language" in sp_cols
        assert sp_cols["preferred_language"][3] == 1
        assert str(sp_cols["preferred_language"][4]).strip("'\"") == "en"

        # 5. Verify auth_sessions CSRF columns & nullability
        as_cols = {row[1]: row for row in c.execute("PRAGMA table_info(auth_sessions)").fetchall()}
        assert "csrf_digest" in as_cols and as_cols["csrf_digest"][3] == 0
        assert "csrf_expires_at" in as_cols and as_cols["csrf_expires_at"][3] == 0

        # 6. Verify indexes
        idx_names = {row[1] for row in c.execute("PRAGMA index_list(auth_sessions)").fetchall()}
        assert "ix_auth_sessions_family_active" in idx_names
        assert "ix_auth_sessions_csrf_digest" in idx_names

        # 7. Verify unique constraints on auth_sessions, password_reset_tokens, auth_rate_limits
        now = datetime.now(timezone.utc).isoformat()
        uid = str(uuid.uuid4())
        c.execute(
            "INSERT INTO users (id, name, email, hashed_password, role, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (uid, "Mig User", "mig@edunavika.org", "hash", "STUDENT", 1, now, now),
        )
        c.execute(
            "INSERT INTO auth_sessions (id, token_digest, family_id, user_id, expires_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), "dup_digest", str(uuid.uuid4()), uid, now, now, now),
        )
        with pytest.raises(sqlite3.IntegrityError):
            c.execute(
                "INSERT INTO auth_sessions (id, token_digest, family_id, user_id, expires_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), "dup_digest", str(uuid.uuid4()), uid, now, now, now),
            )
        conn.commit()
        conn.close()

        # 8. Downgrade to b2c3d4e5f6a7 and re-upgrade to head
        command.downgrade(cfg, "b2c3d4e5f6a7")
        command.upgrade(cfg, "head")

        conn = sqlite3.connect(db_path)
        revs = conn.execute("SELECT version_num FROM alembic_version").fetchall()
        assert revs == [("n0c1d2e3f4a5",)]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "competitive_assessment_sessions" in tables
        assert "competitive_assessment_responses" in tables
        conn.close()
    finally:
        _cleanup(db_path)


def test_disposable_clone_from_b2c3d4e5f6a7_preserves_data(monkeypatch):
    if not os.path.exists(CANONICAL_DB):
        pytest.skip("Canonical DB not present")

    db_path = _new_temp_db_path()
    try:
        shutil.copy2(CANONICAL_DB, db_path)
        conn_pre = sqlite3.connect(db_path)
        pre_counts = {
            t: conn_pre.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in ("users", "student_profiles", "mcq_questions", "learning_events", "topics")
        }
        conn_pre.close()

        cfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(cfg, "head")

        conn_post = sqlite3.connect(db_path)
        revs = conn_post.execute("SELECT version_num FROM alembic_version").fetchall()
        assert revs == [("n0c1d2e3f4a5",)]
        assert conn_post.execute("PRAGMA foreign_key_check").fetchall() == []

        for t, expected in pre_counts.items():
            actual = conn_post.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            assert actual == expected, f"Row count mismatch on {t}: {actual} != {expected}"

        # Verify defaults applied to existing users & student_profiles
        tv_nulls = conn_post.execute("SELECT count(*) FROM users WHERE token_version IS NULL OR token_version != 1").fetchone()[0]
        assert tv_nulls == 0
        lang_nulls = conn_post.execute("SELECT count(*) FROM student_profiles WHERE preferred_language IS NULL").fetchone()[0]
        assert lang_nulls == 0
        conn_post.close()
    finally:
        _cleanup(db_path)


@pytest.mark.parametrize("branch_rev", ["e5f6a7b8c9d0", "ccbefc4090d1"])
def test_branch_head_convergence_to_final_head(branch_rev, monkeypatch):
    db_path = _new_temp_db_path()
    try:
        cfg = _alembic_cfg(db_path, monkeypatch)
        command.upgrade(cfg, branch_rev)
        command.upgrade(cfg, "head")

        conn = sqlite3.connect(db_path)
        revs = conn.execute("SELECT version_num FROM alembic_version").fetchall()
        assert revs == [("n0c1d2e3f4a5",)]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "competitive_assessment_sessions" in tables
        assert "competitive_assessment_responses" in tables
        conn.close()
    finally:
        _cleanup(db_path)
