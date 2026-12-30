"""PR-05.7 Educational Corpus Validation & Controlled Ingestion Tests."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_pr05_7_jee_2025_paper_headers_match_filenames():
    p1 = REPO_ROOT / "GSEB-Dataset/Dataset/Dataset/jee/2025_1_English.pdf"
    p2 = REPO_ROOT / "GSEB-Dataset/Dataset/Dataset/jee/2025_2_English.pdf"
    if not (p1.exists() and p2.exists()):
        pytest.skip("JEE Advanced 2025 PDFs not present")

    t1 = PdfReader(str(p1)).pages[0].extract_text() or ""
    t2 = PdfReader(str(p2)).pages[0].extract_text() or ""
    assert "Paper 1" in t1
    assert "Paper 2" in t2


def test_pr05_7_disposable_jee_2025_mismatch_repair_and_idempotency(tmp_path):
    """Simulate the PR-05.7 JEE_ADV_2025_P1_EN mismatch on a disposable DB and verify repair + idempotency."""
    db_path = tmp_path / "pr05_7_disposable.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(
            "CREATE TABLE exam_papers (id TEXT PRIMARY KEY, paper_identifier TEXT, paper_code TEXT, source_pdf_path TEXT)"
        )
        conn.execute(
            "INSERT INTO exam_papers VALUES ('1', 'JEE_ADV_2025_P1_EN', 'P1', 'GSEB-Dataset/Dataset/Dataset/jee/2025_2_English.pdf')"
        )
        conn.commit()

        def repair_mismatch(c: sqlite3.Connection) -> int:
            rows = c.execute(
                "SELECT id, paper_identifier, paper_code, source_pdf_path FROM exam_papers"
            ).fetchall()
            fixed = 0
            for rid, pid, pcode, spath in rows:
                if "2025" in pid and pcode == "P1" and "2025_2_English.pdf" in spath:
                    c.execute(
                        "UPDATE exam_papers SET source_pdf_path = ? WHERE id = ?",
                        (spath.replace("2025_2_English.pdf", "2025_1_English.pdf"), rid),
                    )
                    fixed += 1
            c.commit()
            return fixed

        assert repair_mismatch(conn) == 1
        assert repair_mismatch(conn) == 0  # idempotent
        updated = conn.execute(
            "SELECT source_pdf_path FROM exam_papers WHERE paper_identifier='JEE_ADV_2025_P1_EN'"
        ).fetchone()[0]
        assert updated.endswith("2025_1_English.pdf")


@pytest.mark.local_corpus
def test_pr05_7_manifest_v2_excludes_std9_10_and_preserves_scope():
    man_path = REPO_ROOT / "data/curriculum/canonical_curriculum_manifest_v2.json"
    assert man_path.exists()
    man = json.loads(man_path.read_text(encoding="utf-8"))
    topics = man.get("topics", [])
    assert len(topics) == 1297
    for t in topics:
        assert t.get("grade") not in (9, 10)


def test_pr05_7_staging_db_provenance_and_draft_isolation():
    st_path = REPO_ROOT / "data/staging/ed_content_02_staging.db"
    if not st_path.exists():
        pytest.skip("Staging DB not present")
    with closing(sqlite3.connect(f"file:{st_path.as_posix()}?mode=ro", uri=True)) as conn:
        total = conn.execute("SELECT count(*) FROM learning_contents").fetchone()[0]
        with_src = conn.execute(
            "SELECT count(*) FROM learning_contents WHERE source_document IS NOT NULL AND source_page IS NOT NULL"
        ).fetchone()[0]
        assert total == 1498
        assert with_src == 1498
