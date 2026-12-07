"""Phase CE.3A Batch 3 Tests: 13-Book Manifest, Std 11 Maths Controlled Staging & Publication Gates."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.ingestion.batch_staging_service import (
    BatchIngestionCoordinator,
    build_13_textbook_staging_manifest,
    build_ip_and_license_inventory,
)
from backend.app.ingestion.content_eligibility import TextbookLifecycleStage
from backend.app.models.textbook_models import TextbookPageRecord, TextbookVolume


MATHS_PDF = Path("D:/EduNavika/GSEB-Dataset/STD-11th/SCIENCE/Std-11_Maths_EnglishMedium.pdf")
MATHS_REPORT = Path("D:/EduNavika/data/processed/reports/ce3a_std11_maths_staging_report.json")


def test_13_textbook_staging_manifest_and_ip_inventory():
    manifest = build_13_textbook_staging_manifest()
    assert manifest["total_books"] == 13
    assert manifest["total_pages"] == 2803
    unverified = [b for b in manifest["books"] if b["edition_verification_status"] == "EDITION_UNVERIFIED_REQUIRES_NCERT_CHECK"]
    assert len(unverified) == 2  # Std 12 Maths Part 1 & Part 2

    ip_inv = build_ip_and_license_inventory()
    assert len(ip_inv["components"]) >= 11
    assert any(c["component"] == "pymupdf" and "AGPL" in c["code_license"] for c in ip_inv["components"])


@pytest.mark.skipif(not MATHS_PDF.exists(), reason="Local Std-11 Maths PDF not present")
def test_std11_maths_controlled_staging_idempotency_and_publication_gate(db_session):
    res1 = BatchIngestionCoordinator.stage_single_book(
        db_session,
        pdf_path=MATHS_PDF,
        standard_grade=11,
        subject_name="Mathematics",
        subject_code="MAT11",
        title="Mathematics (Class XI)",
        edition="2024-25 GSEB/NCERT",
        volume_part="Combined",
        language="en",
        publisher="NCERT/GSEB",
        publication_year=2025,
    )
    tb_id = res1["textbook_id"]
    assert res1["total_pages_processed"] == 376
    assert res1["publication_stage"] != TextbookLifecycleStage.PUBLISHED.value
    assert db_session.query(TextbookPageRecord).filter(TextbookPageRecord.textbook_id == tb_id).count() == 376

    # Restart/idempotency check: re-running creates 0 duplicates
    res2 = BatchIngestionCoordinator.stage_single_book(
        db_session,
        pdf_path=MATHS_PDF,
        standard_grade=11,
        subject_name="Mathematics",
        subject_code="MAT11",
        title="Mathematics (Class XI)",
        edition="2024-25 GSEB/NCERT",
        volume_part="Combined",
        language="en",
        publisher="NCERT/GSEB",
        publication_year=2025,
    )
    assert res2["concepts_created"] == 0
    assert db_session.query(TextbookVolume).count() == 1
    assert db_session.query(TextbookPageRecord).filter(TextbookPageRecord.textbook_id == tb_id).count() == 376

    # Publication gate: unauthorized promotion must fail
    with pytest.raises(PermissionError):
        BatchIngestionCoordinator.promote_stage(
            db_session, textbook_id=tb_id, target_stage=TextbookLifecycleStage.PUBLISHED, reviewer_authorized=False
        )

    diag = BatchIngestionCoordinator.get_book_diagnostics(db_session, textbook_id=tb_id)
    diag["chapters"] = res1["chapters"]
    diag["chapters_reconciled"] = res1["chapters_reconciled"]
    diag["topics_reconciled"] = res1["topics_reconciled"]
    MATHS_REPORT.parent.mkdir(parents=True, exist_ok=True)
    MATHS_REPORT.write_text(json.dumps(diag, indent=2), encoding="utf-8")
