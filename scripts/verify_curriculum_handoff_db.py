"""Read-only curriculum database handoff verification utility."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

INSPECTED_TABLES = (
    "users",
    "subjects",
    "chapters",
    "topics",
    "questions",
    "mcqs",
    "learning_contents",
    "competitive_papers",
    "syllabus_versions",
)


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sqlite_handoff(
    db_path: Path,
    expected_sha256: str | None = None,
    expected_revision: str | None = None,
) -> dict[str, Any]:
    resolved = db_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Database file not found: {resolved}")

    actual_sha256 = compute_sha256(resolved)
    wal_path = Path(f"{resolved}-wal")
    shm_path = Path(f"{resolved}-shm")
    wal_bytes = wal_path.stat().st_size if wal_path.is_file() else 0
    shm_bytes = shm_path.stat().st_size if shm_path.is_file() else 0

    warnings: list[str] = []
    errors: list[str] = []

    if wal_bytes > 0:
        warnings.append(
            f"Non-empty WAL sidecar detected ({wal_bytes} bytes); "
            "request a WAL-checkpointed snapshot before promotion"
        )

    if expected_sha256 and actual_sha256.lower() != expected_sha256.strip().lower():
        errors.append(
            f"SHA-256 mismatch: expected {expected_sha256.strip().lower()}, got {actual_sha256}"
        )

    uri = f"file:{resolved}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        integrity_rows = conn.execute("PRAGMA integrity_check").fetchall()
        integrity_messages = [row[0] for row in integrity_rows]
        integrity_ok = integrity_messages == ["ok"]
        if not integrity_ok:
            errors.append(f"SQLite integrity_check failed: {integrity_messages}")

        fk_rows = conn.execute("PRAGMA foreign_key_check").fetchall()
        fk_violations = [list(row) for row in fk_rows]
        if fk_violations:
            errors.append(f"Foreign key violations detected: {len(fk_violations)}")

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
        }

        alembic_revisions: list[str] = []
        if "alembic_version" in tables:
            alembic_revisions = [
                row[0] for row in conn.execute("SELECT version_num FROM alembic_version").fetchall()
            ]
        else:
            errors.append("alembic_version table is missing")

        if expected_revision and expected_revision not in alembic_revisions:
            errors.append(
                f"Schema revision mismatch: expected {expected_revision}, found {alembic_revisions}"
            )

        row_counts: dict[str, int] = {}
        for table in INSPECTED_TABLES:
            if table in tables:
                count = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                row_counts[table] = int(count)
    finally:
        conn.close()

    return {
        "db_path": str(resolved),
        "size_bytes": resolved.stat().st_size,
        "sha256": actual_sha256,
        "expected_sha256": expected_sha256,
        "wal_bytes": wal_bytes,
        "shm_bytes": shm_bytes,
        "integrity_ok": integrity_ok,
        "foreign_key_violations": fk_violations,
        "alembic_revisions": alembic_revisions,
        "expected_revision": expected_revision,
        "table_count": len(tables),
        "row_counts": row_counts,
        "warnings": warnings,
        "errors": errors,
        "passed": len(errors) == 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify curriculum SQLite database handoff")
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--expected-sha256", type=str, default=None)
    parser.add_argument("--expected-revision", type=str, default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    result = verify_sqlite_handoff(
        db_path=args.db,
        expected_sha256=args.expected_sha256,
        expected_revision=args.expected_revision,
    )

    if args.as_json:
        print(json.dumps(result, indent=2))
    else:
        print(f"DB: {result['db_path']} ({result['size_bytes']} bytes)")
        print(f"SHA-256: {result['sha256']}")
        print(f"Alembic: {result['alembic_revisions']}")
        print(
            f"Integrity OK: {result['integrity_ok']} | "
            f"FK violations: {len(result['foreign_key_violations'])}"
        )
        print(f"Row counts: {result['row_counts']}")
        for warn in result["warnings"]:
            print(f"WARNING: {warn}")
        for err in result["errors"]:
            print(f"ERROR: {err}")
        print(f"Passed: {result['passed']}")

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
