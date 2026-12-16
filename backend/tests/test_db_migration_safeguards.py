"""
Permanent Migration Safeguards & Fail-Closed Target Validation Tests.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys

import pytest

from backend.app.core.db_guard import (
    mask_db_credentials,
    validate_migration_target,
    validate_writable_database_target,
)


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_missing_or_empty_migration_target_rejected():
    for bad in (None, "", "   "):
        with pytest.raises(RuntimeError, match="no explicit migration target configured"):
            validate_migration_target(bad, repo_root=REPO_ROOT)


def test_protected_historical_database_aliases_rejected():
    aliases = [
        "sqlite:///./edunavika.db",
        "sqlite:///edunavika.db",
        "sqlite:///./data/../edunavika.db",
        f"sqlite:///{(REPO_ROOT / 'edunavika.db').as_posix()}",
        f"sqlite:///{str(REPO_ROOT / 'EduNavika.DB').replace(os.sep, '/').lower()}",
    ]
    for url in aliases:
        with pytest.raises(RuntimeError, match="protected historical database"):
            validate_migration_target(url, repo_root=REPO_ROOT)


def test_historical_backup_and_incident_directories_rejected():
    for url in (
        "sqlite:///./backups/c1_verified_backup_20261130.db",
        "sqlite:///./data/incident_recovery/edunavika_incident_20261216/edunavika.db",
    ):
        with pytest.raises(RuntimeError, match="protected directory"):
            validate_migration_target(url, repo_root=REPO_ROOT)


def test_runtime_db_disposable_db_and_postgresql_permitted(tmp_path):
    assert validate_migration_target("sqlite:///./data/edunavika_runtime.db", repo_root=REPO_ROOT)
    disp = f"sqlite:///{(tmp_path / 'disposable.db').as_posix()}"
    assert validate_migration_target(disp, repo_root=REPO_ROOT) == disp

    pg = "postgresql://researcher:super_secret_pw@db.example.com:5432/edunavika"
    assert validate_migration_target(pg, repo_root=REPO_ROOT) == pg
    masked = mask_db_credentials(pg)
    assert "super_secret_pw" not in masked
    assert "***" in masked


def test_alembic_cli_fails_closed_without_database_url_and_migrates_disposable_db(tmp_path):
    hist_db = REPO_ROOT / "edunavika.db"
    before_sha = hashlib.sha256(hist_db.read_bytes()).hexdigest() if hist_db.exists() else None

    env_no_db = os.environ.copy()
    env_no_db.pop("DATABASE_URL", None)

    fail_proc = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        cwd=str(REPO_ROOT),
        env=env_no_db,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert fail_proc.returncode != 0
    assert "no explicit migration target configured" in (fail_proc.stderr + fail_proc.stdout)

    # Disposable DB migration succeeds via -x db_url=...
    disp_db = tmp_path / "alembic_disposable.db"
    ok_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "backend/alembic.ini",
            "-x",
            f"db_url=sqlite:///{disp_db.as_posix()}",
            "upgrade",
            "head",
        ],
        cwd=str(REPO_ROOT),
        env=env_no_db,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ok_proc.returncode == 0, ok_proc.stderr + ok_proc.stdout
    assert disp_db.exists()

    if before_sha is not None:
        after_sha = hashlib.sha256(hist_db.read_bytes()).hexdigest()
        assert after_sha == before_sha


def test_application_writable_db_guard_and_conflicting_alembic_targets(tmp_path):
    # Writable connection to edunavika.db or backups/ is blocked
    with pytest.raises(RuntimeError, match="protected historical database"):
        validate_writable_database_target("sqlite:///./edunavika.db", repo_root=REPO_ROOT)
    with pytest.raises(RuntimeError, match="protected directory"):
        validate_writable_database_target("sqlite:///./backups/c1_verified_backup_20261130.db", repo_root=REPO_ROOT)

    # Read-only ?mode=ro WITHOUT uri=true is rejected; file:...?mode=ro&uri=true is permitted and SQLite-enforced
    with pytest.raises(RuntimeError, match="protected historical database"):
        validate_writable_database_target("sqlite:///./edunavika.db?mode=ro", repo_root=REPO_ROOT)

    import sqlite3
    from sqlalchemy import create_engine, text

    rep = tmp_path / "ro_replica.db"
    c = sqlite3.connect(str(rep))
    c.execute("CREATE TABLE t (id INT)")
    c.commit()
    c.close()

    ro_uri = f"sqlite:///file:{rep.as_posix()}?mode=ro&uri=true"
    assert validate_writable_database_target(ro_uri, repo_root=REPO_ROOT) == ro_uri
    ro_engine = create_engine(ro_uri, connect_args={"uri": True})
    with ro_engine.connect() as conn:
        with pytest.raises(Exception, match="readonly"):
            conn.execute(text("INSERT INTO t VALUES (1)"))
    ro_engine.dispose()

    assert validate_writable_database_target("sqlite:///./data/edunavika_runtime.db", repo_root=REPO_ROOT)

    # Conflicting -x db_url and DATABASE_URL fail closed
    env_conflict = os.environ.copy()
    env_conflict["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'one.db').as_posix()}"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "backend/alembic.ini",
            "-x",
            f"db_url=sqlite:///{(tmp_path / 'two.db').as_posix()}",
            "upgrade",
            "head",
        ],
        cwd=str(REPO_ROOT),
        env=env_conflict,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode != 0
    assert "conflicting migration targets" in (proc.stderr + proc.stdout)
