"""Stage 1.6 regression tests: A1 body-page boundaries & A2 cross-chapter prefix guard."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

from backend.app.ingestion.schemas import CleanedPage, PageQualityStatus, StructureConfidence
from backend.app.ingestion.structure import StructureParser


def _page(pdf_page: int, text: str, printed_page: int | None = None) -> CleanedPage:
    return CleanedPage(
        document_id="stage1_6_test",
        pdf_page_number=pdf_page,
        printed_page_number=printed_page,
        cleaned_text=text,
        quality_status=next(iter(PageQualityStatus)),
    )


def test_a1_sidebar_toc_and_exercises_do_not_collapse_chapter_to_last_subtopic() -> None:
    """Sidebar 'Exercises' on chapter opening page must NOT blind parser for body headings."""
    pages = [
        _page(1, "PHYSICS PART II"),
        _page(
            2,
            "CONTENTS\n"
            "Chapter 8 Mechanical Properties of Solids 167\n"
            "Chapter 9 Mechanical Properties of Fluids 174\n",
        ),
    ]
    for p in range(3, 17):
        pages.append(_page(p, f"Front matter {p}"))

    # Chapter 8: PDF p.17..23 (printed 167..173)
    pages.append(
        _page(
            17,
            "CHAPTER 8\nMECHANICAL PROPERTIES OF SOLIDS\n"
            "8.1 INTRODUCTION\n"
            "8.1 Introduction\n"
            "8.2 Stress and strain\n"
            "8.3 Hooke's law\n"
            "8.4 Applications\n"
            "Exercises\n",
            printed_page=167,
        )
    )
    pages.append(_page(18, "8.2 STRESS AND STRAIN\nBody text on stress.", printed_page=168))
    pages.append(_page(19, "8.3 HOOKE'S LAW\n8.3 shows proportionality.\nBody text.", printed_page=169))
    for p in range(20, 24):
        pages.append(_page(p, f"More body text on p.{p}", printed_page=p + 150))

    # Chapter 9: PDF p.24..28
    pages.append(_page(24, "CHAPTER 9\nMECHANICAL PROPERTIES OF FLUIDS\n9.1 INTRODUCTION\nBody.", printed_page=174))
    for p in range(25, 29):
        pages.append(_page(p, f"Fluid body p.{p}", printed_page=p + 150))

    chapters = StructureParser().parse_structure(pages)
    ch8 = next(c for c in chapters if c.chapter_number == 8)
    by_prefix = {t.topic_title.split()[0]: t for t in ch8.topics}

    # Body-confirmed subtopics receive distinct monotonic page ranges
    assert (by_prefix["8.1"].start_pdf_page, by_prefix["8.1"].end_pdf_page) == (17, 17)
    assert (by_prefix["8.2"].start_pdf_page, by_prefix["8.2"].end_pdf_page) == (18, 18)
    assert (by_prefix["8.3"].start_pdf_page, by_prefix["8.3"].end_pdf_page) == (19, 23)
    assert by_prefix["8.3"].confidence == StructureConfidence.CONFIDENT

    # Missing body heading (8.4) is flagged LOW_CONFIDENCE and does NOT steal the whole chapter
    assert by_prefix["8.4"].confidence == StructureConfidence.LOW_CONFIDENCE
    assert (by_prefix["8.4"].start_pdf_page, by_prefix["8.4"].end_pdf_page) == (17, 17)


def test_a2_rejects_cross_chapter_numbered_subsection_spillover() -> None:
    """Ch 8 must reject 9.2, Ch 9 must reject 10.2, Ch 12 must reject 13.1."""
    pages = [
        _page(1, "MATHEMATICS PART II"),
        _page(
            2,
            "CONTENTS\n"
            "Chapter 8 Application of Integrals 292\n"
            "Chapter 9 Differential Equations 300\n"
            "Chapter 12 Linear Programming 394\n",
        ),
        _page(3, "Body text\n9.2 Basic Concepts\n", printed_page=292),
        _page(4, "Body text\n10.2 Some Basic Concepts\n", printed_page=300),
        _page(5, "Body text\n13.1 Introduction\n", printed_page=394),
    ]
    chapters = StructureParser().parse_structure(pages)
    for ch in chapters:
        for tp in ch.topics:
            first_tok = tp.topic_title.split()[0]
            if "." in first_tok and first_tok.replace(".", "").isdigit():
                assert int(first_tok.split(".")[0]) == ch.chapter_number, (
                    f"Ch {ch.chapter_number} accepted foreign subsection {tp.topic_title!r}"
                )


def test_ce3b_physics_part2_and_maths_part2_stage16_invariants() -> None:
    """Read-only check against local data/ce3b_staging.db if available."""
    staging_db = Path("D:/EduNavika/data/ce3b_staging.db")
    if not staging_db.exists():
        pytest.skip("Local data/ce3b_staging.db not available.")

    conn = sqlite3.connect(f"file:{staging_db.as_posix()}?mode=ro", uri=True)
    try:
        cur = conn.cursor()
        parser = StructureParser()

        # Verify Physics Part-2 has multiple body-confirmed topics per chapter
        phys_rows = cur.execute(
            "SELECT p.pdf_page_number, p.printed_page_number, p.cleaned_text "
            "FROM textbook_pages p JOIN textbook_volumes v ON p.textbook_id=v.id "
            "WHERE v.title=? ORDER BY p.pdf_page_number",
            ("Std 11 Physics (Part 2)",),
        ).fetchall()
        phys_cleaned = [_page(r[0], r[2] or "", printed_page=r[1]) for r in phys_rows]
        phys_chs = parser.parse_structure(phys_cleaned)
        assert [c.chapter_number for c in phys_chs] == [8, 9, 10, 11, 12, 13, 14]
        for ch in phys_chs:
            confirmed = [t for t in ch.topics if t.confidence == StructureConfidence.CONFIDENT]
            assert len(confirmed) >= 5, f"Ch {ch.chapter_number}: expected >=5 body-confirmed topics"
            # No single topic steals the entire chapter span
            ch_span = ch.end_pdf_page - ch.start_pdf_page + 1
            for t in ch.topics:
                t_span = t.end_pdf_page - t.start_pdf_page + 1
                assert t_span < ch_span, f"Ch {ch.chapter_number} topic {t.topic_title} stole full chapter"

        # Verify Maths Part-2 rejects all 3 cross-chapter spillovers
        math_rows = cur.execute(
            "SELECT p.pdf_page_number, p.printed_page_number, p.cleaned_text "
            "FROM textbook_pages p JOIN textbook_volumes v ON p.textbook_id=v.id "
            "WHERE v.title=? ORDER BY p.pdf_page_number",
            ("Std 12 Mathematics (Part 2)",),
        ).fetchall()
        math_cleaned = [_page(r[0], r[2] or "", printed_page=r[1]) for r in math_rows]
        math_chs = parser.parse_structure(math_cleaned)
        for ch in math_chs:
            for t in ch.topics:
                tok = t.topic_title.split()[0]
                if "." in tok and tok.replace(".", "").isdigit():
                    assert int(tok.split(".")[0]) == ch.chapter_number
    finally:
        conn.close()
