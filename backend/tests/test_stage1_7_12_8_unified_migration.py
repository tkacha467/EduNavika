"""
Stage 1.7.12.8: Focused unit & safety tests for Unified Three-Step Migration Orchestrator.
Uses isolated tmp SQLite databases only — zero protected database access.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3

import pytest

from backend.app.ingestion.textbook_corpus_migration import (
    file_sha256,
    restore_from_backup,
    run_unified_migration,
    verify_backup_evidence,
    verify_corpus_state,
)


def _create_mini_staging_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE standards (id TEXT PRIMARY KEY, name TEXT);
        CREATE TABLE subjects (id TEXT PRIMARY KEY, code TEXT, standard_id TEXT);
        CREATE TABLE chapters (
            id TEXT PRIMARY KEY, subject_id TEXT, chapter_number INTEGER,
            title TEXT, source_reference TEXT, is_active INTEGER,
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE topics (
            id TEXT PRIMARY KEY, chapter_id TEXT, topic_order INTEGER,
            title TEXT, learning_objectives TEXT, is_active INTEGER,
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE textbook_volumes (
            id TEXT PRIMARY KEY, subject_id TEXT, title TEXT,
            volume_part TEXT, edition TEXT, local_file_path TEXT
        );
        CREATE TABLE textbook_pages (
            id TEXT PRIMARY KEY, textbook_id TEXT, pdf_page_number INTEGER,
            printed_page_number TEXT, cleaned_text TEXT,
            verification_status TEXT, chapter_id TEXT, topic_id TEXT
        );
        CREATE TABLE learning_contents (
            id TEXT PRIMARY KEY, topic_id TEXT, content_type TEXT, title TEXT,
            content_text TEXT, source_document TEXT, source_page INTEGER,
            source_reference TEXT, chunk_identifier TEXT, content_metadata TEXT,
            created_at TEXT, updated_at TEXT
        );
        """
    )
    cur.execute("INSERT INTO standards VALUES ('std11', 'Std 11')")
    cur.execute("INSERT INTO subjects VALUES ('phy11', 'PHY11', 'std11')")
    cur.execute("INSERT INTO textbook_volumes VALUES ('tb1', 'phy11', 'Std 11 Physics (Part 1)', 'PART_1', '2024', 'phy11_p1.pdf')")
    cur.execute("INSERT INTO chapters VALUES ('ch1', 'phy11', 1, 'Units', 'ref', 1, '2026-01-01', '2026-01-01')")
    cur.execute("INSERT INTO topics VALUES ('tp1', 'ch1', 1, 'SI Units', 'obj', 1, '2026-01-01', '2026-01-01')")
    cur.execute("INSERT INTO textbook_pages VALUES ('p1', 'tb1', 1, '1', 'Physical quantities are measured in SI units. ' || 'Detailed explanation prose. ', 'VERIFIED', 'ch1', 'tp1')")
    cur.execute(
        "INSERT INTO learning_contents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-01-01', '2026-01-01')",
        (
            "lc_body",
            "tp1",
            "TEXT",
            "SI Units",
            "Physical quantities are measured in standard SI units for length, mass, time, electric current, and thermodynamic temperature in physics.",
            "Std 11 Physics (Part 1)",
            1,
            "p.1",
            "c1",
            json.dumps({"textbook_id": "tb1", "verification_status": "VERIFIED", "custom_key": "keep_me"}),
        ),
    )
    cur.execute(
        "INSERT INTO learning_contents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-01-01', '2026-01-01')",
        (
            "lc_glyph",
            "tp1",
            "TEXT",
            "Corrupted Page",
            "/c80/c72/c89/c83/c73/c67/c83 /c71/c76/c89/c80/c72",
            "Std 11 Physics (Part 1)",
            2,
            "p.2",
            "c2",
            json.dumps({"textbook_id": "tb1"}),
        ),
    )
    cur.execute(
        "INSERT INTO learning_contents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-01-01', '2026-01-01')",
        (
            "lc_ex",
            "tp1",
            "TEXT",
            "Exercises",
            "EXERCISES\n1.1 Find the dimensional formula.\n1.2 Calculate the error in measurement.",
            "Std 11 Physics (Part 1)",
            3,
            "p.3",
            "c3",
            json.dumps({"textbook_id": "tb1"}),
        ),
    )
    conn.commit()
    conn.close()


def _backup(src: Path, dst: Path) -> None:
    shutil.copy2(src, dst)


