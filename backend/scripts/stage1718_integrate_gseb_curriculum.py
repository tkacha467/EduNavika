"""
Stage 1.7.18: Clone-First, Schema-Aware GSEB Std 11-12 Curriculum & Textbook Integration.

Safely merges validated curriculum & textbook corpus from a read-only snapshot of
`data/ce3b_staging.db` into a **disposable candidate clone** of `data/demo/edunavika_final_rc.db`.

Strict safety guarantees:
  - Hard-refuses ALL protected original database paths.
  - Opens source snapshot strictly in SQLite URI read-only mode (`mode=ro`).
  - Remaps `standards.id` explicitly by `grade_number` (11 -> dst Std 11, 12 -> dst Std 12);
    preserves destination Standard 10 untouched.
  - Preserves UUIDs for subjects, chapters, topics, curriculum_concepts, textbook_volumes,
    textbook_pages, and learning_contents so `content_metadata.textbook_id` stays exact.
  - Single explicit `BEGIN IMMEDIATE` transaction with automatic `ROLLBACK` on error.
  - 100% idempotent (`INSERT OR IGNORE` by primary key; detects conflicts explicitly).
  - Never modifies users, student_profiles, teacher_profiles, auth_sessions, or passwords.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any, Dict, List

PROTECTED_ORIGINS = frozenset(
    {
        "d:/edunavika/edunavika.db",
        "d:/edunavika/data/edunavika_runtime.db",
        "d:/edunavika/data/ce3b_staging.db",
        "d:/edunavika/data/demo/edunavika_final_rc.db",
    }
)

INTEGRATION_TABLES: tuple[str, ...] = (
    "subjects",
    "chapters",
    "topics",
    "textbook_volumes",
    "curriculum_concepts",
    "textbook_pages",
    "learning_contents",
)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def assert_not_protected(path: Path) -> None:
    norm = str(path.resolve()).replace("\\", "/").lower()
    if norm in PROTECTED_ORIGINS:
        raise PermissionError(f"Refusing to modify protected database: {path}")


def _table_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    return [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]


def integrate_curriculum(
    source_path: Path,
    candidate_path: Path,
    *,
    dry_run: bool = False,
) -> Dict[str, Any]:
    assert_not_protected(candidate_path)
    if not source_path.exists():
        raise FileNotFoundError(f"Source snapshot not found: {source_path}")
    if not candidate_path.exists():
        raise FileNotFoundError(f"Candidate DB not found: {candidate_path}")

    src = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(
        f"file:{candidate_path.as_posix()}?mode=ro" if dry_run else str(candidate_path),
        uri=dry_run,
    )
    report: Dict[str, Any] = {
        "dry_run": dry_run,
        "source_path": str(source_path),
        "candidate_path": str(candidate_path),
        "standard_id_map": {},
        "tables": {},
        "conflicts": [],
    }

    try:
        # 1. Explicit Standard mapping by grade_number (never assume identical UUIDs)
        src_stds = {
            r[1]: r[0]
            for r in src.execute("SELECT id, grade_number FROM standards WHERE grade_number IN (11, 12)").fetchall()
        }
        dst_stds = {
            r[1]: r[0]
            for r in dst.execute("SELECT id, grade_number FROM standards WHERE grade_number IN (11, 12)").fetchall()
        }
        std_map: Dict[str, str] = {}
        for grade in (11, 12):
            if grade not in src_stds or grade not in dst_stds:
                raise RuntimeError(f"Missing Standard {grade} in source ({src_stds}) or destination ({dst_stds}).")
            std_map[src_stds[grade]] = dst_stds[grade]
        report["standard_id_map"] = std_map

        # Pre-check identical column lists across all integration tables
        table_cols: Dict[str, List[str]] = {}
        for t in INTEGRATION_TABLES:
            sc = _table_columns(src, t)
            dc = _table_columns(dst, t)
            if not sc or not dc or sc != dc:
                raise RuntimeError(f"Schema mismatch on table '{t}': src={sc} vs dst={dc}")
            table_cols[t] = sc

        # Capture existing user IDs & password hash digest check before merge
        pre_users = sorted(
            (r[0], r[1], r[2], hashlib.sha256((r[3] or "").encode("utf-8")).hexdigest())
            for r in dst.execute("SELECT id, role, is_active, hashed_password FROM users").fetchall()
        )

        if not dry_run:
            dst.execute("PRAGMA foreign_keys = ON")
            dst.execute("BEGIN IMMEDIATE")

        try:
            for t in INTEGRATION_TABLES:
                cols = table_cols[t]
                col_list = ", ".join(f'"{c}"' for c in cols)
                placeholders = ", ".join("?" for _ in cols)
                id_idx = cols.index("id")
                std_idx = cols.index("standard_id") if "standard_id" in cols else None

                existing_ids = {r[0] for r in dst.execute(f'SELECT id FROM "{t}"').fetchall()}
                src_rows = src.execute(f'SELECT {col_list} FROM "{t}"').fetchall()
                inserted = 0
                skipped = 0
                to_insert: List[tuple] = []

                for row in src_rows:
                    row_list = list(row)
                    if std_idx is not None and row_list[std_idx] in std_map:
                        row_list[std_idx] = std_map[row_list[std_idx]]
                    elif std_idx is not None and row_list[std_idx] is not None:
                        report["conflicts"].append(
                            {"table": t, "id": row_list[id_idx], "reason": f"unmapped standard_id={row_list[std_idx]}"}
                        )
                        continue

                    rid = row_list[id_idx]
                    if rid in existing_ids:
                        skipped += 1
                    else:
                        to_insert.append(tuple(row_list))
                        inserted += 1

                if not dry_run and to_insert:
                    dst.executemany(
                        f'INSERT INTO "{t}" ({col_list}) VALUES ({placeholders})',
                        to_insert,
                    )

                report["tables"][t] = {
                    "source_rows": len(src_rows),
                    "inserted": inserted,
                    "skipped_existing": skipped,
                    "candidate_total": (len(existing_ids) + inserted),
                }

            if report["conflicts"]:
                raise RuntimeError(f"Aborted due to {len(report['conflicts'])} mapping conflicts.")

            if not dry_run:
                fk_err = dst.execute("PRAGMA foreign_key_check").fetchall()
                if fk_err:
                    raise RuntimeError(f"Foreign-key violation detected before commit: {fk_err[:5]}")
                dst.commit()
        except Exception:
            if not dry_run:
                dst.rollback()
            raise

        # Verify zero mutations to existing users (hashes never logged!)
        post_users = sorted(
            (r[0], r[1], r[2], hashlib.sha256((r[3] or "").encode("utf-8")).hexdigest())
            for r in dst.execute("SELECT id, role, is_active, hashed_password FROM users").fetchall()
        )
        assert pre_users == post_users, "User preservation check failed!"
        report["users_preserved"] = len(post_users)
        report["user_hashes_unchanged"] = True
        report["integrity_check"] = dst.execute("PRAGMA integrity_check").fetchone()[0]
        report["fk_errors"] = len(dst.execute("PRAGMA foreign_key_check").fetchall())
    finally:
        dst.close()
        src.close()

    return report


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 1.7.18 clone-only GSEB curriculum integration.")
    parser.add_argument("--source", required=True, help="Read-only source staging snapshot path.")
    parser.add_argument("--candidate", required=True, help="Disposable candidate DB path.")
    parser.add_argument("--dry-run", action="store_true", help="Compute counts without modifying candidate.")
    args = parser.parse_args(argv)
    res = integrate_curriculum(Path(args.source), Path(args.candidate), dry_run=args.dry_run)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
