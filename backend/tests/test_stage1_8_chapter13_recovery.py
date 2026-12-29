"""Stage 1.8 regression tests: Chapter 13 multiline TOC recovery & Ch 12/13/14 boundaries."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

from backend.app.ingestion.schemas import CleanedPage, PageQualityStatus, StructureConfidence
from backend.app.ingestion.structure import StructureParser


def _page(pdf_page: int, text: str, printed_page: int | None = None) -> CleanedPage:
    return CleanedPage(
        document_id="stage1_8_test",
        pdf_page_number=pdf_page,
        printed_page_number=printed_page,
        cleaned_text=text,
        quality_status=next(iter(PageQualityStatus)),
    )


def test_multiline_section_number_recovers_chapter13() -> None:
    """Split TOC entries like '13.1\\nIntroduction 259' must recover Ch 13 without dropping it."""
    pages = [
        _page(1, "PHYSICS PART II"),
        _page(
            2,
            "CONTENTS\n"
            "C H A P T E R 12\n"
            "K\ninetic Theory\n"
            "12.1 Introduction 244\n"
            "C H A P T E R 13\n"
            "O\nscillations\n"
            "13.1\n"
            "Introduction 259\n"
            "C H A P T E R 14\n"
            "W\naves\n"
            "14.1 Introduction 278\n",
        ),
    ]
    for p in range(3, 17):
        pages.append(_page(p, f"Front matter {p}"))
    for p in range(17, 70):
        # offset = 17 - 244 = -227 -> printed = p + 227
        txt = f"Body page {p}"
        if p == 17:
            txt = "CHAPTER 12\nKINETIC THEORY\n12.1 INTRODUCTION\nBody"
        elif p == 32:
            txt = "CHAPTER 13\nOSCILLATIONS\n13.1 INTRODUCTION\nBody"
        elif p == 51:
            txt = "CHAPTER 14\nWAVES\n14.1 INTRODUCTION\nBody"
        pages.append(_page(p, txt, printed_page=p + 227))

    chapters = StructureParser().parse_structure(pages)
    assert [c.chapter_number for c in chapters] == [12, 13, 14]
    assert chapters[0].end_pdf_page == 31
    assert (chapters[1].start_pdf_page, chapters[1].end_pdf_page) == (32, 50)
    assert chapters[2].start_pdf_page == 51
    assert "scillations" in chapters[1].chapter_title


def test_ce3b_physics_part2_recovers_ch12_ch13_ch14_cleanly() -> None:
    """Read-only check against local data/ce3b_staging.db if available."""
    staging_db = Path("D:/EduNavika/data/ce3b_staging.db")
    if not staging_db.exists():
        pytest.skip("Local data/ce3b_staging.db not available.")

    conn = sqlite3.connect(f"file:{staging_db.as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT p.pdf_page_number, p.printed_page_number, p.cleaned_text "
            "FROM textbook_pages p JOIN textbook_volumes v ON p.textbook_id=v.id "
            "WHERE v.title='Std 11 Physics (Part 2)' ORDER BY p.pdf_page_number"
        ).fetchall()
        cleaned = [_page(r[0], r[2] or "", printed_page=r[1]) for r in rows]
        chs = StructureParser().parse_structure(cleaned)
        assert [c.chapter_number for c in chs] == [8, 9, 10, 11, 12, 13, 14]

        by_num = {c.chapter_number: c for c in chs}
        assert (by_num[12].start_pdf_page, by_num[12].end_pdf_page) == (94, 108)
        assert (by_num[13].start_pdf_page, by_num[13].end_pdf_page) == (109, 127)
        assert by_num[14].start_pdf_page == 128

        ch13_confirmed = [t for t in by_num[13].topics if t.confidence == StructureConfidence.CONFIDENT]
        assert len(ch13_confirmed) == 6
    finally:
        conn.close()