@pytest.mark.parametrize(
    "protected_path",
    [
        "D:/EduNavika/edunavika.db",
        "D:/EduNavika/data/edunavika_runtime.db",
        "D:/EduNavika/data/ce3b_staging.db",
    ],
)
def test_refuses_all_protected_databases(protected_path: str) -> None:
    with pytest.raises(PermissionError, match="protected database"):
        run_unified_migration(protected_path, mode="dry-run")
    with pytest.raises(PermissionError, match="protected database"):
        run_unified_migration(protected_path, mode="apply")


def test_apply_requires_verified_backup_evidence(tmp_path: Path) -> None:
    db = tmp_path / "work.db"
    _create_mini_staging_db(db)

    with pytest.raises(ValueError, match="--backup-path"):
        run_unified_migration(db, mode="apply", backup_path=None)

    # Distinct but mismatched backup fails SHA-256 check
    bad_bak = tmp_path / "bad_bak.db"
    _create_mini_staging_db(bad_bak)
    c = sqlite3.connect(str(bad_bak))
    c.execute("UPDATE chapters SET title='DIFF' WHERE id='ch1'")
    c.commit()
    c.close()
    with pytest.raises(RuntimeError, match="SHA-256"):
        verify_backup_evidence(db, bad_bak)


def test_dry_run_apply_idempotency_and_metadata_preservation(tmp_path: Path) -> None:
    db = tmp_path / "work.db"
    bak = tmp_path / "backup.db"
    _create_mini_staging_db(db)
    _backup(db, bak)
    sha_pre = file_sha256(db)

    # Dry-run leaves DB byte-identical
    dry = run_unified_migration(db, mode="dry-run")
    assert file_sha256(db) == sha_pre
    assert dry["section_role_classification"]["updated"] == 3

    # Apply Run 1
    r1 = run_unified_migration(db, mode="apply", backup_path=bak)
    assert r1["validation"]["ok"] is True
    assert r1["validation"]["explanation_eligible_body"] == 1
    assert r1["validation"]["section_role_dist"]["GLYPH_CORRUPTED"] == 1
    assert r1["validation"]["section_role_dist"]["EXERCISES"] == 1
    assert r1["validation"]["false_verified_glyph"] == 0
    sha_r1 = file_sha256(db)

    # Existing custom metadata and VERIFIED status preserved
    c = sqlite3.connect(str(db))
    m_body = json.loads(c.execute("SELECT content_metadata FROM learning_contents WHERE id='lc_body'").fetchone()[0])
    m_glyph = json.loads(c.execute("SELECT content_metadata FROM learning_contents WHERE id='lc_glyph'").fetchone()[0])
    c.close()
    assert m_body["custom_key"] == "keep_me"
    assert m_body["verification_status"] == "VERIFIED"
    assert m_body["classification_status"] == "VERIFIED"
    assert m_body["section_role"] == "BODY"
    assert m_glyph["classification_status"] == "UNRESOLVED"

    # Run 2 is 100% idempotent (must refresh backup evidence or use dry-run/same-hash backup)
    bak2 = tmp_path / "backup2.db"
    _backup(db, bak2)
    r2 = run_unified_migration(db, mode="apply", backup_path=bak2)
    assert r2["reconciliation"]["ch_inserted"] == 0
    assert r2["reconciliation"]["tp_inserted"] == 0
    assert r2["reconciliation"]["lc_inserted"] == 0
    assert r2["provenance_backfill"]["updated"] == 0
    assert r2["section_role_classification"]["updated"] == 0
    assert file_sha256(db) == sha_r1

    # Verify-only passes
    v = run_unified_migration(db, mode="verify-only")
    assert v["validation"]["ok"] is True


@pytest.mark.parametrize("fail_stage", ["reconcile", "backfill", "classify", "validate"])
def test_failure_injection_and_backup_restore(tmp_path: Path, fail_stage: str) -> None:
    db = tmp_path / "work.db"
    bak = tmp_path / "backup.db"
    _create_mini_staging_db(db)
    _backup(db, bak)
    sha_pre = file_sha256(db)

    with pytest.raises(RuntimeError, match="Injected failure"):
        run_unified_migration(db, mode="apply", backup_path=bak, _fail_at_stage=fail_stage)

    # Restore from verified backup restores exact pre-migration byte parity
    restored = restore_from_backup(bak, db)
    assert restored["byte_parity"] is True
    assert file_sha256(db) == sha_pre
    state = verify_corpus_state(db)
    assert state["integrity"] == "ok"
    assert state["fk_errors"] == 0
