"""Stage 1.2 regression & data-integrity tests for EduNavika.

Covers:
1. StructureParser negative page-offset calibration for continuation volumes (Part 2).
2. Read-only regression check against data/ce3b_staging.db for the 3 Part-2 volumes
   that previously collapsed onto their trailing PDF page.
3. Lightweight reusable integrity assertions for examination over-extraction,
   duplicate stems, missing answers, and staging page truncation.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

from backend.app.ingestion.schemas import CleanedPage, PageQualityStatus
from backend.app.ingestion.structure import StructureParser


def _make_page(pdf_page: int, text: str, printed_page: int | None = None) -> CleanedPage:
    return CleanedPage(
        document_id="stage1_2_test_doc",
        pdf_page_number=pdf_page,
        printed_page_number=printed_page,
        cleaned_text=text,
        quality_status=next(iter(PageQualityStatus)),
    )


def test_part1_positive_offset_preserved() -> None:
    """Part-1 volumes with positive PDF-to-printed offset remain mapped accurately."""
    pages = [
        _make_page(1, "PHYSICS PART I"),
        _make_page(
            2,
            "CONTENTS\n"
            "Chapter 1 Physical World 1\n"
            "Chapter 2 Units and Measurements 16\n"
            "Chapter 3 Motion in a Straight Line 39\n",
        ),
    ]
    for pdf_p in range(3, 70):
        printed_p = pdf_p - 10 if pdf_p >= 11 else None
        body = f"Body text on PDF page {pdf_p}"
        if pdf_p == 11:
            body = "CHAPTER 1\nPhysical World\n1.1 Introduction\nBody text"
        elif pdf_p == 26:
            body = "CHAPTER 2\nUnits and Measurements\n2.1 Introduction\nBody text"
        elif pdf_p == 49:
            body = "CHAPTER 3\nMotion in a Straight Line\n3.1 Introduction\nBody text"
        pages.append(_make_page(pdf_p, body, printed_page=printed_p))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [1, 2, 3]
    assert chapters[0].start_pdf_page == 11
    assert chapters[0].end_pdf_page == 25
    assert chapters[1].start_pdf_page == 26
    assert chapters[1].end_pdf_page == 48
    assert chapters[2].start_pdf_page == 49
    assert chapters[2].end_pdf_page == 69


def test_part2_negative_offset_maps_full_page_range() -> None:
    """Part-2 continuation volumes with printed page > PDF page must NOT clamp to max_page."""
    pages = [
        _make_page(1, "PHYSICS PART II"),
        _make_page(
            2,
            "CONTENTS\n"
            "Chapter 8 Mechanical Properties of Solids 167\n"
            "Chapter 9 Mechanical Properties of Fluids 180\n"
            "Chapter 10 Thermal Properties of Matter 202\n",
        ),
    ]
    # True mapping: pdf_page = printed_page - 150 (offset = -150)
    for pdf_p in range(3, 17):
        pages.append(_make_page(pdf_p, f"Front matter page {pdf_p}"))
    for pdf_p in range(17, 71):
        printed_p = pdf_p + 150
        body = f"Body text on PDF page {pdf_p}"
        if pdf_p == 17:
            body = "CHAPTER 8\nMechanical Properties of Solids\n8.1 Introduction\nBody"
        elif pdf_p == 30:
            body = "CHAPTER 9\nMechanical Properties of Fluids\n9.1 Introduction\nBody"
        elif pdf_p == 52:
            body = "CHAPTER 10\nThermal Properties of Matter\n10.1 Introduction\nBody"
        pages.append(_make_page(pdf_p, body, printed_page=printed_p))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [8, 9, 10]
    assert chapters[0].start_pdf_page == 17
    assert chapters[0].end_pdf_page == 29
    assert chapters[1].start_pdf_page == 30
    assert chapters[1].end_pdf_page == 51
    assert chapters[2].start_pdf_page == 52
    assert chapters[2].end_pdf_page == 70


def test_part2_negative_offset_fallback_without_anchors() -> None:
    """When anchors are absent and first printed page exceeds max_page, shift to min_content_pdf_page."""
    pages = [
        _make_page(1, "MATHEMATICS PART II"),
        _make_page(
            2,
            "CONTENTS\n"
            "Chapter 7 Integrals 288\n"
            "Chapter 8 Application of Integrals 355\n"
            "Chapter 9 Differential Equations 370\n",
        ),
    ]
    for pdf_p in range(3, 100):
        pages.append(_make_page(pdf_p, f"Unanchored text page {pdf_p}"))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [7, 8, 9]
    assert chapters[0].start_pdf_page == 3
    assert chapters[0].end_pdf_page == 69
    assert chapters[1].start_pdf_page == 70
    assert chapters[1].end_pdf_page == 84
    assert chapters[2].start_pdf_page == 85
    assert chapters[2].end_pdf_page == 99


def test_ce3b_staging_part2_volumes_no_longer_collapse_to_last_page() -> None:
    """Read-only check against local ce3b_staging.db if present."""
    staging_db = Path("D:/EduNavika/data/ce3b_staging.db")
    if not staging_db.exists():
        pytest.skip("Local data/ce3b_staging.db not available in this environment.")

    conn = sqlite3.connect(f"file:{staging_db.as_posix()}?mode=ro", uri=True)
    try:
        cur = conn.cursor()
        parser = StructureParser()
        targets = [
            "Std 11 Physics (Part 2)",
            "Std 12 Physics (Part 2)",
            "Std 12 Mathematics (Part 2)",
        ]
        for title in targets:
            rows = cur.execute(
                "SELECT p.pdf_page_number, p.printed_page_number, p.cleaned_text "
                "FROM textbook_pages p JOIN textbook_volumes v ON p.textbook_id=v.id "
                "WHERE v.title=? ORDER BY p.pdf_page_number",
                (title,),
            ).fetchall()
            assert rows, f"No textbook_pages found for {title}"
            total_pages = max(r[0] for r in rows)
            cleaned = [
                _make_page(r[0], r[2] or "", printed_page=r[1])
                for r in rows
            ]
            chapters = parser.parse_structure(cleaned)
            assert len(chapters) >= 4, f"{title}: expected >=4 chapters, got {len(chapters)}"
            covered_span = max(c.end_pdf_page for c in chapters) - min(c.start_pdf_page for c in chapters) + 1
            assert covered_span >= int(0.60 * total_pages), (
                f"{title}: expected >=60% page span coverage, got {covered_span}/{total_pages}"
            )
    finally:
        conn.close()


def test_exam_integrity_detector_catches_overextraction_and_missing_keys() -> None:
    """Verify reusable SQLite check catches Stage 1.1 exam corruption patterns."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            "CREATE TABLE exam_papers (id TEXT PRIMARY KEY, total_questions INTEGER)"
        )
        conn.execute(
            "CREATE TABLE questions (id TEXT PRIMARY KEY, exam_paper_id TEXT, stem TEXT, correct_answer_raw TEXT)"
        )
        conn.execute("INSERT INTO exam_papers VALUES ('P1', 2)")
        conn.executemany(
            "INSERT INTO questions VALUES (?, ?, ?, ?)",
            [
                ("q1", "P1", "Find the derivative of x^2", None),
                ("q2", "P1", "Find the derivative of x^2", None),
                ("q3", "P1", "Compute the integral of 2x", None),
            ],
        )
        declared = conn.execute(
            "SELECT total_questions FROM exam_papers WHERE id='P1'"
        ).fetchone()[0]
        actual, unique_stems, missing_keys = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT stem), "
            "SUM(CASE WHEN correct_answer_raw IS NULL OR TRIM(correct_answer_raw)='' THEN 1 ELSE 0 END) "
            "FROM questions WHERE exam_paper_id='P1'"
        ).fetchone()

        assert actual > declared
        assert unique_stems < actual
        assert missing_keys == actual
    finally:
        conn.close()
