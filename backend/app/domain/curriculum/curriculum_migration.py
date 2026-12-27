"""Versioned curriculum semantic migration planner and disposable applicator.

Provides read-only migration planning (dry-run validation), SQLite Backup API
disposable cloning, and atomic, idempotent application on allowlisted disposable
SQLite databases while strictly protecting canonical/historical databases and
learner history.
"""

from __future__ import annotations

import sqlite3
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parents[4]
RETIRED_GRADES: frozenset[int] = frozenset({9, 10})
PROTECTED_DB_FILENAMES: frozenset[str] = frozenset(
    {
        "edunavika.db",
        "edunavika_runtime.db",
        "ce3b_staging_reconstructed.db",
        "ce3b_staging_work.db",
    }
)
PROTECTED_ABSOLUTE_PATHS: frozenset[Path] = frozenset(
    {
        (REPO_ROOT / "edunavika.db").resolve(),
        (REPO_ROOT / "data" / "edunavika_runtime.db").resolve(),
        (REPO_ROOT / "data" / "recovery" / "validated" / "nl03r" / "ce3b_staging_reconstructed.db").resolve(),
        (REPO_ROOT / "data" / "recovery" / "validated" / "nl_validate" / "ce3b_staging_work.db").resolve(),
    }
)
ALLOWLISTED_DISPOSABLE_ROOTS: tuple[Path, ...] = (
    (REPO_ROOT / "data" / "staging").resolve(),
    (REPO_ROOT / "data" / "demo").resolve(),
    Path(tempfile.gettempdir()).resolve(),
)


@dataclass(frozen=True)
class TopicMigrationProposal:
    """Proposed semantic update, retirement, or creation for a curriculum topic."""

    topic_id: str
    chapter_id: str
    new_title: str
    new_description: str
    semantic_status: str = "SOURCE_SECTION_PROPOSED"
    source_reference: str | None = None
    action: str = "REASSIGN_PLACEHOLDER"  # REASSIGN_PLACEHOLDER | RETIRE_PLACEHOLDER | CREATE_NEW_TOPIC
    topic_order: int | None = None


def _is_valid_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


def _is_within_root(target: Path, root: Path) -> bool:
    try:
        target.relative_to(root)
        return True
    except ValueError:
        return False


def assert_safe_disposable_target(target_db_path: str | Path) -> Path:
    """Enforce path-based + filename-based + allowlist protection against protected DBs."""
    resolved = Path(target_db_path).resolve()
    if resolved.name in PROTECTED_DB_FILENAMES or resolved in PROTECTED_ABSOLUTE_PATHS:
        raise PermissionError(f"Refusing to modify protected database: {resolved}")
    if not any(_is_within_root(resolved, root) for root in ALLOWLISTED_DISPOSABLE_ROOTS):
        raise PermissionError(
            f"Target path {resolved} is outside allowlisted disposable directories: {ALLOWLISTED_DISPOSABLE_ROOTS}"
        )
    return resolved


def create_disposable_copy(source_db_path: str | Path, disposable_db_path: str | Path) -> Path:
    """Create a consistent disposable SQLite copy using the SQLite Backup API."""
    src_resolved = Path(source_db_path).resolve()
    if not src_resolved.exists():
        raise FileNotFoundError(f"Source database not found: {src_resolved}")
    dst_resolved = assert_safe_disposable_target(disposable_db_path)
    dst_resolved.parent.mkdir(parents=True, exist_ok=True)
    if dst_resolved.exists():
        dst_resolved.unlink()

    src_conn = sqlite3.connect(f"file:{src_resolved.as_posix()}?mode=ro", uri=True)
    dst_conn = sqlite3.connect(str(dst_resolved))
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()
    return dst_resolved


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    resolved = db_path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Database not found: {resolved}")
    uri = f"file:{resolved.as_posix()}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def _extract_grade_number(standard_name: str | None) -> int | None:
    if not standard_name:
        return None
    for token in str(standard_name).replace("-", " ").split():
        if token.isdigit():
            return int(token)
    return None


