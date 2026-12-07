"""Phase CE.3A Batch 1 Tests: Purpose-Specific Content Eligibility & Retrieval Safety."""

from __future__ import annotations

import uuid

import pytest

from backend.app.ingestion.content_eligibility import (
    ContentEligibilityPolicy,
    ContentUsagePurpose,
    TextbookLifecycleStage,
)
from backend.app.ingestion.scientific_recovery_service import ScientificRecoveryService
from backend.app.models.curriculum_models import Standard, Subject
from backend.app.models.textbook_models import (
    RegionProcessingStatus,
    RegionType,
    TextbookPageRecord,
    TextbookRegionRecord,
    TextbookVolume,
)
from backend.app.retrieval.lexical.bm25 import BM25Retriever
from backend.app.retrieval.service import RetrievalService


def test_purpose_specific_eligibility_blocks_unverified_and_requires_reviewer_auth():
    with pytest.raises(PermissionError):
        ContentEligibilityPolicy.check_region_eligibility(
            region_type=RegionType.MATHEMATICAL_EXPRESSION,
            processing_status=RegionProcessingStatus.QUARANTINED,
            purpose=ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW,
            reviewer_authorized=False,
        )

    assert (
        ContentEligibilityPolicy.check_region_eligibility(
            region_type=RegionType.MATHEMATICAL_EXPRESSION,
            processing_status=RegionProcessingStatus.QUARANTINED,
            purpose=ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW,
            reviewer_authorized=True,
        )
        is True
    )

    # RECOVERED_UNVERIFIED must NOT reach student learning retrieval or question generation
    assert (
        ContentEligibilityPolicy.check_region_eligibility(
            region_type=RegionType.MATHEMATICAL_EXPRESSION,
            processing_status=RegionProcessingStatus.RECOVERED_UNVERIFIED,
            purpose=ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL,
        )
        is False
    )
    assert (
        ContentEligibilityPolicy.check_region_eligibility(
            region_type=RegionType.TEXT,
            processing_status=RegionProcessingStatus.RECOVERED_UNVERIFIED,
            purpose=ContentUsagePurpose.QUESTION_GENERATION_SOURCE,
        )
        is False
    )

    # FORMAL_RESEARCH_ASSESSMENT requires HUMAN_REVIEWED + APPROVED_FOR_SPECIFIC_USE/PUBLISHED
    assert (
        ContentEligibilityPolicy.check_region_eligibility(
            region_type=RegionType.TEXT,
            processing_status=RegionProcessingStatus.HUMAN_REVIEWED,
            purpose=ContentUsagePurpose.FORMAL_RESEARCH_ASSESSMENT,
            textbook_stage=TextbookLifecycleStage.STAGED_FOR_REVIEW.value,
        )
        is False
    )
    assert (
        ContentEligibilityPolicy.check_region_eligibility(
            region_type=RegionType.TEXT,
            processing_status=RegionProcessingStatus.HUMAN_REVIEWED,
            purpose=ContentUsagePurpose.FORMAL_RESEARCH_ASSESSMENT,
            textbook_stage=TextbookLifecycleStage.APPROVED_FOR_SPECIFIC_USE.value,
        )
        is True
    )


def test_cached_bm25_index_cannot_bypass_quarantine_or_unverified_policy():
    bm25 = BM25Retriever()
    bm25.add(
        [
            "Newton second law force mass acceleration F = ma",
            "Quarantined stacked integral formula F = ma",
            "Unverified OCR formula F = ma",
            "Blank page",
        ],
        [
            {
                "chunk_id": "c_ok",
                "content": "Newton second law force mass acceleration F = ma",
                "region_type": RegionType.TEXT,
                "processing_status": RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
            },
            {
                "chunk_id": "c_q",
                "content": "Quarantined stacked integral formula F = ma",
                "region_type": RegionType.MATHEMATICAL_EXPRESSION,
                "processing_status": RegionProcessingStatus.QUARANTINED,
            },
            {
                "chunk_id": "c_unv",
                "content": "Unverified OCR formula F = ma",
                "region_type": RegionType.MATHEMATICAL_EXPRESSION,
                "processing_status": RegionProcessingStatus.RECOVERED_UNVERIFIED,
            },
            {
                "chunk_id": "c_blank",
                "content": "Blank page",
                "region_type": RegionType.TEXT,
                "processing_status": RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
                "is_blank": True,
            },
        ],
    )
    svc = RetrievalService(bm25)
    student_hits = svc.retrieve("Newton second law F = ma", top_k=5, purpose=ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL)
    assert [h.chunk_id for h in student_hits] == ["c_ok"]

    gen_hits = svc.retrieve("Newton second law F = ma", top_k=5, purpose=ContentUsagePurpose.QUESTION_GENERATION_SOURCE)
    assert [h.chunk_id for h in gen_hits] == ["c_ok"]


def test_raw_page_retrieval_cannot_bypass_quarantined_page_status(db_session):
    std = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11")
    db_session.add(std)
    db_session.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std.id, name="Physics", code="PHY11")
    db_session.add(subj)
    db_session.flush()
    tb = TextbookVolume(
        id=str(uuid.uuid4()),
        subject_id=subj.id,
        title="Physics P1",
        edition="2024-25",
        volume_part="Part 1",
        language="en",
        publisher="NCERT",
        document_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
        page_count=2,
    )
    db_session.add(tb)
    db_session.flush()

    p_clean = TextbookPageRecord(
        id=str(uuid.uuid4()),
        textbook_id=tb.id,
        pdf_page_number=1,
        page_classification="MACHINE_READABLE",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
        cleaned_text="Clean prose about units.",
        content_sha256="a" * 64,
    )
    p_quar = TextbookPageRecord(
        id=str(uuid.uuid4()),
        textbook_id=tb.id,
        pdf_page_number=2,
        page_classification="MIXED_LAYOUT",
        verification_status="QUARANTINED_MATH_REGIONS",
        cleaned_text="Corrupted math page.",
        content_sha256="b" * 64,
    )
    db_session.add_all([p_clean, p_quar])
    db_session.flush()

    db_session.add(
        TextbookRegionRecord(
            id=str(uuid.uuid4()),
            textbook_id=tb.id,
            textbook_page_id=p_quar.id,
            region_index=0,
            pdf_page_number=2,
            region_type=RegionType.MATHEMATICAL_EXPRESSION,
            original_representation="2 0 1 2 x",
            processing_status=RegionProcessingStatus.QUARANTINED,
        )
    )
    db_session.commit()

    with pytest.raises(PermissionError):
        ScientificRecoveryService.build_safe_retrieval_corpus(
            db_session, textbook_id=tb.id, purpose=ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW, reviewer_authorized=False
        )

    student_corpus = ScientificRecoveryService.build_safe_retrieval_corpus(
        db_session, textbook_id=tb.id, purpose=ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL
    )
    assert len(student_corpus) == 1
    assert student_corpus[0]["metadata"]["pdf_page_number"] == 1
