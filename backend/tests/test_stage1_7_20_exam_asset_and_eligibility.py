"""Stage 1.7.20 automated tests: Exam Asset Registry & Question Eligibility Policy."""

from __future__ import annotations

from pathlib import Path

from backend.app.domain.question_eligibility import (
    QuestionPurpose,
    evaluate_question_eligibility,
)
from backend.app.ingestion.exam_asset_registry import (
    AssetCategory,
    build_exam_asset_registry,
    is_macos_metadata_artifact,
    stable_asset_id,
    validate_pdf_signature,
)


def _write_pdf(path: Path, body: bytes = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n%%EOF") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


def test_macos_exclusion_and_pdf_signature_validation(tmp_path: Path) -> None:
    assert is_macos_metadata_artifact("Dataset/__MACOSX/jee/._2025_1_English.pdf") is True
    assert is_macos_metadata_artifact("Dataset/jee/._hidden.pdf") is True
    assert is_macos_metadata_artifact("Dataset/jee/2025_1_English.pdf") is False

    good = tmp_path / "good.pdf"
    bad = tmp_path / "bad.pdf"
    empty = tmp_path / "empty.pdf"
    _write_pdf(good)
    bad.write_bytes(b"NOT_A_PDF")
    empty.write_bytes(b"")

    assert validate_pdf_signature(good) == (True, None)
    assert validate_pdf_signature(bad) == (False, "INVALID_PDF_SIGNATURE")
    assert validate_pdf_signature(empty) == (False, "EMPTY_FILE")


def test_registry_deterministic_duplicates_and_idempotency(tmp_path: Path) -> None:
    _write_pdf(tmp_path / "Dataset/jee/2025_1_English.pdf", b"%PDF-1.7\ncontent-A")
    _write_pdf(tmp_path / "Dataset/jee/2025_1_English_copy.pdf", b"%PDF-1.7\ncontent-A")
    _write_pdf(tmp_path / "Dataset/jee/2025_2_English.pdf", b"%PDF-1.3\ncontent-B")
    _write_pdf(tmp_path / "Dataset/__MACOSX/jee/._2025_1_English.pdf", b"%PDF-1.7\nmac")
    _write_pdf(tmp_path / "STD-11th/physics.pdf", b"%PDF-1.7\ntextbook")
    _write_pdf(tmp_path / "Dataset/neet/neet-2021.pdf", b"%PDF-1.7\nneet")

    r1 = build_exam_asset_registry(tmp_path, timestamp="2026-12-30T00:00:00+00:00")
    r2 = build_exam_asset_registry(tmp_path, timestamp="2026-12-30T00:00:00+00:00")
    assert r1 == r2
    assert r1["category_counts"][AssetCategory.METADATA_ARTIFACT.value] == 1
    assert r1["category_counts"][AssetCategory.TEXTBOOK.value] == 1
    assert r1["category_counts"][AssetCategory.EXAM_QUESTION_PAPER.value] == 4
    assert r1["duplicate_group_count"] == 1
    assert all(a["import_eligible"] is False for a in r1["assets"])
    assert stable_asset_id("a/b.pdf", "ABC") == stable_asset_id("a\\b.pdf", "ABC")


def test_question_eligibility_blocks_pending_rights_and_quarantine() -> None:
    # Legacy NEET row contradiction: APPROVED publish_permission while PENDING_LEGAL_REVIEW
    legacy_neet = {
        "question_type": "SCQ",
        "exam_paper_id": "ep1",
        "topic_id": "tp1",
        "answer_verification_status": "VERIFIED",
        "quarantine_status": "CLEAN",
        "rights_status": "PENDING_LEGAL_REVIEW",
        "publish_permission": "APPROVED",
        "scoring_policy_version": "neet-2021-v1",
    }
    d_scored = evaluate_question_eligibility(legacy_neet, QuestionPurpose.SCORED_EXAM)
    assert d_scored.eligible is False
    assert any(c.startswith("PENDING_RIGHTS_REVIEW") for c in d_scored.reason_codes)

    d_rev_denied = evaluate_question_eligibility(legacy_neet, QuestionPurpose.REVIEWER_INSPECTION, reviewer_authorized=False)
    assert d_rev_denied.eligible is False
    d_rev_ok = evaluate_question_eligibility(legacy_neet, QuestionPurpose.REVIEWER_INSPECTION, reviewer_authorized=True)
    assert d_rev_ok.eligible is True

    # Fully cleared question succeeds across SCQ, MULTIPLE_CORRECT, NUMERICAL, MATCHING
    for qtype in ("SCQ", "MULTIPLE_CORRECT", "NUMERICAL", "MATCHING"):
        ok_q = {
            **legacy_neet,
            "question_type": qtype,
            "rights_status": "RIGHTS_CLEARED",
        }
        assert evaluate_question_eligibility(ok_q, QuestionPurpose.STUDENT_PRACTICE).eligible is True
        assert evaluate_question_eligibility(ok_q, QuestionPurpose.SCORED_EXAM).eligible is True
        assert evaluate_question_eligibility(ok_q, QuestionPurpose.PUBLIC_REDISTRIBUTION).eligible is True

    # Quarantined JEE 2025 row blocked from student practice
    q_jee = {**legacy_neet, "quarantine_status": "QUARANTINED_MIXED_PROVENANCE", "rights_status": "RIGHTS_CLEARED"}
    assert evaluate_question_eligibility(q_jee, QuestionPurpose.STUDENT_PRACTICE).eligible is False
