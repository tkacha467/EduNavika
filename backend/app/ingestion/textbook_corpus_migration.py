"""
Stage 1.7.12.8: Unified Three-Step Textbook Corpus Migration Orchestrator.

Executes in strict sequence on an explicit, non-protected SQLite database path:
  1. Corpus reconciliation (Part-II chapters, topics, textbook_pages FKs, learning_contents)
  2. Provenance backfill (reuses `provenance_backfill.run_provenance_backfill`)
  3. Section-role classification (reuses `section_role_classifier.classify_page_section_role`
     and `merge_section_role_metadata`)
  4. Post-migration integrity & metadata validation

Transaction & recovery design:
  Because `run_provenance_backfill()` opens and manages its own SQLite connection
  and `BEGIN IMMEDIATE` transaction (to stay independently callable without nested
  write locks), the orchestrator uses three sequential atomic `BEGIN IMMEDIATE`
  transactions backed by a **mandatory, SHA-256-verified backup-first checkpoint**
  before `--apply` may run.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
from typing import Any, Dict, List, Optional, Sequence
import uuid

from backend.app.domain.enums import ContentType
from backend.app.ingestion.provenance_backfill import (
    PROTECTED_DB_NAMES,
    run_provenance_backfill,
)
from backend.app.ingestion.schemas import CleanedPage, PageQualityStatus
from backend.app.ingestion.section_role_classifier import (
    ClassificationStatus,
    SectionRole,
    classify_page_section_role,
    is_section_role_eligible_for_explanation,
    merge_section_role_metadata,
)
from backend.app.ingestion.structure import StructureParser


DEFAULT_TARGET_BOOKS: tuple[str, ...] = (
    "Std 11 Physics (Part 2)",
    "Std 12 Physics (Part 2)",
    "Std 12 Mathematics (Part 2)",
)


def _norm_title(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def assert_not_protected_db(db_path: Path) -> None:
    norm = str(db_path.resolve()).replace("\\", "/").lower()
    if norm in PROTECTED_DB_NAMES:
        raise PermissionError(
            f"Refusing to run textbook corpus migration on protected database: {db_path}"
        )


def verify_backup_evidence(db_path: Path, backup_path: Optional[Path]) -> Dict[str, Any]:
    """Require an existing, distinct, integrity-checked backup matching `db_path` pre-migration SHA-256."""
    if backup_path is None:
        raise ValueError("--apply requires --backup-path pointing to a verified pre-migration backup.")
    bp = Path(backup_path)
    assert_not_protected_db(bp)
    if not bp.exists():
        raise FileNotFoundError(f"Backup file does not exist: {bp}")
    if bp.resolve() == db_path.resolve():
        raise ValueError("--backup-path must be distinct from --db-path.")

    conn = sqlite3.connect(f"file:{bp.as_posix()}?mode=ro", uri=True)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()
    if integrity != "ok":
        raise RuntimeError(f"Backup failed PRAGMA integrity_check: {integrity}")

    db_sha = file_sha256(db_path)
    bp_sha = file_sha256(bp)
    if db_sha != bp_sha:
        raise RuntimeError(
            f"Backup SHA-256 ({bp_sha}) does not match pre-migration database SHA-256 ({db_sha})."
        )
    return {"backup_path": str(bp), "backup_sha256": bp_sha, "integrity": integrity}


def restore_from_backup(backup_path: Path | str, target_db_path: Path | str) -> Dict[str, Any]:
    """Safely restore `target_db_path` from a verified backup with byte-for-byte SHA-256 parity."""
    bp = Path(backup_path)
    dst = Path(target_db_path)
    assert_not_protected_db(dst)
    if not bp.exists():
        raise FileNotFoundError(f"Backup file not found: {bp}")

    check_conn = sqlite3.connect(f"file:{bp.as_posix()}?mode=ro", uri=True)
    try:
        integrity = check_conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        check_conn.close()
    if integrity != "ok":
        raise RuntimeError(f"Cannot restore from corrupt backup (integrity={integrity}): {bp}")

    shutil.copy2(bp, dst)

    bp_sha = file_sha256(bp)
    dst_sha = file_sha256(dst)
    if bp_sha != dst_sha:
        raise RuntimeError("Restore verification failed: SHA-256 mismatch after backup restore.")
    return {"restored": True, "sha256": dst_sha, "byte_parity": True, "integrity": integrity}


def run_corpus_reconciliation(
    db_path: Path | str,
    *,
    apply: bool = False,
    target_books: Sequence[str] = DEFAULT_TARGET_BOOKS,
    _fail_mid_transaction: bool = False,
) -> Dict[str, Any]:
    """
    Step 1: Reconcile Part-II chapters, topics, textbook_pages FKs, and learning_contents.
    Dry-run by default (`apply=False`). Explicit `BEGIN IMMEDIATE` + `ROLLBACK` on apply.
    """
    target = Path(db_path)
    assert_not_protected_db(target)
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}")

    uri = f"file:{target.as_posix()}?mode=ro" if not apply else str(target)
    conn = sqlite3.connect(uri, uri=(not apply))
    parser = StructureParser()
    qs = next(iter(PageQualityStatus))
    stats: Dict[str, Any] = {
        "apply": apply,
        "ch_matched": 0,
        "ch_inserted": 0,
        "tp_matched": 0,
        "tp_inserted": 0,
        "pages_updated": 0,
        "lc_inserted": 0,
        "lc_skipped_existing": 0,
    }

    try:
        cur = conn.cursor()
        if apply:
            cur.execute("BEGIN IMMEDIATE")
        try:
            for title in target_books:
                tb_row = cur.execute(
                    "SELECT id, subject_id, edition FROM textbook_volumes WHERE title=?",
                    (title,),
                ).fetchone()
                if not tb_row:
                    continue
                tb_id, subject_id, edition = tb_row
                existing_chapters = list(
                    cur.execute(
                        "SELECT id, chapter_number, title, source_reference "
                        "FROM chapters WHERE subject_id=?",
                        (subject_id,),
                    ).fetchall()
                )
                page_rows = cur.execute(
                    "SELECT id, pdf_page_number, printed_page_number, cleaned_text, "
                    "verification_status, chapter_id, topic_id "
                    "FROM textbook_pages WHERE textbook_id=? ORDER BY pdf_page_number",
                    (tb_id,),
                ).fetchall()
                cleaned = [
                    CleanedPage(
                        document_id=tb_id,
                        pdf_page_number=r[1],
                        printed_page_number=r[2],
                        cleaned_text=r[3] or "",
                        quality_status=qs,
                    )
                    for r in page_rows
                ]
                chapters_cand = parser.parse_structure(cleaned)

                page_to_ch: Dict[int, str] = {}
                page_to_tp: Dict[int, str] = {}
                tp_title_map: Dict[str, str] = {}
                max_ch_num = cur.execute(
                    "SELECT COALESCE(MAX(chapter_number), 0) FROM chapters WHERE subject_id=?",
                    (subject_id,),
                ).fetchone()[0]

                for ch_c in chapters_cand:
                    cand_norm = _norm_title(ch_c.chapter_title)
                    matched_ch_id: Optional[str] = None
                    for cid, _cnum, ctitle, _cref in existing_chapters:
                        if _norm_title(ctitle) == cand_norm:
                            matched_ch_id = cid
                            break
                    if not matched_ch_id:
                        for cid, cnum, ctitle, _cref in existing_chapters:
                            enorm = _norm_title(ctitle)
                            if (
                                cnum == ch_c.chapter_number
                                and enorm
                                and cand_norm
                                and (enorm in cand_norm or cand_norm in enorm)
                            ):
                                matched_ch_id = cid
                                break

                    if matched_ch_id:
                        stats["ch_matched"] += 1
                        ch_id = matched_ch_id
                        existing_topics = list(
                            cur.execute(
                                "SELECT id, topic_order, title FROM topics WHERE chapter_id=?",
                                (ch_id,),
                            ).fetchall()
                        )
                    else:
                        ch_num_taken = any(r[1] == ch_c.chapter_number for r in existing_chapters)
                        if ch_num_taken:
                            max_ch_num += 1
                            target_num = max_ch_num
                        else:
                            target_num = ch_c.chapter_number
                            max_ch_num = max(max_ch_num, target_num)
                        ch_id = str(uuid.uuid4())
                        src_ref = (
                            f"{title} | Ch {ch_c.chapter_number}: "
                            f"{ch_c.source_reference or ch_c.chapter_title}"
                        )
                        if apply:
                            cur.execute(
                                "INSERT INTO chapters (id, subject_id, chapter_number, title, "
                                "source_reference, is_active, created_at, updated_at) "
                                "VALUES (?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))",
                                (ch_id, subject_id, target_num, ch_c.chapter_title, src_ref),
                            )
                        existing_chapters.append((ch_id, target_num, ch_c.chapter_title, src_ref))
                        existing_topics = []
                        stats["ch_inserted"] += 1

                    for pnum in range(ch_c.start_pdf_page, ch_c.end_pdf_page + 1):
                        page_to_ch[pnum] = ch_id

                    for tp_c in ch_c.topics:
                        tnorm = _norm_title(tp_c.topic_title)
                        tp_id: Optional[str] = None
                        for tid, tord, ttitle in existing_topics:
                            if _norm_title(ttitle) == tnorm or tord == tp_c.topic_order:
                                tp_id = tid
                                break
                        if tp_id:
                            stats["tp_matched"] += 1
                        else:
                            tp_id = str(uuid.uuid4())
                            if apply:
                                cur.execute(
                                    "INSERT INTO topics (id, chapter_id, topic_order, title, "
                                    "learning_objectives, is_active, created_at, updated_at) "
                                    "VALUES (?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))",
                                    (
                                        tp_id,
                                        ch_id,
                                        tp_c.topic_order,
                                        tp_c.topic_title,
                                        f"Master {tp_c.topic_title} from {title} ({edition}).",
                                    ),
                                )
                            existing_topics.append((tp_id, tp_c.topic_order, tp_c.topic_title))
                            stats["tp_inserted"] += 1

                        tp_title_map[tp_id] = tp_c.topic_title
                        # Never allow an unresolved LOW_CONFIDENCE topic to overwrite page_to_tp
                        if tp_c.confidence.value == "LOW_CONFIDENCE":
                            continue
                        for pnum in range(tp_c.start_pdf_page, tp_c.end_pdf_page + 1):
                            page_to_tp[pnum] = tp_id

                for page_id, pnum, _printed, txt, v_status, cur_ch, cur_tp in page_rows:
                    ch_id = page_to_ch.get(pnum)
                    tp_id = page_to_tp.get(pnum)
                    if (ch_id or tp_id) and (cur_ch != ch_id or cur_tp != tp_id):
                        stats["pages_updated"] += 1
                        if apply:
                            cur.execute(
                                "UPDATE textbook_pages SET chapter_id=?, topic_id=? "
                                "WHERE id=? AND (chapter_id IS NOT ? OR topic_id IS NOT ?)",
                                (ch_id, tp_id, page_id, ch_id, tp_id),
                            )

                    if tp_id and txt and txt.strip() and v_status != "BLANK":
                        exists_lc = cur.execute(
                            "SELECT 1 FROM learning_contents WHERE topic_id=? AND source_page=?",
                            (tp_id, pnum),
                        ).fetchone()
                        if exists_lc:
                            stats["lc_skipped_existing"] += 1
                        else:
                            stats["lc_inserted"] += 1
                            if apply:
                                cur.execute(
                                    "INSERT INTO learning_contents "
                                    "(id, topic_id, content_type, title, content_text, "
                                    "source_document, source_page, source_reference, "
                                    "chunk_identifier, created_at, updated_at) "
                                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
                                    (
                                        str(uuid.uuid4()),
                                        tp_id,
                                        ContentType.TEXT.value,
                                        f"{tp_title_map[tp_id]} (p. {pnum})",
                                        txt,
                                        title,
                                        pnum,
                                        f"{title} | PDF p.{pnum}",
                                        f"stage14_{tb_id[:8]}_p{pnum}",
                                    ),
                                )

            if _fail_mid_transaction:
                raise RuntimeError("Injected failure during corpus reconciliation.")

            if apply:
                conn.commit()
        except Exception:
            if apply:
                conn.rollback()
            raise
    finally:
        conn.close()

    return stats


def run_section_role_classification(
    db_path: Path | str,
    *,
    apply: bool = False,
    _fail_mid_transaction: bool = False,
) -> Dict[str, Any]:
    """
    Step 3: Classify `learning_contents` using the existing deterministic section-role classifier.
    Preserves unrelated metadata keys and never overwrites existing VERIFIED classifications.
    """
    target = Path(db_path)
    assert_not_protected_db(target)
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}")

    uri = f"file:{target.as_posix()}?mode=ro" if not apply else str(target)
    conn = sqlite3.connect(uri, uri=(not apply))
    roles: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    updated = 0
    unchanged = 0
    malformed = 0

    try:
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT id, title, content_text, content_metadata FROM learning_contents"
        ).fetchall()

        if apply:
            cur.execute("BEGIN IMMEDIATE")
        try:
            for lc_id, title, content_text, raw_meta in rows:
                if isinstance(raw_meta, str) and raw_meta:
                    try:
                        parsed = json.loads(raw_meta)
                        if not isinstance(parsed, dict):
                            malformed += 1
                            continue
                    except (ValueError, TypeError):
                        malformed += 1
                        continue

                cls_info = classify_page_section_role(content_text, title=title or "")
                new_str, changed = merge_section_role_metadata(raw_meta, cls_info)
                merged = json.loads(new_str)
                roles[str(merged.get("section_role", "MISSING"))] += 1
                statuses[str(merged.get("classification_status", "MISSING"))] += 1
                if changed:
                    updated += 1
                    if apply:
                        cur.execute(
                            "UPDATE learning_contents SET content_metadata=? WHERE id=?",
                            (new_str, lc_id),
                        )
                else:
                    unchanged += 1

            if _fail_mid_transaction:
                raise RuntimeError("Injected failure during section-role classification.")

            if apply:
                conn.commit()
        except Exception:
            if apply:
                conn.rollback()
            raise
    finally:
        conn.close()

    return {
        "apply": apply,
        "total_rows": len(rows),
        "updated": updated,
        "unchanged": unchanged,
        "malformed_skipped": malformed,
        "section_roles": dict(roles),
        "classification_statuses": dict(statuses),
    }


def verify_corpus_state(db_path: Path | str) -> Dict[str, Any]:
    """Read-only structural, enum, provenance, and section-role verification."""
    target = Path(db_path)
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}")

    conn = sqlite3.connect(f"file:{target.as_posix()}?mode=ro", uri=True)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk_errors = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        chapters = conn.execute("SELECT COUNT(*) FROM chapters").fetchone()[0]
        topics = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        lc_total = conn.execute("SELECT COUNT(*) FROM learning_contents").fetchone()[0]

        orphans = {
            "topic_to_chapter": conn.execute(
                "SELECT COUNT(*) FROM topics t LEFT JOIN chapters c ON t.chapter_id=c.id WHERE c.id IS NULL"
            ).fetchone()[0],
            "chapter_to_subject": conn.execute(
                "SELECT COUNT(*) FROM chapters c LEFT JOIN subjects s ON c.subject_id=s.id WHERE s.id IS NULL"
            ).fetchone()[0],
            "lc_to_topic": conn.execute(
                "SELECT COUNT(*) FROM learning_contents lc LEFT JOIN topics t ON lc.topic_id=t.id WHERE t.id IS NULL"
            ).fetchone()[0],
            "page_to_chapter": conn.execute(
                "SELECT COUNT(*) FROM textbook_pages p LEFT JOIN chapters c ON p.chapter_id=c.id "
                "WHERE p.chapter_id IS NOT NULL AND c.id IS NULL"
            ).fetchone()[0],
            "page_to_topic": conn.execute(
                "SELECT COUNT(*) FROM textbook_pages p LEFT JOIN topics t ON p.topic_id=t.id "
                "WHERE p.topic_id IS NOT NULL AND t.id IS NULL"
            ).fetchone()[0],
        }
        duplicates = {
            "lc_topic_page": conn.execute(
                "SELECT COUNT(*) FROM (SELECT topic_id, source_page, COUNT(*) c "
                "FROM learning_contents GROUP BY topic_id, source_page HAVING c > 1)"
            ).fetchone()[0],
            "chunk_identifier": conn.execute(
                "SELECT COUNT(*) FROM (SELECT chunk_identifier, COUNT(*) c "
                "FROM learning_contents WHERE chunk_identifier IS NOT NULL "
                "GROUP BY chunk_identifier HAVING c > 1)"
            ).fetchone()[0],
            "chapter_number": conn.execute(
                "SELECT COUNT(*) FROM (SELECT subject_id, chapter_number, COUNT(*) c "
                "FROM chapters GROUP BY subject_id, chapter_number HAVING c > 1)"
            ).fetchone()[0],
            "topic_order": conn.execute(
                "SELECT COUNT(*) FROM (SELECT chapter_id, topic_order, COUNT(*) c "
                "FROM topics GROUP BY chapter_id, topic_order HAVING c > 1)"
            ).fetchone()[0],
        }

        valid_ct = {e.name for e in ContentType} | {e.value for e in ContentType}
        ct_rows = conn.execute(
            "SELECT content_type, COUNT(*) FROM learning_contents GROUP BY content_type"
        ).fetchall()
        invalid_ct = {str(k): v for k, v in ct_rows if str(k) not in valid_ct}

        meta_null = 0
        meta_malformed = 0
        tb_id_present = 0
        eligible_body = 0
        missing_sr = 0
        missing_cs = 0
        false_verified_glyph = 0
        sr_dist: Counter[str] = Counter()
        cs_dist: Counter[str] = Counter()
        pm_dist: Counter[str] = Counter()

        for (raw_meta,) in conn.execute("SELECT content_metadata FROM learning_contents").fetchall():
            if raw_meta is None or raw_meta == "":
                meta_null += 1
                missing_sr += 1
                missing_cs += 1
                continue
            try:
                m = json.loads(raw_meta)
                if not isinstance(m, dict):
                    meta_malformed += 1
                    continue
            except (ValueError, TypeError):
                meta_malformed += 1
                continue

            if m.get("textbook_id"):
                tb_id_present += 1
            sr = m.get("section_role")
            cs = m.get("classification_status")
            pm = m.get("provenance_method")
            if sr is None:
                missing_sr += 1
            else:
                sr_dist[str(sr)] += 1
            if cs is None:
                missing_cs += 1
            else:
                cs_dist[str(cs)] += 1
            if pm is not None:
                pm_dist[str(pm)] += 1
            if is_section_role_eligible_for_explanation(m):
                eligible_body += 1
            if sr == SectionRole.GLYPH_CORRUPTED.value and cs == ClassificationStatus.VERIFIED.value:
                false_verified_glyph += 1
    finally:
        conn.close()

    failures: List[str] = []
    if integrity != "ok":
        failures.append(f"integrity_check={integrity}")
    if fk_errors != 0:
        failures.append(f"fk_errors={fk_errors}")
    if any(v != 0 for v in orphans.values()):
        failures.append(f"orphans={orphans}")
    if any(v != 0 for v in duplicates.values()):
        failures.append(f"duplicates={duplicates}")
    if invalid_ct:
        failures.append(f"invalid_content_types={invalid_ct}")
    if meta_malformed != 0:
        failures.append(f"meta_malformed={meta_malformed}")
    if false_verified_glyph != 0:
        failures.append(f"false_verified_glyph={false_verified_glyph}")
    if missing_sr != 0 or missing_cs != 0:
        failures.append(f"missing_classification(sr={missing_sr}, cs={missing_cs})")
    if tb_id_present != lc_total:
        failures.append(f"textbook_id_coverage={tb_id_present}/{lc_total}")

    return {
        "ok": len(failures) == 0,
        "failures": failures,
        "integrity": integrity,
        "fk_errors": fk_errors,
        "counts": {"chapters": chapters, "topics": topics, "learning_contents": lc_total},
        "orphans": orphans,
        "duplicates": duplicates,
        "invalid_content_types": invalid_ct,
        "meta_null": meta_null,
        "meta_malformed": meta_malformed,
        "textbook_id_present": tb_id_present,
        "missing_section_role": missing_sr,
        "missing_classification_status": missing_cs,
        "false_verified_glyph": false_verified_glyph,
        "explanation_eligible_body": eligible_body,
        "section_role_dist": dict(sr_dist),
        "classification_status_dist": dict(cs_dist),
        "provenance_method_dist": dict(pm_dist),
    }


def run_unified_migration(
    db_path: Path | str,
    *,
    mode: str = "dry-run",
    backup_path: Optional[Path | str] = None,
    target_books: Sequence[str] = DEFAULT_TARGET_BOOKS,
    _fail_at_stage: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute unified three-step migration in `dry-run`, `verify-only`, or `apply` mode.
    `_fail_at_stage` is reserved for deterministic failure-injection tests.
    """
    if mode not in ("dry-run", "apply", "verify-only"):
        raise ValueError(f"Unsupported mode: {mode}")

    target = Path(db_path)
    if mode != "verify-only":
        assert_not_protected_db(target)
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}")

    result: Dict[str, Any] = {
        "mode": mode,
        "db_path": str(target),
        "backup_verification": None,
        "reconciliation": None,
        "provenance_backfill": None,
        "section_role_classification": None,
        "validation": None,
    }

    if mode == "verify-only":
        result["validation"] = verify_corpus_state(target)
        return result

    apply = mode == "apply"
    if apply:
        result["backup_verification"] = verify_backup_evidence(
            target, Path(backup_path) if backup_path is not None else None
        )

    # Step 1: Corpus reconciliation
    result["reconciliation"] = run_corpus_reconciliation(
        target,
        apply=apply,
        target_books=target_books,
        _fail_mid_transaction=(_fail_at_stage == "reconcile"),
    )

    # Step 2: Provenance backfill (reuses existing module)
    if _fail_at_stage == "backfill":
        raise RuntimeError("Injected failure before/during provenance backfill.")
    result["provenance_backfill"] = run_provenance_backfill(target, apply=apply)

    # Step 3: Section-role classification (reuses existing deterministic classifier)
    result["section_role_classification"] = run_section_role_classification(
        target,
        apply=apply,
        _fail_mid_transaction=(_fail_at_stage == "classify"),
    )

    # Step 4: Post-migration validation
    validation = verify_corpus_state(target)
    if _fail_at_stage == "validate":
        validation = dict(validation)
        validation["ok"] = False
        validation["failures"] = list(validation["failures"]) + ["injected_validation_failure"]
        result["validation"] = validation
        raise RuntimeError("Injected failure during post-migration validation.")

    result["validation"] = validation
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Unified 3-step textbook corpus migration orchestrator (clone-safe)."
    )
    parser.add_argument("--db-path", required=True, help="Explicit path to target SQLite database.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Compute changes without writing (default).")
    group.add_argument("--apply", action="store_true", help="Apply migration (requires --backup-path).")
    group.add_argument("--verify-only", action="store_true", help="Validate database state read-only.")
    parser.add_argument(
        "--backup-path",
        default=None,
        help="Path to verified pre-migration backup (required for --apply).",
    )
    args = parser.parse_args(argv)

    mode = "apply" if args.apply else ("verify-only" if args.verify_only else "dry-run")
    res = run_unified_migration(args.db_path, mode=mode, backup_path=args.backup_path)
    print(json.dumps(res, indent=2))
    if mode in ("apply", "verify-only") and not res["validation"]["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
