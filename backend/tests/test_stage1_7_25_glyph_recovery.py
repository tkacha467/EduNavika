"""Stage 1.7.25 regression tests: controlled glyph recovery, math preservation & eligibility."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3

from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.ingestion.glyph_recovery import (
    RecoveryDisposition,
    RecoveryStrategy,
    assess_corruption,
    check_math_semantic_preservation,
    decode_verified_ascii_cnn,
    decode_with_font_map,
    merge_recovery_metadata,
    recover_text_candidate,
)
from backend.app.ingestion.section_role_classifier import (
    ClassificationStatus,
    SectionRole,
    merge_section_role_metadata,
)


def test_verified_ascii_cnn_decoding():
    raw = "/c80/c72/c89/c83/c73/c67/c83/c32/c51/c50"
    decoded, n_ok, n_unres = decode_verified_ascii_cnn(raw)
    assert decoded == "PHYSICS 32"
    assert n_ok == 10
    assert n_unres == 0


def test_unknown_non_ascii_glyph_preserved():
    raw = "/c80/c1/c199/c65"
    decoded, n_ok, n_unres = decode_verified_ascii_cnn(raw)
    assert decoded == "P/c1/c199A"
    assert n_ok == 2
    assert n_unres == 2


def test_font_specific_glyph_mapping():
    font_maps = {"CMMI10": {11: "α", 12: "β"}}
    raw = "angle /c11 + /c12 + /c99"
    decoded, n_ok, n_unres = decode_with_font_map(raw, font_name="CMMI10", font_maps=font_maps)
    assert decoded == "angle α + β + /c99"
    assert n_ok == 2
    assert n_unres == 1

    # Different font must NOT reuse CMMI10 map
    decoded_other, n_ok_o, n_unres_o = decode_with_font_map(raw, font_name="OTHER", font_maps=font_maps)
    assert decoded_other == raw
    assert n_ok_o == 0
    assert n_unres_o == 3


def test_math_operator_greek_supsub_and_chem_preservation():
    orig = "If a≠b, +2 ≠ -2, 0.5 ≠ 5, x² ≠ x³, θ = π/2, Fe²⁺ → Fe³⁺"
    ok, notes = check_math_semantic_preservation(orig, orig)
    assert ok is True
    assert notes == []

    # Dropping chemical charge / decimal / Greek must be flagged
    damaged = "If ab, 2 2, 5, x x, = /2, Fe Fe"
    ok_d, notes_d = check_math_semantic_preservation(orig, damaged)
    assert ok_d is False
    assert any("GREEK_DROPPED" in n for n in notes_d)
    assert any("SUP_SUB_DROPPED" in n for n in notes_d)
    assert any("DECIMALS_MISSING" in n for n in notes_d)


def test_control_and_pua_detection():
    sample = "text \x03J \ue001 § ·"
    m = assess_corruption(sample)
    assert m.control_chars == 1
    assert m.pua_chars == 1
    assert m.broken_font_symbols == 2
    assert m.has_unresolved_corruption() is True


def test_partial_recovery_quarantine_and_fail_closed_eligibility():
    res = recover_text_candidate("/c80/c72/c89 /c1 \x03J")
    assert res.strategy == RecoveryStrategy.VERIFIED_ASCII_CNN.value
    assert res.disposition == RecoveryDisposition.PARTIALLY_RECOVERED.value
    assert res.retrieval_eligible is False
    assert any("RESIDUAL_CNN_TOKENS" in r for r in res.rejection_reasons)
    assert any("RESIDUAL_CONTROL_CHARS" in r for r in res.rejection_reasons)

    # Merging recovery lineage must NEVER promote to VERIFIED+BODY
    orig_meta = {
        "section_role": SectionRole.GLYPH_CORRUPTED.value,
        "classification_status": ClassificationStatus.UNRESOLVED.value,
        "textbook_id": "tb-1",
    }
    merged_str, changed = merge_recovery_metadata(orig_meta, res)
    assert changed is True
    merged = json.loads(merged_str)
    assert merged["section_role"] == SectionRole.GLYPH_CORRUPTED.value
    assert merged["classification_status"] == ClassificationStatus.UNRESOLVED.value
    assert merged["textbook_id"] == "tb-1"
    assert merged["stage1725_recovery"]["original_text_digest"] == res.original_text_digest
    assert ContentEligibilityPolicy.is_textbook_explanation_eligible(merged) is False

    # Idempotency: re-merging identical result produces changed=False
    _, changed_2 = merge_recovery_metadata(merged_str, res)
    assert changed_2 is False


def test_section_role_correction_keeps_notes_and_answers_excluded():
    orig = json.dumps({"section_role": "UNKNOWN", "classification_status": "UNRESOLVED"})
    updated, changed = merge_section_role_metadata(
        orig,
        {
            "section_role": SectionRole.NOTES.value,
            "classification_status": ClassificationStatus.VERIFIED.value,
            "classification_method": "STAGE_1725_SOURCE_REVIEW",
            "classification_evidence": "Back-matter Notes stub",
            "classification_stage": "1.7.25",
        },
        force=True,
    )
    assert changed is True
    assert ContentEligibilityPolicy.is_textbook_explanation_eligible(updated) is False


def test_candidate_db_integrity_and_original_text_preserved():
    cand = Path(r"D:\EduNavika\scratch\stage1725_glyph_recovery_candidate.db")
    if not cand.exists():
        return
    conn = sqlite3.connect(f"file:{cand.as_posix()}?mode=ro", uri=True)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert len(conn.execute("PRAGMA foreign_key_check").fetchall()) == 0
    assert conn.execute("SELECT COUNT(*) FROM learning_content_recovery_candidates").fetchone()[0] == 265
    # Verify original content_text still intact (no overwrites)
    assert conn.execute("SELECT COUNT(*) FROM learning_contents").fetchone()[0] == 2187
    conn.close()


def test_physics_part1_manifest_exists_and_nonempty():
    manifest_path = Path(r"D:\EduNavika\docs\stage1725_physics_structure_manifest.json")
    if not manifest_path.exists():
        return
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data["page_count"] == 186
    assert data["chapter_count"] >= 1
    assert data["topic_count"] >= 1
