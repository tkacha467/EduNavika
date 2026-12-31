"""Stage 1.7.9 tests: TextbookChunk metadata hydration & functional retrieval validation."""

from __future__ import annotations

import json

from backend.app.services.textbook_rag_service import (
    TextbookRAGService,
    chunk_textbook_passage,
)


def _chunk(cid: str, text: str, content_metadata):
    return chunk_textbook_passage(
        text=text,
        standard_grade=11,
        subject_code="PHY11",
        chapter_id="ch12",
        chapter_title="Kinetic Theory",
        topic_id="tp12_4",
        topic_title="Ideal Gas",
        source_content_id=cid,
        verification_status="HUMAN_APPROVED",
        student_approved=True,
        content_metadata=content_metadata,
        extra_metadata={
            "source_document": "Std 11 Physics (Part 2)",
            "source_page": 98,
            "source_reference": f"Std 11 Physics (Part 2) | PDF p.98 | {cid}",
        },
    )[0]


def test_positive_and_negative_metadata_hydration_end_to_end() -> None:
    """
    Proves BOTH:
    - eligible_textbook_passages_successfully_retrieved > 0 (both valid BODY chunks returned)
    - excluded_textbook_candidates_in_final_llm_context == 0 (all 13 ineligible roles blocked)
    """
    body_meta_dict = {
        "section_role": "BODY",
        "classification_status": "VERIFIED",
        "classification_method": "SOURCE_TEXT_EVIDENCE",
        "classification_evidence": "Verified prose body",
        "classification_stage": "1.7.6",
    }
    body_meta_json = json.dumps(body_meta_dict)

    chunks = [
        _chunk("body_dict", "kinetic theory ideal gas pressure molecules elastic collisions", body_meta_dict),
        _chunk("body_json", "kinetic theory ideal gas temperature average kinetic energy", body_meta_json),
        # 13 adversarial ineligible chunks with repeated query terms to out-rank BODY if unfiltered
        _chunk("ex_sum", "EXCLUDED kinetic theory ideal gas kinetic theory summary", {"section_role": "SUMMARY", "classification_status": "VERIFIED"}),
        _chunk("ex_exc", "EXCLUDED kinetic theory ideal gas kinetic theory exercises", {"section_role": "EXERCISES", "classification_status": "VERIFIED"}),
        _chunk("ex_ans", "EXCLUDED kinetic theory ideal gas kinetic theory answers", {"section_role": "ANSWERS", "classification_status": "VERIFIED"}),
        _chunk("ex_ptp", "EXCLUDED kinetic theory ideal gas kinetic theory ponder", {"section_role": "POINTS_TO_PONDER", "classification_status": "VERIFIED"}),
        _chunk("ex_idx", "EXCLUDED kinetic theory ideal gas kinetic theory index", {"section_role": "INDEX", "classification_status": "VERIFIED"}),
        _chunk("ex_bib", "EXCLUDED kinetic theory ideal gas kinetic theory bibliography", {"section_role": "BIBLIOGRAPHY", "classification_status": "VERIFIED"}),
        _chunk("ex_nts", "EXCLUDED kinetic theory ideal gas kinetic theory notes", {"section_role": "NOTES", "classification_status": "VERIFIED"}),
        _chunk("ex_gly", "EXCLUDED kinetic theory ideal gas kinetic theory glyph", {"section_role": "GLYPH_CORRUPTED", "classification_status": "UNRESOLVED"}),
        _chunk("ex_unk", "EXCLUDED kinetic theory ideal gas kinetic theory unknown", {"section_role": "UNKNOWN", "classification_status": "UNRESOLVED"}),
        _chunk("ex_mis", "EXCLUDED kinetic theory ideal gas kinetic theory missing", None),
        _chunk("ex_bad", "EXCLUDED kinetic theory ideal gas kinetic theory malformed", "{bad-json"),
        _chunk("ex_unr", "EXCLUDED kinetic theory ideal gas kinetic theory unresolved", {"section_role": "BODY", "classification_status": "UNRESOLVED"}),
        _chunk("ex_rej", "EXCLUDED kinetic theory ideal gas kinetic theory rejected", {"section_role": "BODY", "classification_status": "REJECTED"}),
    ]

    svc = TextbookRAGService(chunks)
    res = svc.retrieve_for_explanation(
        query="kinetic theory ideal gas",
        top_k=10,
        standard_grade=11,
        subject_code="PHY11",
    )
    assert res["status"] == "EVIDENCE_FOUND"
    returned_source_ids = {c["metadata"]["source_content_id"] for c in res["chunks"]}
    assert returned_source_ids == {"body_dict", "body_json"}

    # Verify full provenance & classification metadata survived the complete pipeline
    for hit in res["chunks"]:
        meta = hit["metadata"]
        assert meta["section_role"] == "BODY"
        assert meta["classification_status"] == "VERIFIED"
        assert meta["classification_method"] == "SOURCE_TEXT_EVIDENCE"
        assert meta["classification_stage"] == "1.7.6"
        assert meta["source_document"] == "Std 11 Physics (Part 2)"
        assert meta["source_page"] == 98
        assert meta["topic_id"] == "tp12_4"
        assert "content_metadata" in meta