def plan_curriculum_migration(
    proposals: Sequence[TopicMigrationProposal],
    target_db_path: str | Path,
) -> dict[str, Any]:
    """Validate proposed semantic topic updates against a target SQLite DB (read-only)."""
    db_path = Path(target_db_path)
    conn = _connect_readonly(db_path)
    try:
        cur = conn.cursor()
        chapter_rows = cur.execute(
            """
            SELECT c.id, c.title, s.name, st.name
            FROM chapters c
            JOIN subjects s ON c.subject_id = s.id
            JOIN standards st ON s.standard_id = st.id
            """
        ).fetchall()
        chapters_by_id = {
            cid: {"chapter_title": ctitle, "subject_name": sname, "standard_name": stname}
            for cid, ctitle, sname, stname in chapter_rows
        }

        topic_rows = cur.execute(
            """
            SELECT t.id, t.chapter_id, t.title, t.description, t.is_active, c.title, s.name, st.name
            FROM topics t
            JOIN chapters c ON t.chapter_id = c.id
            JOIN subjects s ON c.subject_id = s.id
            JOIN standards st ON s.standard_id = st.id
            """
        ).fetchall()
        topics_by_id: dict[str, dict[str, Any]] = {}
        titles_by_chapter: dict[str, dict[str, str]] = {}
        for tid, cid, title, desc, is_active, ctitle, sname, stname in topic_rows:
            topics_by_id[tid] = {
                "topic_id": tid,
                "chapter_id": cid,
                "title": title,
                "description": desc,
                "is_active": is_active,
                "chapter_title": ctitle,
                "subject_name": sname,
                "standard_name": stname,
            }
            if is_active:
                titles_by_chapter.setdefault(cid, {})[str(title).strip().lower()] = tid

        valid_proposals: list[dict[str, Any]] = []
        rejected_proposals: list[dict[str, Any]] = []
        learner_history_counts: dict[str, dict[str, int]] = {}
        proposed_titles_by_chapter: dict[str, dict[str, str]] = {}

        for prop in proposals:
            reasons: list[str] = []
            if not _is_valid_uuid(prop.topic_id):
                reasons.append("INVALID_TOPIC_UUID")
            if not _is_valid_uuid(prop.chapter_id):
                reasons.append("INVALID_CHAPTER_UUID")
            if not prop.new_title or not prop.new_title.strip():
                reasons.append("EMPTY_TITLE")

            if prop.action == "CREATE_NEW_TOPIC":
                ch_info = chapters_by_id.get(prop.chapter_id)
                if ch_info is None and "INVALID_CHAPTER_UUID" not in reasons:
                    reasons.append("CHAPTER_NOT_FOUND")
                elif ch_info is not None:
                    grade_num = _extract_grade_number(ch_info["standard_name"])
                    if grade_num in RETIRED_GRADES:
                        reasons.append(f"RETIRED_GRADE_{grade_num}")
                    norm_title = prop.new_title.strip().lower()
                    existing_owner = titles_by_chapter.get(prop.chapter_id, {}).get(norm_title)
                    if existing_owner is not None and existing_owner != prop.topic_id:
                        reasons.append("DUPLICATE_TITLE_IN_CHAPTER")
                    batch_owner = proposed_titles_by_chapter.get(prop.chapter_id, {}).get(norm_title)
                    if batch_owner is not None and batch_owner != prop.topic_id:
                        reasons.append("DUPLICATE_TITLE_IN_PROPOSAL_BATCH")
                    proposed_titles_by_chapter.setdefault(prop.chapter_id, {})[norm_title] = prop.topic_id
            else:
                existing = topics_by_id.get(prop.topic_id)
                if existing is None and "INVALID_TOPIC_UUID" not in reasons:
                    reasons.append("TOPIC_NOT_FOUND")
                elif existing is not None:
                    if existing["chapter_id"] != prop.chapter_id:
                        reasons.append("CHAPTER_MISMATCH")
                    grade_num = _extract_grade_number(existing["standard_name"])
                    if grade_num in RETIRED_GRADES:
                        reasons.append(f"RETIRED_GRADE_{grade_num}")

                    ev_cnt = cur.execute(
                        "SELECT COUNT(*) FROM learning_events WHERE topic_id = ?",
                        (prop.topic_id,),
                    ).fetchone()[0]
                    tp_cnt = cur.execute(
                        "SELECT COUNT(*) FROM topic_performances WHERE topic_id = ?",
                        (prop.topic_id,),
                    ).fetchone()[0]
                    learner_history_counts[prop.topic_id] = {
                        "learning_events": int(ev_cnt),
                        "topic_performances": int(tp_cnt),
                    }
                    if ev_cnt > 0 or tp_cnt > 0:
                        reasons.append("LEARNER_HISTORY_EXISTS")

                    if prop.action != "RETIRE_PLACEHOLDER":
                        norm_title = prop.new_title.strip().lower()
                        existing_owner = titles_by_chapter.get(prop.chapter_id, {}).get(norm_title)
                        if existing_owner is not None and existing_owner != prop.topic_id:
                            reasons.append("DUPLICATE_TITLE_IN_CHAPTER")
                        batch_owner = proposed_titles_by_chapter.get(prop.chapter_id, {}).get(norm_title)
                        if batch_owner is not None and batch_owner != prop.topic_id:
                            reasons.append("DUPLICATE_TITLE_IN_PROPOSAL_BATCH")
                        proposed_titles_by_chapter.setdefault(prop.chapter_id, {})[norm_title] = prop.topic_id

            if reasons:
                rejected_proposals.append(
                    {
                        "topic_id": prop.topic_id,
                        "chapter_id": prop.chapter_id,
                        "new_title": prop.new_title,
                        "action": prop.action,
                        "reasons": reasons,
                    }
                )
            else:
                old_title = topics_by_id.get(prop.topic_id, {}).get("title", "")
                valid_proposals.append(
                    {
                        "topic_id": prop.topic_id,
                        "chapter_id": prop.chapter_id,
                        "old_title": old_title,
                        "new_title": prop.new_title.strip(),
                        "new_description": prop.new_description.strip(),
                        "semantic_status": prop.semantic_status,
                        "source_reference": prop.source_reference,
                        "action": prop.action,
                        "topic_order": prop.topic_order or 999,
                    }
                )

        status = "READY" if not rejected_proposals else "BLOCKED"
        return {
            "status": status,
            "target_db": str(db_path.resolve()),
            "total_proposals": len(proposals),
            "valid_count": len(valid_proposals),
            "rejected_count": len(rejected_proposals),
            "valid_proposals": valid_proposals,
            "rejected_proposals": rejected_proposals,
            "learner_history_counts": learner_history_counts,
        }
    finally:
        conn.close()


