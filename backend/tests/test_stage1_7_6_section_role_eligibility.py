"""Stage 1.7.6 tests: deterministic section-role classification & fail-closed retrieval gate."""

from __future__ import annotations

import json

from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.ingestion.section_role_classifier import (
    ClassificationStatus,
    SectionRole,
    classify_page_section_role,
    merge_section_role_metadata,
)


def _eligible(meta_raw) -> bool:
    return ContentEligibilityPolicy.is_textbook_explanation_eligible(meta_raw)


def test_1_valid_body_metadata_eligible() -> None:
    text = (
        "Newton's second law states that the rate of change of momentum of a body is directly "
        "proportional to the applied force and takes place in the direction in which the force acts. "
        "Mathematically, F = dp/dt = m a for constant mass."
    )
    res = classify_page_section_role(text)
    assert res["section_role"] == SectionRole.BODY.value
    assert res["classification_status"] == ClassificationStatus.VERIFIED.value
    assert _eligible(res) is True


def test_2_summary_excluded() -> None:
    res = classify_page_section_role("SUMMARY\n1. The ideal gas equation connects P, V and T.")
    assert res["section_role"] == SectionRole.SUMMARY.value
    assert _eligible(res) is False


def test_3_exercises_excluded() -> None:
    res = classify_page_section_role(
        "EXERCISES\n12.1 Estimate the fraction of molecular volume to the actual volume."
    )
    assert res["section_role"] == SectionRole.EXERCISES.value
    assert _eligible(res) is False


def test_4_answers_excluded() -> None:
    text = "Chapter 8\n8.1 1.8\n8.2 (a) From the graph\n8.3 2.4\n8.4 0.5\n"
    res = classify_page_section_role(text)
    assert res["section_role"] == SectionRole.ANSWERS.value
    assert _eligible(res) is False


def test_5_index_excluded() -> None:
    text = "\n".join(
        [
            "Absolute scale temperature 280",
            "Absolute zero 280",
            "Acceleration 45",
            "Beats 303",
            "Calorimetry 285",
            "Carnot engine 313",
            "Conduction 290",
            "Convection 293",
            "Dalton law 325",
        ]
    )
    res = classify_page_section_role(text)
    assert res["section_role"] == SectionRole.INDEX.value
    assert _eligible(res) is False


def test_6_notes_excluded() -> None:
    res = classify_page_section_role("NOTES")
    assert res["section_role"] == SectionRole.NOTES.value
    assert _eligible(res) is False


def test_7_glyph_corrupted_excluded() -> None:
    res = classify_page_section_role("/c80/c72/c89/c83/c73/c67/c83/c50/c54/c56 /c70/c105/c103")
    assert res["section_role"] == SectionRole.GLYPH_CORRUPTED.value
    assert res["classification_status"] == ClassificationStatus.UNRESOLVED.value
    assert _eligible(res) is False


def test_8_missing_metadata_excluded() -> None:
    assert _eligible(None) is False
    assert _eligible("") is False
    assert _eligible({}) is False


def test_9_malformed_metadata_json_excluded() -> None:
    assert _eligible("{not-valid-json") is False
    raw, changed = merge_section_role_metadata(
        "{not-valid-json",
        classify_page_section_role("A" * 150),
    )
    assert changed is False
    assert raw == "{not-valid-json"


def test_10_existing_unrelated_metadata_preserved() -> None:
    existing = json.dumps({"edition": "2024-25", "reviewer_note": "keep-me"})
    cls_res = classify_page_section_role(
        "Hooke's law states that within the elastic limit stress is directly proportional to strain. "
        "The proportionality constant is called the modulus of elasticity."
    )
    merged_str, changed = merge_section_role_metadata(existing, cls_res)
    assert changed is True
    merged = json.loads(merged_str)
    assert merged["edition"] == "2024-25"
    assert merged["reviewer_note"] == "keep-me"
    assert merged["section_role"] == "BODY"
    assert merged["classification_status"] == "VERIFIED"


def test_11_idempotent_classification() -> None:
    cls_res = classify_page_section_role(
        "Bernoulli's principle relates pressure, kinetic energy density, and potential energy density "
        "along a streamline of an ideal incompressible fluid in steady flow."
    )
    first_str, changed1 = merge_section_role_metadata(None, cls_res)
    second_str, changed2 = merge_section_role_metadata(first_str, cls_res)
    assert changed1 is True
    assert changed2 is False
    assert first_str == second_str


def test_12_protects_previously_verified_classification() -> None:
    existing = json.dumps(
        {
            "section_role": "SUMMARY",
            "classification_status": "VERIFIED",
            "classification_method": "MANUAL_REVIEW",
        }
    )
    body_cls = classify_page_section_role("X" * 200)
    out_str, changed = merge_section_role_metadata(existing, body_cls)
    assert changed is False
    out = json.loads(out_str)
    assert out["section_role"] == "SUMMARY"
    assert out["classification_method"] == "MANUAL_REVIEW"


def test_13_points_to_ponder_and_bibliography_excluded() -> None:
    ptp = classify_page_section_role("POINTS TO PONDER\n1. A wave is not motion of matter as a whole.")
    bib = classify_page_section_role("BIBLIOGRAPHY\nTEXTBOOKS\nFor additional reading on the topics.")
    assert ptp["section_role"] == SectionRole.POINTS_TO_PONDER.value
    assert bib["section_role"] == SectionRole.BIBLIOGRAPHY.value
    assert _eligible(ptp) is False
    assert _eligible(bib) is False


def test_14_unresolved_body_not_eligible() -> None:
    meta = {"section_role": "BODY", "classification_status": "UNRESOLVED"}
    assert _eligible(meta) is False


def test_15_rejected_body_not_eligible() -> None:
    meta = {"section_role": "BODY", "classification_status": "REJECTED"}
    assert _eligible(meta) is False
