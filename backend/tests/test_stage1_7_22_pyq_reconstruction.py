"""Stage 1.7.22 automated tests: PYQ reconstruction, dedup, paper separation & intelligence."""

from __future__ import annotations

from backend.app.ingestion.pyq_reconstruction import (
    build_pyq_intelligence_summary,
    classify_text_against_papers,
    detect_within_paper_duplicates,
    normalize_question_text,
)


def test_paper1_vs_paper2_separation() -> None:
    p1 = normalize_question_text(
        "The center of a disk of radius r and mass m is attached to a massless spring on a horizontal plane."
    )
    p2 = normalize_question_text(
        "A temperature difference can generate an electric current across a thermocouple junction circuit."
    )

    c1, info1 = classify_text_against_papers("The center of a disk of radius r and mass m is attached to a massless spring", p1, p2)
    c2, info2 = classify_text_against_papers("A temperature difference can generate an electric current across a thermocouple", p1, p2)
    c_unk, _ = classify_text_against_papers("Completely unrelated text that appears in neither paper anywhere", p1, p2)
    c_short, _ = classify_text_against_papers("tiny", p1, p2)

    assert c1 == "MATCHED_TO_PAPER_1" and info1["in_paper_1"] is True
    assert c2 == "MATCHED_TO_PAPER_2" and info2["in_paper_2"] is True
    assert c_unk == "UNRESOLVED"
    assert c_short == "UNRESOLVED"


def test_within_paper_dedup_preserves_cross_year_occurrences() -> None:
    rows = [
        {"id": "q1", "paper_identifier": "JEE_ADV_2023_P1_EN", "exam_year": 2023, "question_type": "SCQ", "question_text": "Find the value of integral zero to pi sin x dx"},
        {"id": "q2", "paper_identifier": "JEE_ADV_2023_P1_EN", "exam_year": 2023, "question_type": "SCQ", "question_text": "Find the value of integral zero to pi  sin(x) dx!"},
        {"id": "q3", "paper_identifier": "JEE_ADV_2024_P1_EN", "exam_year": 2024, "question_type": "SCQ", "question_text": "Find the value of integral zero to pi sin x dx"},
    ]
    d = detect_within_paper_duplicates(rows)
    assert d["input_records"] == 3
    assert d["canonical_text_unique_records"] == 2
    assert d["exact_duplicate_excess_rows"] == 1
    assert d["duplicate_group_count"] == 1

    intel = build_pyq_intelligence_summary(rows)
    assert intel["raw_records_seen"] == 3
    assert intel["canonical_unique_occurrences"] == 2
    assert intel["duplicates_excluded_from_counts"] == 1
    assert intel["by_year"] == {"2023": 1, "2024": 1}
