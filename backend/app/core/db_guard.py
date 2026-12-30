"""
Fail-Closed Migration & Database Target Safeguards.

Prevents Alembic or administrative scripts from ever migrating or mutating:
- The protected historical database (D:\\EduNavika\\edunavika.db)
- Historical backup directories (backups/)
- Incident recovery snapshots (data/incident_recovery/)
"""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Optional
from urllib.parse import unquote


DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]
_CRED_MASK_RE = re.compile(r"(://[^:/?#\s]+:)([^\s]+)(@[^@/?#\s]+)")
ALLOWED_PG_TEST_DATABASES = frozenset({"edunavika_pg_test"})
ALLOWED_PG_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_test_dbapi_connection(dbapi_connection: object, persistent_db_path: str) -> None:
    """
    Fail-closed test connection guard:
    - SQLite connections must never touch persistent edunavika.db.
    - PostgreSQL (psycopg) connections must target exact allowlisted edunavika_pg_test on loopback.
    - All other / unsupported connections fail closed.
    """
    import sqlite3

    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA database_list")
        for row in cursor.fetchall():
            db_file = row[2]
            if db_file:
                real_file = os.path.realpath(db_file).lower()
                if real_file == persistent_db_path or (real_file.endswith("edunavika.db") and "test" not in real_file):
                    cursor.close()
                    raise RuntimeError(
                        f"DATABASE ISOLATION VIOLATION: Test process attempted to open connection "
                        f"to persistent development database: {db_file}"
                    )
        cursor.close()
        return

    mod = getattr(type(dbapi_connection), "__module__", "")
    info = getattr(dbapi_connection, "info", None)
    dbname = getattr(info, "dbname", None)
    host = getattr(info, "host", None)
    if mod.startswith("psycopg") and dbname in ALLOWED_PG_TEST_DATABASES and host in ALLOWED_PG_LOOPBACK_HOSTS:
        return

    raise RuntimeError(
        f"DATABASE ISOLATION VIOLATION: Unsupported or non-isolated database connection "
        f"(module={mod!r}, dbname={dbname!r}, host={host!r})."
    )


def mask_db_credentials(db_url: str) -> str:
    """Mask password credentials in database URLs before logging or raising errors."""
    return _CRED_MASK_RE.sub(r"\1***\3", db_url or "")


def _extract_sqlite_filesystem_path(db_url: str, repo_root: Path) -> Optional[Path]:
    raw = db_url.strip()
    if not raw.lower().startswith("sqlite"):
        return None
    # Reject in-memory SQLite for persistent Alembic migrations
    if ":memory:" in raw.lower():
        raise RuntimeError("Migration aborted: in-memory SQLite URL is not a valid persistent migration target.")

    # Strip driver suffix like sqlite+pysqlite:///
    idx = raw.find("://")
    if idx == -1:
        raise RuntimeError(f"Migration aborted: malformed SQLite URL '{mask_db_credentials(raw)}'.")
    rest = raw[idx + 3 :]
    # Strip query string (e.g. ?mode=ro) and optional SQLite URI file: prefix
    rest = rest.split("?", 1)[0]
    rest = unquote(rest)
    if rest.lower().startswith("file:"):
        rest = rest[5:]

    # sqlite:///relative -> rest="/relative" -> strip 1 leading slash
    # sqlite:///D:/abs -> rest="/D:/abs" -> strip 1 leading slash
    if rest.startswith("/") and not rest.startswith("//"):
        rest = rest[1:]

    candidate = Path(rest)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    return candidate


def _normalized_real_path(p: Path) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(str(p))))


def validate_writable_database_target(
    db_url: Optional[str],
    *,
    repo_root: Optional[Path] = None,
) -> str:
    """
    Centralized fail-closed guard for application writable engine initialization.
    Permits explicitly read-only SQLite URIs (?mode=ro) and in-memory test DBs,
    while blocking writable connections to edunavika.db, backups/, or incident_recovery/.
    """
    if not db_url or not str(db_url).strip():
        raise RuntimeError("Database initialization aborted: empty DATABASE_URL.")
    cleaned = str(db_url).strip()
    if cleaned.lower().startswith("sqlite"):
        if ":memory:" in cleaned.lower():
            return cleaned
        if "?" in cleaned:
            from urllib.parse import parse_qs

            qs = parse_qs(cleaned.split("?", 1)[1].lower(), keep_blank_values=True)
            if qs.get("mode") == ["ro"] and qs.get("uri") == ["true"]:
                return cleaned
    return validate_migration_target(cleaned, repo_root=repo_root)


def validate_migration_target(
    db_url: Optional[str],
    *,
    repo_root: Optional[Path] = None,
) -> str:
    """
    Validate that an Alembic migration target is explicitly configured and NOT
    pointing to the protected historical database, backups/, or incident_recovery/.
    """
    if not db_url or not str(db_url).strip():
        raise RuntimeError(
            "Migration aborted: no explicit migration target configured. "
            "Set DATABASE_URL (e.g. sqlite:///./data/edunavika_runtime.db) or pass -x db_url=..."
        )

    cleaned = str(db_url).strip()
    root = (repo_root or DEFAULT_REPO_ROOT).resolve()

    if cleaned.lower().startswith("sqlite"):
        target_path = _extract_sqlite_filesystem_path(cleaned, root)
        assert target_path is not None

        protected_hist = root / "edunavika.db"
        backups_dir = root / "backups"
        incident_dir = root / "data" / "incident_recovery"

        norm_target = _normalized_real_path(target_path)
        norm_hist = _normalized_real_path(protected_hist)
        norm_backups = _normalized_real_path(backups_dir)
        norm_incident = _normalized_real_path(incident_dir)

        is_same_file = False
        if target_path.exists() and protected_hist.exists():
            try:
                is_same_file = os.path.samefile(target_path, protected_hist)
            except OSError:
                is_same_file = False

        if norm_target == norm_hist or norm_target.lower() == norm_hist.lower() or is_same_file:
            raise RuntimeError(
                "Migration aborted: target resolves to protected historical database 'edunavika.db'. "
                "Use the runtime database (sqlite:///./data/edunavika_runtime.db) or an isolated test database."
            )

        for forbidden_dir, label in (
            (norm_backups, "backups/"),
            (norm_incident, "data/incident_recovery/"),
        ):
            if norm_target == forbidden_dir or norm_target.startswith(forbidden_dir + os.sep):
                raise RuntimeError(
                    f"Migration aborted: target inside protected directory '{label}' is forbidden."
                )

        return cleaned

    # Non-SQLite (e.g., PostgreSQL)
    if "://" not in cleaned:
        raise RuntimeError("Migration aborted: invalid database URL format.")
    return cleaned
