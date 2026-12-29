"""Stage 1.3 regression tests: Chemistry Part-II TOC collision & multi-line NCERT TOC."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

from backend.app.ingestion.schemas import CleanedPage, PageQualityStatus
from backend.app.ingestion.structure import StructureParser


def _page(pdf_page: int, text: str, printed_page: int | None = None) -> CleanedPage:
    return CleanedPage(
        document_id="stage1_3_test",
        pdf_page_number=pdf_page,
        printed_page_number=printed_page,
        cleaned_text=text,
        quality_status=next(iter(PageQualityStatus)),
    )


def test_part2_skips_part1_summary_toc_before_real_toc() -> None:
    """Part-II PDF with 'CONTENTS OF CHEMISTRY PART I' before real TOC must return Part-II units."""
    pages = [
        _page(1, "CHEMISTRY PART II"),
        _page(
            2,
            "CONTENTS OF\nCHEMISTRY PART I\n"
            "UNIT 1 SOLUTIONS 1\n"
            "UNIT 2 ELECTROCHEMISTRY 31\n"
            "UNIT 3 CHEMICAL KINETICS 61\n",
        ),
        _page(
            3,
            "CONTENTS\n"
            "Unit 6 Haloalkanes and Haloarenes 159\n"
            "Unit 7 Alcohols, Phenols and Ethers 193\n"
            "Unit 8 Aldehydes, Ketones and Carboxylic Acids 227\n",
        ),
    ]
    for pdf_p in range(4, 90):
        pages.append(_page(pdf_p, f"Body text on PDF page {pdf_p}", printed_page=pdf_p + 150))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [6, 7, 8]
    assert all(c.detection_method.value == "TOC" for c in chapters)
    assert chapters[0].start_pdf_page < chapters[1].start_pdf_page < chapters[2].start_pdf_page


def test_part2_skips_part1_summary_toc_after_multiline_real_toc() -> None:
    """Std 11 Chemistry Part-2 layout: multi-line real TOC on p.2, Part-I summary on p.3."""
    pages = [
        _page(1, "CHEMISTRY PART II"),
        _page(
            2,
            "Contents\nForeword iii\n"
            "Unit 7\nRedox Reactions\n235\n"
            "Unit 8\nOrganic Chemistry\n256\n"
            "Unit 9\nHydrocarbons\n295\n",
        ),
        _page(
            3,
            "Contents of Chemistry part i\n"
            "unit 1 Some Basic Concepts 1\n"
            "unit 2 Structure of Atom 29\n"
            "unit 3 Classification of Elements 74\n",
        ),
    ]
    for pdf_p in range(4, 100):
        pages.append(_page(pdf_p, f"Body text on PDF page {pdf_p}", printed_page=pdf_p + 230))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [7, 8, 9]
    assert all(c.detection_method.value == "TOC" for c in chapters)


def test_part1_toc_still_preserved() -> None:
    """Normal Part-I TOC must never be skipped by the Part-I cross-reference filter."""
    pages = [
        _page(1, "CHEMISTRY PART I"),
        _page(
            2,
            "CONTENTS\n"
            "Unit 1 Solutions 1\n"
            "Unit 2 Electrochemistry 31\n"
            "Unit 3 Chemical Kinetics 61\n",
        ),
    ]
    for pdf_p in range(3, 95):
        pages.append(_page(pdf_p, f"Body text on page {pdf_p}", printed_page=pdf_p - 2))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [1, 2, 3]
    assert chapters[0].start_pdf_page == 3


def test_part2_toc_header_itself_not_skipped() -> None:
    """'CONTENTS OF CHEMISTRY PART II' must NOT be matched as a Part-I summary."""
    pages = [
        _page(1, "CHEMISTRY PART II"),
        _page(
            2,
            "CONTENTS OF CHEMISTRY PART II\n"
            "Unit 6 Haloalkanes and Haloarenes 159\n"
            "Unit 7 Alcohols, Phenols and Ethers 193\n",
        ),
    ]
    for pdf_p in range(3, 60):
        pages.append(_page(pdf_p, f"Body text {pdf_p}", printed_page=pdf_p + 150))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [6, 7]


def test_incomplete_toc_falls_back_safely() -> None:
    """An empty/invalid TOC page must fall back without crashing or inventing Part-I chapters."""
    pages = [
        _page(1, "CONTENTS\nForeword iii\nPreface v\n"),
        _page(2, "General introductory text without chapter numbers."),
        _page(3, "More text on page 3."),
    ]
    chapters = StructureParser().parse_structure(pages)
    assert len(chapters) >= 1
    assert chapters[0].start_pdf_page == 1


def test_ce3b_chemistry_part2_volumes_clean_toc() -> None:
    """Read-only check against local data/ce3b_staging.db if available."""
    staging_db = Path("D:/EduNavika/data/ce3b_staging.db")
    if not staging_db.exists():
        pytest.skip("Local data/ce3b_staging.db not available.")

    conn = sqlite3.connect(f"file:{staging_db.as_posix()}?mode=ro", uri=True)
    try:
        cur = conn.cursor()
        parser = StructureParser()
        expected = {
            "Std 11 Chemistry (Part 2)": [7, 8, 9],
            "Std 12 Chemistry (Part 2)": [6, 7, 8, 9, 10],
        }
        for title, exp_nums in expected.items():
            rows = cur.execute(
                "SELECT p.pdf_page_number, p.printed_page_number, p.cleaned_text "
                "FROM textbook_pages p JOIN textbook_volumes v ON p.textbook_id=v.id "
                "WHERE v.title=? ORDER BY p.pdf_page_number",
                (title,),
            ).fetchall()
            cleaned = [_page(r[0], r[2] or "", printed_page=r[1]) for r in rows]
            chapters = parser.parse_structure(cleaned)
            assert [c.chapter_number for c in chapters] == exp_nums, title
            assert all(c.detection_method.value == "TOC" for c in chapters), title
    finally:
        conn.close()
