"""Phase CE.3B Batch 3 Tests: Interrupted Ingestion Resume & Multi-Part Subject Deduplication."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.app.ingestion.batch_staging_service import BatchIngestionCoordinator
from backend.app.ingestion.scientific_recovery_service import ScientificRecoveryService
from backend.app.models.curriculum_models import Subject
from backend.app.models.textbook_models import TextbookPageRecord, TextbookRegionRecord, TextbookVolume


PHYS_P1 = Path("D:/EduNavika/GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 1_English Medium.pdf")
PHYS_P2 = Path("D:/EduNavika/GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 2_English Medium.pdf")


@pytest.mark.skipif(not (PHYS_P1.exists() and PHYS_P2.exists()), reason="Local Std-11 Physics PDFs not present")
def test_interrupted_recovery_resume_and_multipart_subject_sharing(db_session):
    # Stage Physics Part 1 & Part 2 under same Subject code PHY11 -> only 1 Subject row created
    r1 = BatchIngestionCoordinator.stage_single_book(
        db_session,
        pdf_path=PHYS_P1,
        standard_grade=11,
        subject_name="Physics",
        subject_code="PHY11",
        title="Physics Part 1 (Class XI)",
        edition="2024-25",
        volume_part="Part 1",
    )
    r2 = BatchIngestionCoordinator.stage_single_book(
        db_session,
        pdf_path=PHYS_P2,
        standard_grade=11,
        subject_name="Physics",
        subject_code="PHY11",
        title="Physics Part 2 (Class XI)",
        edition="2024-25",
        volume_part="Part 2",
    )
    assert db_session.query(Subject).filter(Subject.code == "PHY11").count() == 1
    assert db_session.query(TextbookVolume).count() == 2
    assert db_session.query(TextbookPageRecord).count() == 186 + 164

    # Simulate interrupted recovery on Part 1: process 10 pages, then resume next 10 pages
    tb1_id = r1["textbook_id"]
    b1 = ScientificRecoveryService.recover_unresolved_pages(
        db_session, textbook_id=tb1_id, pdf_path=PHYS_P1, page_limit=10, enable_ocr=False
    )
    assert b1["pages_processed_now"] == 10
    regions_after_b1 = db_session.query(TextbookRegionRecord).filter(TextbookRegionRecord.textbook_id == tb1_id).count()
    assert regions_after_b1 >= 10

    b2 = ScientificRecoveryService.recover_unresolved_pages(
        db_session, textbook_id=tb1_id, pdf_path=PHYS_P1, page_limit=10, enable_ocr=False
    )
    assert b2["pages_processed_now"] == 10
    regions_after_b2 = db_session.query(TextbookRegionRecord).filter(TextbookRegionRecord.textbook_id == tb1_id).count()
    assert regions_after_b2 > regions_after_b1
    assert r2["publication_stage"] != "PUBLISHED"