def apply_curriculum_migration_disposable(
    proposals: Sequence[TopicMigrationProposal],
    disposable_db_path: str | Path,
    version_tag: str = "ed-curriculum-02-v2",
    simulate_failure_after_first: bool = False,
) -> dict[str, Any]:
    """Apply validated semantic topic updates atomically to an allowlisted disposable SQLite DB."""
    db_path = assert_safe_disposable_target(disposable_db_path)

    plan = plan_curriculum_migration(proposals, db_path)
    if plan["status"] != "READY":
        raise ValueError(
            f"Migration plan is BLOCKED with {plan['rejected_count']} rejected proposal(s): "
            f"{plan['rejected_proposals']}"
        )

    conn = sqlite3.connect(str(db_path))
    conn.isolation_level = None
    applied_count = 0
    skipped_idempotent_count = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        cur = conn.cursor()
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ed_curriculum_version_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_tag TEXT NOT NULL,
                topic_id TEXT NOT NULL,
                chapter_id TEXT NOT NULL,
                action TEXT NOT NULL,
                old_title TEXT NOT NULL,
                new_title TEXT NOT NULL,
                semantic_status TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )

        for item in plan["valid_proposals"]:
            action = item["action"]
            row = cur.execute(
                "SELECT title, description, is_active FROM topics WHERE id = ?",
                (item["topic_id"],),
            ).fetchone()

            if action == "CREATE_NEW_TOPIC":
                if row is not None and row[0] == item["new_title"]:
                    skipped_idempotent_count += 1
                    continue
                cur.execute(
                    """
                    INSERT INTO topics (
                        id, chapter_id, topic_order, title, description, is_active, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        item["topic_id"],
                        item["chapter_id"],
                        item["topic_order"],
                        item["new_title"],
                        item["new_description"],
                        now_iso,
                        now_iso,
                    ),
                )
                cur_title = ""
            elif action == "RETIRE_PLACEHOLDER":
                if row is None:
                    raise RuntimeError(f"Topic missing: {item['topic_id']}")
                cur_title, _cur_desc, cur_active = row
                if cur_active == 0:
                    skipped_idempotent_count += 1
                    continue
                cur.execute(
                    "UPDATE topics SET is_active = 0, updated_at = ? WHERE id = ?",
                    (now_iso, item["topic_id"]),
                )
            else:
                if row is None:
                    raise RuntimeError(f"Topic vanished mid-transaction: {item['topic_id']}")
                cur_title, cur_desc, cur_active = row
                if cur_title == item["new_title"] and (cur_desc or "") == item["new_description"] and cur_active == 1:
                    skipped_idempotent_count += 1
                    continue
                cur.execute(
                    "UPDATE topics SET title = ?, description = ?, is_active = 1, updated_at = ? WHERE id = ?",
                    (item["new_title"], item["new_description"], now_iso, item["topic_id"]),
                )

            cur.execute(
                """
                INSERT INTO ed_curriculum_version_log (
                    version_tag, topic_id, chapter_id, action, old_title, new_title, semantic_status, applied_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_tag,
                    item["topic_id"],
                    item["chapter_id"],
                    action,
                    cur_title,
                    item["new_title"],
                    item["semantic_status"],
                    now_iso,
                ),
            )
            applied_count += 1

            if simulate_failure_after_first and applied_count == 1:
                raise RuntimeError("Simulated mid-migration failure for rollback verification")

        cur.execute("COMMIT")
        return {
            "status": "APPLIED",
            "disposable_db": str(db_path),
            "version_tag": version_tag,
            "applied_count": applied_count,
            "skipped_idempotent_count": skipped_idempotent_count,
            "rolled_back": False,
        }
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()
