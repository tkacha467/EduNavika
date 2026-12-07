"""Phase CE.2 Batch 1 Tests: NCERT Cleaning, Spaced Structure Parsing & Scientific Extraction Benchmark."""

from __future__ import annotations

import pytest

from backend.app.ingestion.cleaner import DeterministicCleaner
from backend.app.ingestion.math.normalizer import CanonicalLaTeXNormalizer
from backend.app.ingestion.math.quality_gate import MathQualityGate
from backend.app.ingestion.schemas import ExtractedPage, PageQualityStatus
from backend.app.ingestion.structure import StructureParser


def test_deterministic_cleaner_strips_ncert_crop_marks_and_infers_printed_page():
    cleaner = DeterministicCleaner()
    raw = "C K\nC K\nPHYSICS18\n1.1 INTRODUCTION\nMeasurement of any physical quantity involves compari-\nson with a standard."
    page = ExtractedPage(
        document_id="doc_test",
        pdf_page_number=35,
        printed_page_number=None,
        raw_text=raw,
        extraction_method="pypdf",
        character_count=len(raw),
        word_count=15,
        alphabetic_ratio=0.75,
        whitespace_ratio=0.15,
        quality_status=PageQualityStatus.EXTRACTED,
    )
    cleaned = cleaner.clean_page(page)
    assert "C K" not in cleaned.cleaned_text
    assert cleaned.removed_header == "PHYSICS18"
    assert cleaned.printed_page_number == 18
    assert "comparison" in cleaned.cleaned_text


def test_structure_parser_handles_ncert_spaced_toc_and_excludes_exercises():
    cleaner = DeterministicCleaner()
    pages_raw = [
        (
            14,
            "C K\nC K\nCONTENTS\nC  H  A  P  T  E  R     1\nUNITS\nAND MEASUREMENTS\n1.1 Introduction 1\n1.2 The international system of units 1\n"
            "C  H  A  P  T  E  R     2\nMOTION IN A STRAIGHT LINE\n2.1 Introduction 13\nAPPENDICES 25\n",
        ),
        (
            18,
            "CHAPTER ONE\nUNITS AND MEASUREMENT\n1.1 INTRODUCTION\n1.1 Introduction\n1.2 The international system of\n1.2 THE INTERNATIONAL SYSTEM OF UNITS\nEXERCISES\n1.1 Fill in the blanks\n1.2 Convert units\n",
        ),
        (
            30,
            "CHAPTER TWO\nMOTION IN A STRAIGHT LINE\n2.1 INTRODUCTION\nVelocity and speed.\n",
        ),
    ]
    cleaned = [
        cleaner.clean_page(
            ExtractedPage(
                document_id="doc_ncert",
                pdf_page_number=pnum,
                raw_text=txt,
                extraction_method="pypdf",
                character_count=len(txt),
                word_count=len(txt.split()),
                alphabetic_ratio=0.75,
                whitespace_ratio=0.15,
                quality_status=PageQualityStatus.EXTRACTED,
            )
        )
        for pnum, txt in pages_raw
    ]
    chapters = StructureParser().parse_structure(cleaned)
    assert len(chapters) == 2
    assert chapters[0].chapter_number == 1
    assert chapters[0].chapter_title == "UNITS AND MEASUREMENTS"
    assert chapters[0].start_pdf_page == 18
    assert chapters[0].end_pdf_page == 29
    # Sidebar duplicate and EXERCISES 1.1/1.2 must NOT inflate topic count
    assert [t.topic_title for t in chapters[0].topics] == [
        "1.1 INTRODUCTION",
        "1.2 THE INTERNATIONAL SYSTEM OF UNITS",
    ]
    assert chapters[1].chapter_number == 2
    assert chapters[1].start_pdf_page == 30


@pytest.mark.parametrize(
    "category,sample_text,expect_recovery",
    [
        ("fractions_corrupted", "2 0 1 2 x v t at = + (2.9a)", True),
        ("superscripts_corrupted", "x 2 + y 2 = r 2", True),
        ("subscripts_corrupted", "P(x 1 , y 1 ) and v 0", True),
        ("vector_notation_corrupted", "v i j = + 23. \u0275 \u0275 0 12.0", True),
        ("equation_clean", "Force equals mass times acceleration: F = m * a", False),
        ("chemical_formula", "Water is H2O and sulfuric acid is H2SO4.", False),
        ("chemical_reaction", "2Mg + O2 -> 2MgO (delta H < 0)", True),
        ("scientific_units", "Speed of light c = 3.0 x 10^8 m s^-1", True),
        ("table_header", "Table 1.1 Fundamental SI Units: Length (m), Mass (kg), Time (s)", False),
        ("diagram_caption", "Fig. 3.2 Vector addition by parallelogram law: R = A + B", False),
    ],
)
def test_scientific_extraction_benchmark_10_categories(category, sample_text, expect_recovery):
    gate = MathQualityGate()
    res = gate.analyze(sample_text)
    normalized = CanonicalLaTeXNormalizer().normalize(sample_text)
    assert isinstance(normalized, str) and len(normalized) > 0
    if expect_recovery:
        assert res["needs_recovery"] is True, f"{category} was not flagged for recovery: {res}"
    else:
        assert res["has_corruption"] is False, f"{category} falsely flagged as corrupted: {res}"
