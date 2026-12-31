"""
Stage 1.7.12.4: Controlled, Dry-Run-By-Default Textbook Provenance Backfill Utility.

Safely populates authoritative `textbook_id`, `textbook_title`, `volume_part`,
`pdf_page_number`, and `printed_page_number` into `learning_contents.content_metadata`:
- Dry-run enabled by default (`apply=False`).
- Hard-refuses protected database paths.
- Explicit BEGIN IMMEDIATE transaction with automatic ROLLBACK on error.
- Never overwrites conflicting `textbook_id` values or existing `verification_status`.
- 100% idempotent (uses `setdefault` for `provenance_method`).
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, Tuple


PROTECTED_DB_NAMES = frozenset(
    {
        "d:/edunavika/edunavika.db",
        "d:/edunavika/data/edunavika_runtime.db",
        "d:/edunavika/data/ce3b_staging.db",
    }
)


def _assert_not_protected(db_path: Path) -> None:
    norm = str(db_path.resolve()).replace("\\", "/").lower()
    if norm in PROTECTED_DB_NAMES:
        raise PermissionError(f"Refusing to run provenance backfill on protected database: {db_path}")


def run_provenance_backfill(
    db_path: Path | str,
    *,
    apply: bool = False,
) -> Dict[str, Any]:
    """
    Reconstruct authoritative textbook-volume provenance on a disposable SQLite clone.
    When `apply=False` (default), computes exact counts without modifying the database.
    """
    target = Path(db_path)
    _assert_not_protected(target)
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}")

    uri = f"file:{target.as_posix()}?mode=ro" if not apply else str(target)
    conn = sqlite3.connect(uri, uri=(not apply))
    try:
        cur = conn.cursor()
        vol_by_id: Dict[str, Tuple[str, str | None]] = {}
        vol_by_title: Dict[str, str] = {}
        vol_by_base: Dict[str, str] = {}
        for vid, title, vpart, lpath in cur.execute(
            "SELECT id, title, volume_part, local_file_path FROM textbook_volumes"
        ).fetchall():
            vol_by_id[vid] = (title, vpart)
            vol_by_title[title] = vid
            if lpath:
                vol_by_base[Path(lpath).name.lower()] = vid

        ch_to_vols: Dict[str, set[str]] = {}
        for ch_id, tb_id in cur.execute(
            "SELECT DISTINCT chapter_id, textbook_id FROM textbook_pages WHERE chapter_id IS NOT NULL"
        ).fetchall():
            ch_to_vols.setdefault(ch_id, set()).add(tb_id)

        page_meta: Dict[Tuple[str, int], Tuple[Any, Any]] = {}
        for tb_id, pno, printed, vstatus in cur.execute(
            "SELECT textbook_id, pdf_page_number, printed_page_number, verification_status FROM textbook_pages"
        ).fetchall():
            page_meta[(tb_id, pno)] = (printed, vstatus)

        rows = cur.execute(
            "SELECT lc.id, t.chapter_id, lc.source_document, lc.source_page, lc.content_metadata "
            "FROM learning_contents lc JOIN topics t ON lc.topic_id=t.id"
        ).fetchall()

        methods: Counter[str] = Counter()
        updated = 0
        conflicts = 0
        unresolved = 0

        if apply:
            cur.execute("BEGIN IMMEDIATE")
        try:
            for lc_id, ch_id, sdoc, spage, raw_meta in rows:
                if raw_meta is None or raw_meta == "":
                    meta: Dict[str, Any] = {}
                elif isinstance(raw_meta, str):
                    try:
                        parsed = json.loads(raw_meta)
                        if not isinstance(parsed, dict):
                            methods["SKIPPED_MALFORMED_JSON"] += 1
                            unresolved += 1
                            continue
                        meta = parsed
                    except (ValueError, TypeError):
                        methods["SKIPPED_MALFORMED_JSON"] += 1
                        unresolved += 1
                        continue
                else:
                    meta = dict(raw_meta)

                existing_tb = meta.get("textbook_id")
                if existing_tb is not None and existing_tb not in vol_by_id:
                    methods["CONFLICT_UNKNOWN_TEXTBOOK_ID"] += 1
                    conflicts += 1
                    continue

                tb_id = None
                method = None
                if existing_tb in vol_by_id:
                    tb_id = existing_tb
                    method = "ALREADY_POPULATED"
                elif meta.get("textbook_title") in vol_by_title:
                    tb_id = vol_by_title[meta["textbook_title"]]
                    method = "TITLE_MATCH_EXISTING"
                elif ch_id in ch_to_vols and len(ch_to_vols[ch_id]) == 1:
                    tb_id = next(iter(ch_to_vols[ch_id]))
                    method = "CHAPTER_PAGE_FK_UNIQUE"
                elif sdoc:
                    base = Path(str(sdoc)).name.lower()
                    if base in vol_by_base:
                        tb_id = vol_by_base[base]
                        method = "SOURCE_PATH_BASENAME"
                    elif sdoc in vol_by_title:
                        tb_id = vol_by_title[sdoc]
                        method = "SOURCE_DOC_TITLE"

                if not tb_id:
                    methods["UNRESOLVED"] += 1
                    unresolved += 1
                    continue

                vtitle, vpart = vol_by_id[tb_id]
                new_meta = dict(meta)
                new_meta.setdefault("textbook_id", tb_id)
                new_meta.setdefault("textbook_title", vtitle)
                if vpart is not None:
                    new_meta.setdefault("volume_part", vpart)
                new_meta.setdefault("provenance_method", method)
                if spage is not None and (tb_id, spage) in page_meta:
                    printed, vstatus = page_meta[(tb_id, spage)]
                    new_meta.setdefault("pdf_page_number", spage)
                    if printed is not None:
                        new_meta.setdefault("printed_page_number", str(printed))
                    if vstatus is not None:
                        new_meta.setdefault("verification_status", vstatus)

                new_str = json.dumps(new_meta, ensure_ascii=False, sort_keys=True)
                old_str = json.dumps(meta, ensure_ascii=False, sort_keys=True)
                if new_str != old_str:
                    updated += 1
                    if apply:
                        cur.execute(
                            "UPDATE learning_contents SET content_metadata=? WHERE id=?",
                            (new_str, lc_id),
                        )
                methods[method] += 1

            if apply:
                conn.commit()
        except Exception:
            if apply:
                conn.rollback()
            raise

        return {
            "apply": apply,
            "total_rows": len(rows),
            "updated": updated,
            "conflicts": conflicts,
            "unresolved": unresolved,
            "methods": dict(methods),
        }
    finally:
        conn.close()
