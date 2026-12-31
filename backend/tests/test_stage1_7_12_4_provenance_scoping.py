"""Stage 1.7.12.4 tests: authoritative textbook_id scoping & controlled provenance backfill."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import pytest

from backend.app.ingestion.provenance_backfill import run_provenance_backfill
from backend.app.services.textbook_rag_service import (
    TextbookRAGService,
    chunk_textbook_passage,
)


def _chunk(cid: str, text: str, tb_id: str | None, vpart: str | None, tb_title: str | None):
    cm = {
        "section_role": "BODY",
        "classification_status": "VERIFIED",
        "textbook_id": tb_id,
        "volume_part": vpart,
        "textbook_title": tb_title,
    }
    return chunk_textbook_passage(
        text=text,
        standard_grade=11,
        subject_code="PHY11",
        chapter_id=f"ch_{cid}",
        chapter_title="Physics",
        topic_id=f"tp_{cid}",
        topic_title="Topic",
        textbook_id=tb_id,
        volume_part=vpart,
        textbook_title=tb_title,
        source_content_id=cid,
        verification_status="HUMAN_APPROVED",
        student_approved=True,
        content_metadata=cm,
    )[0]


def test_explicit_textbook_id_scope_blocks_cross_volume_and_missing_id() -> None:
    chunks = [
        _chunk("p1", "conservation energy momentum velocity force", "tb_p1", "Part 1", "Physics Part 1"),
        _chunk("p2", "conservation energy momentum velocity fluid", "tb_p2", "Part 2", "Physics Part 2"),
        _chunk("no_id", "conservation energy momentum velocity missing", None, None, None),
    ]
    svc = TextbookRAGService(chunks)

    res_p1 = svc.retrieve(
        query="conservation energy momentum",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code="PHY11",
        textbook_id="tb_p1",
        enforce_section_role_eligibility=True,
    )
    assert {c["metadata"]["source_content_id"] for c in res_p1["chunks"]} == {"p1"}

    res_p2 = svc.retrieve(
        query="conservation energy momentum",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code="PHY11",
        volume_part="Part 2",
        enforce_section_role_eligibility=True,
    )
    assert {c["metadata"]["source_content_id"] for c in res_p2["chunks"]} == {"p2"}

    # Invalid textbook_id fails closed
    res_bad = svc.retrieve(
        query="conservation energy momentum",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code="PHY11",
        textbook_id="tb_nonexistent",
        enforce_section_role_eligibility=True,
    )
    assert res_bad["status"] == "INSUFFICIENT_EVIDENCE"
    assert res_bad["chunks"] == []


def test_unrestricted_retrieval_remains_backward_compatible() -> None:
    chunks = [
        _chunk("p1", "conservation energy momentum velocity", "tb_p1", "Part 1", "Physics Part 1"),
        _chunk("p2", "conservation energy momentum fluid", "tb_p2", "Part 2", "Physics Part 2"),
    ]
    svc = TextbookRAGService(chunks)
    res = svc.retrieve(
        query="conservation energy momentum",
        policy="STUDENT_LEARNING",
        standard_grade=11,
        subject_code="PHY11",
        enforce_section_role_eligibility=True,
    )
    assert {c["metadata"]["source_content_id"] for c in res["chunks"]} == {"p1", "p2"}


def test_backfill_refuses_protected_db_paths() -> None:
    for p in (
        "D:/EduNavika/edunavika.db",
        "D:/EduNavika/data/edunavika_runtime.db",
        "D:/EduNavika/data/ce3b_staging.db",
    ):
        with pytest.raises(PermissionError):
            run_provenance_backfill(p, apply=True)


def test_backfill_dry_run_apply_idempotency_and_conflict_safety(tmp_path: Path) -> None:
    db_file = tmp_path / "disposable.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE textbook_volumes (id TEXT PRIMARY KEY, title TEXT, volume_part TEXT, local_file_path TEXT);
        CREATE TABLE chapters (id TEXT PRIMARY KEY, subject_id TEXT);
        CREATE TABLE topics (id TEXT PRIMARY KEY, chapter_id TEXT);
        CREATE TABLE textbook_pages (id TEXT PRIMARY KEY, textbook_id TEXT, chapter_id TEXT, pdf_page_number INT, printed_page_number TEXT, verification_status TEXT);
        CREATE TABLE learning_contents (id TEXT PRIMARY KEY, topic_id TEXT, source_document TEXT, source_page INT, content_metadata TEXT);
        INSERT INTO textbook_volumes VALUES ('v1', 'Std 11 Physics (Part 1)', 'Part 1', 'D:/books/p1.pdf');
        INSERT INTO chapters VALUES ('ch1', 's1');
        INSERT INTO topics VALUES ('tp1', 'ch1');
        INSERT INTO textbook_pages VALUES ('pg1', 'v1', 'ch1', 10, '1', 'EXTRACTED_NO_CORRUPTION_DETECTED');
        INSERT INTO learning_contents VALUES ('lc1', 'tp1', 'D:/books/p1.pdf', 10, '{"keep": true}');
        INSERT INTO learning_contents VALUES ('lc2', 'tp1', 'D:/books/p1.pdf', 10, '{"textbook_id": "unknown_tb"}');
        INSERT INTO learning_contents VALUES ('lc3', 'tp1', 'D:/books/p1.pdf', 10, '{malformed');
        """
    )
    conn.commit()
    conn.close()

    # 1. Dry-run makes zero changes
    dry = run_provenance_backfill(db_file, apply=False)
    assert dry["apply"] is False
    assert dry["updated"] == 1
    assert dry["conflicts"] == 1
    assert dry["unresolved"] == 1

    conn = sqlite3.connect(str(db_file))
    assert json.loads(conn.execute("SELECT content_metadata FROM learning_contents WHERE id='lc1'").fetchone()[0]) == {"keep": True}
    conn.close()

    # 2. Apply updates lc1 cleanly, leaves conflict lc2 & malformed lc3 untouched
    r1 = run_provenance_backfill(db_file, apply=True)
    assert r1["updated"] == 1

    conn = sqlite3.connect(str(db_file))
    m1 = json.loads(conn.execute("SELECT content_metadata FROM learning_contents WHERE id='lc1'").fetchone()[0])
    assert m1["keep"] is True
    assert m1["textbook_id"] == "v1"
    assert m1["volume_part"] == "Part 1"
    assert m1["provenance_method"] == "CHAPTER_PAGE_FK_UNIQUE"
    assert m1["verification_status"] == "EXTRACTED_NO_CORRUPTION_DETECTED"
    conn.close()

    # 3. Second run is 100% idempotent (0 updates!)
    r2 = run_provenance_backfill(db_file, apply=True)
    assert r2["updated"] == 0
