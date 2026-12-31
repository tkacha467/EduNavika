"""SYNC-03: Shared Examination Asset Registry Contract & Syllabus Migration Tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from backend.app.ingestion.exam_asset_registry import (
    AssetCategory,
    build_exam_asset_registry,
    is_macos_metadata_artifact,
    normalize_sha256,
    validate_pdf_signature,
)
from backend.app.services.exam_asset_registry import build_versioned_exam_asset_registry


def test_sha256_normalization_handles_case_and_empty() -> None:
    upper = "ABCDEF0123456789" * 4
    lower = upper.lower()
    assert normalize_sha256(upper) == lower
    assert normalize_sha256(f"  {upper}  ") == lower
    assert normalize_sha256(lower) == lower
    assert normalize_sha256("") is None
    assert normalize_sha256(None) is None


def test_macos_metadata_exclusion_and_pdf_validation(tmp_path: Path) -> None:
    assert is_macos_metadata_artifact("__MACOSX/jee/._paper.pdf") is True
    assert is_macos_metadata_artifact("jee/._2024_paper1.pdf") is True
    assert is_macos_metadata_artifact("jee/.DS_Store") is True
    assert is_macos_metadata_artifact("jee/2024_paper1.pdf") is False

    missing = tmp_path / "missing.pdf"
    assert validate_pdf_signature(missing) == (False, "FILE_NOT_FOUND")

    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    assert validate_pdf_signature(empty) == (False, "EMPTY_FILE")

    invalid = tmp_path / "invalid.pdf"
    invalid.write_bytes(b"<html>not a pdf</html>")
    assert validate_pdf_signature(invalid) == (False, "INVALID_PDF_SIGNATURE")

    valid = tmp_path / "valid.pdf"
    valid.write_bytes(b"%PDF-1.7\n%mock pdf content\n%%EOF")
    assert validate_pdf_signature(valid) == (True, None)


def test_duplicate_detection_identical_content_different_filenames(tmp_path: Path) -> None:
    jee = tmp_path / "jee"
    mac = tmp_path / "__MACOSX" / "jee"
    jee.mkdir(parents=True)
    mac.mkdir(parents=True)

    payload = b"%PDF-1.4\n%identical exam content\n%%EOF"
    (jee / "2024_paper1.pdf").write_bytes(payload)
    (jee / "2024_paper1_copy.pdf").write_bytes(payload)
    (jee / "corrupt.pdf").write_bytes(b"NOT_A_PDF")
    (mac / "._2024_paper1.pdf").write_bytes(payload)

    reg = build_exam_asset_registry(tmp_path, timestamp="2026-12-31T00:00:00+00:00")
    assets = {a["relative_path"]: a for a in reg["assets"]}

    # macOS metadata excluded from duplicates and flagged explicitly
    assert assets["__MACOSX/jee/._2024_paper1.pdf"]["category"] == AssetCategory.METADATA_ARTIFACT.value
    assert assets["__MACOSX/jee/._2024_paper1.pdf"]["extraction_status"] == "EXCLUDED_METADATA"

    # Corrupt PDF flagged INVALID_PDF
    assert assets["jee/corrupt.pdf"]["extraction_status"] == "INVALID_PDF"

    # Identical valid content with different filenames links duplicate_of deterministically
    a1 = assets["jee/2024_paper1.pdf"]
    a2 = assets["jee/2024_paper1_copy.pdf"]
    assert normalize_sha256(a1["sha256"]) == normalize_sha256(a2["sha256"])
    assert a1["asset_id"] != a2["asset_id"]
    assert a1["duplicate_of"] is None
    assert a2["duplicate_of"] == a1["asset_id"]
    assert reg["duplicate_group_count"] == 1


def test_services_registry_normalizes_hashes_and_filters_macos_artifacts(tmp_path: Path) -> None:
    reports_dir = tmp_path / "data" / "processed" / "reports"
    reports_dir.mkdir(parents=True)
    jee_dir = tmp_path / "GSEB-Dataset" / "Dataset" / "Dataset" / "jee"
    neet_dir = tmp_path / "GSEB-Dataset" / "Dataset" / "Dataset" / "neet"
    jee_dir.mkdir(parents=True)
    neet_dir.mkdir(parents=True)

    valid_pdf = jee_dir / "2026_paper1.pdf"
    valid_bytes = b"%PDF-1.7\n%sample\n%%EOF"
    valid_pdf.write_bytes(valid_bytes)
    upper_sha = hashlib.sha256(valid_bytes).hexdigest().upper()

    (reports_dir / "ce4r_granular_manifest.json").write_text(
        json.dumps(
            {
                "records": [
                    {
                        "record_id": "JEE_ADV_2025_P1",
                        "exam_family": "JEE_ADVANCED",
                        "year": 2025,
                        "local_filename": "2025_paper1.pdf",
                        "checksum_sha256": upper_sha,
                        "official_answer_key_verified": False,
                        "content_use_status": "UNVERIFIED",
                        "availability_status": "LOCAL_PDF_ONLY",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (reports_dir / "ce4r_corpus_inventory.json").write_text(
        json.dumps(
            {
                "competitive_exam_pdfs": [
                    {
                        "dir": "jee_adv",
                        "filename": "2026_paper1.pdf",
                        "relative_path": "GSEB-Dataset/Dataset/Dataset/jee/2026_paper1.pdf",
                        "parsed_year": 2026,
                        "sha256": upper_sha,
                    },
                    {
                        "dir": "jee_adv",
                        "filename": "._2026_paper1.pdf",
                        "relative_path": "__MACOSX/GSEB-Dataset/Dataset/Dataset/jee/._2026_paper1.pdf",
                        "parsed_year": 2026,
                        "sha256": upper_sha,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    reg = build_versioned_exam_asset_registry(tmp_path)
    jee_assets = reg["exam_families"]["JEE_ADVANCED"]["assets"]
    filenames = [a["local_filename"] for a in jee_assets]
    assert "._2026_paper1.pdf" not in filenames
    assert "2025_paper1.pdf" in filenames
    assert "2026_paper1.pdf" in filenames
    for a in jee_assets:
        assert a["checksum_sha256"] == upper_sha.lower()
