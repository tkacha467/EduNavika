"""Focused tests for MAC-READY-01 preflight and curriculum handoff verification tools."""

from __future__ import annotations

import json
import socket
import sqlite3
from pathlib import Path

from scripts.macos_preflight import collect_preflight, mask_database_url
from scripts.verify_curriculum_handoff_db import compute_sha256, verify_sqlite_handoff


def test_mask_database_url_hides_credentials() -> None:
    masked = mask_database_url("postgresql+psycopg://edunavika_user:s3cr3t@127.0.0.1:5432/edunavika")
    assert "s3cr3t" not in masked
    assert "edunavika_user:***@127.0.0.1:5432/edunavika" in masked
    assert mask_database_url("sqlite:///./data/edunavika_runtime.db") == "sqlite:///./data/edunavika_runtime.db"


def test_collect_preflight_detects_port_conflict_and_reports_structure(monkeypatch, tmp_path: Path) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        busy_port = sock.getsockname()[1]
        monkeypatch.setenv("EDUNAVIKA_BACKEND_PORT", str(busy_port))
        monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://tester:secretpw@127.0.0.1:5432/db")

        report = collect_preflight(repo_root=tmp_path, profile="runtime")
        assert report["ports"]["backend_port"] == busy_port
        assert report["ports"]["backend_in_use"] is True
        assert any(str(busy_port) in w for w in report["warnings"])
        assert "secretpw" not in json.dumps(report)


def _create_sample_db(db_path: Path, with_fk_violation: bool = False) -> None:
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version (version_num) VALUES ('n0c1d2e3f4a5')")
        conn.execute("CREATE TABLE subjects (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.execute(
            "CREATE TABLE chapters (id INTEGER PRIMARY KEY, subject_id INTEGER REFERENCES subjects(id))"
        )
        conn.execute("INSERT INTO subjects (id, name) VALUES (1, 'Physics')")
        conn.execute("INSERT INTO chapters (id, subject_id) VALUES (10, 1)")
        if with_fk_violation:
            conn.commit()
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("INSERT INTO chapters (id, subject_id) VALUES (11, 999)")
        conn.commit()
    finally:
        conn.close()


def test_verify_sqlite_handoff_passes_valid_db(tmp_path: Path) -> None:
    db_path = tmp_path / "valid.db"
    _create_sample_db(db_path)
    sha = compute_sha256(db_path)

    result = verify_sqlite_handoff(
        db_path=db_path,
        expected_sha256=sha,
        expected_revision="n0c1d2e3f4a5",
    )
    assert result["passed"] is True
    assert result["integrity_ok"] is True
    assert result["foreign_key_violations"] == []
    assert result["alembic_revisions"] == ["n0c1d2e3f4a5"]
    assert result["row_counts"]["subjects"] == 1
    assert result["row_counts"]["chapters"] == 1


def test_verify_sqlite_handoff_detects_sha_revision_and_fk_errors(tmp_path: Path) -> None:
    db_path = tmp_path / "broken.db"
    _create_sample_db(db_path, with_fk_violation=True)
    wal_path = tmp_path / "broken.db-wal"
    wal_path.write_bytes(b"1234")

    result = verify_sqlite_handoff(
        db_path=db_path,
        expected_sha256="0" * 64,
        expected_revision="p1q2r3s4t5u6",
    )
    assert result["passed"] is False
    assert len(result["foreign_key_violations"]) == 1
    assert any("SHA-256 mismatch" in e for e in result["errors"])
    assert any("Schema revision mismatch" in e for e in result["errors"])
    assert any("Non-empty WAL sidecar" in w for w in result["warnings"])
    assert wal_path.exists()
