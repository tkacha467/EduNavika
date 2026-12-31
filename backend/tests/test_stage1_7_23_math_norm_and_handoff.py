"""Stage 1.7.23 automated tests: Mathematical normalization & collision detection."""

from __future__ import annotations

from backend.app.ingestion.pyq_reconstruction import (
    detect_normalization_collisions,
    math_text_digest,
    normalize_math_preserving,
    normalize_question_text,
)


def test_math_preserving_normalization_keeps_semantic_distinctions() -> None:
    pairs = [
        ("x + y", "x - y"),
        ("x × y", "x ÷ y"),
        ("x²", "x³"),
        ("+2", "-2"),
        ("0.5", "5"),
        ("Fe²⁺", "Fe³⁺"),
        ("a = b", "a ≠ b"),
        ("∫ sin x dx", "√ sin x dx"),
    ]
    for a, b in pairs:
        assert normalize_math_preserving(a) != normalize_math_preserving(b), f"Collapsed {a!r} and {b!r}"
        assert math_text_digest(a) != math_text_digest(b), f"Hash collision for {a!r} and {b!r}"


def test_detect_normalization_collisions_catches_operator_loss() -> None:
    rows = [
        {"id": "q1", "paper_identifier": "JEE_ADV_2025_P1_EN", "question_text": "Evaluate x + y for x = 2"},
        {"id": "q2", "paper_identifier": "JEE_ADV_2025_P1_EN", "question_text": "Evaluate x - y for x = 2"},
        {"id": "q3", "paper_identifier": "JEE_ADV_2025_P1_EN", "question_text": "Evaluate x + y   for x = 2"},
    ]
    # Aggressive normalization falsely collides q1 & q2
    assert normalize_question_text(rows[0]["question_text"]) == normalize_question_text(rows[1]["question_text"])

    res = detect_normalization_collisions(rows)
    assert res["input_records"] == 3
    assert res["math_preserving_unique_records"] == 2
    assert res["confirmed_exact_duplicate_excess"] == 1
    assert res["normalization_collision_groups"] == 1
