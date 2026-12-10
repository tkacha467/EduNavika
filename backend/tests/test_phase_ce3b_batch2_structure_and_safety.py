"""Phase CE.3B Batch 2 Tests: Cross-Subject Structure Generalization & Hybrid/FAISS Safety."""

from __future__ import annotations

import numpy as np
import pytest

from backend.app.ingestion.cleaner import DeterministicCleaner
from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy, ContentUsagePurpose
from backend.app.ingestion.schemas import ExtractedPage, PageQualityStatus
from backend.app.ingestion.structure import StructureParser
from backend.app.models.textbook_models import RegionProcessingStatus, RegionType
from backend.app.retrieval.dense import DenseRetriever
from backend.app.retrieval.hybrid import HybridRetriever
from backend.app.retrieval.lexical.bm25 import BM25Retriever
from backend.app.retrieval.service import RetrievalService
from backend.app.retrieval.vector_store.faiss_store import FAISSStore


@pytest.mark.parametrize(
    "subject,toc_text,body_pages",
    [
        (
            "Std12_Physics",
            "CONTENTS\nC  H  A  P  T  E  R     1\nELECTRIC CHARGES AND FIELDS\n1.1 Introduction 1\n"
            "C  H  A  P  T  E  R     2\nELECTROSTATIC POTENTIAL AND CAPACITANCE\n2.1 Introduction 45\n",
            [(18, "CHAPTER ONE\nELECTRIC CHARGES AND FIELDS\n1.1 INTRODUCTION\n"), (62, "CHAPTER TWO\nELECTROSTATIC POTENTIAL\n")],
        ),
        (
            "Std11_Chemistry",
            "CONTENTS\nUNIT 1\nSOME BASIC CONCEPTS OF CHEMISTRY\n1.1 Importance of Chemistry 1\n"
            "UNIT 2\nSTRUCTURE OF ATOM\n2.1 Discovery of Electron 29\n",
            [(15, "UNIT 1\nSOME BASIC CONCEPTS OF CHEMISTRY\n1.1 Importance of Chemistry\n"), (43, "UNIT 2\nSTRUCTURE OF ATOM\n")],
        ),
        (
            "Std12_Biology",
            "CONTENTS\nChapter 1\nSexual Reproduction in Flowering Plants\n1.1 Flower 19\n"
            "Chapter 2\nHuman Reproduction\n2.1 Male Reproductive System 42\n",
            [(22, "Chapter 1\nSexual Reproduction in Flowering Plants\n1.1 Flower\n"), (45, "Chapter 2\nHuman Reproduction\n")],
        ),
    ],
)
def test_structure_parser_generalizes_across_std11_12_layouts(subject, toc_text, body_pages):
    cleaner = DeterministicCleaner()
    raw_pages = [(10, toc_text)] + body_pages
    cleaned = [
        cleaner.clean_page(
            ExtractedPage(
                document_id=subject,
                pdf_page_number=pnum,
                raw_text=txt,
                extraction_method="pypdf",
                character_count=len(txt),
                word_count=len(txt.split()),
                alphabetic_ratio=0.75,
                whitespace_ratio=0.15,
                quality_status=PageQualityStatus.EXTRACTED,
            )
        )
        for pnum, txt in raw_pages
    ]
    chapters = StructureParser().parse_structure(cleaned)
    assert len(chapters) == 2
    assert chapters[0].start_pdf_page < chapters[1].start_pdf_page
    assert chapters[0].end_pdf_page < chapters[1].start_pdf_page


def test_hybrid_faiss_and_bm25_enforce_eligibility_and_block_malformed_metadata():
    bm25 = BM25Retriever()
    faiss_store = FAISSStore(dimension=4)

    texts = [
        "Verified Newton second law F = ma",
        "Quarantined integral formula F = ma",
        "Missing metadata chunk F = ma",
        "Stale blocked page F = ma",
    ]
    metas = [
        {
            "chunk_id": "ok_1",
            "content": texts[0],
            "region_type": RegionType.TEXT,
            "processing_status": RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
            "page_verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED",
        },
        {
            "chunk_id": "quar_2",
            "content": texts[1],
            "region_type": RegionType.MATHEMATICAL_EXPRESSION,
            "processing_status": RegionProcessingStatus.QUARANTINED,
        },
        {
            "chunk_id": "malformed_3",
            "content": texts[2],
            # Missing processing_status
        },
        {
            "chunk_id": "stale_4",
            "content": texts[3],
            "region_type": RegionType.TEXT,
            "processing_status": RegionProcessingStatus.AUTOMATICALLY_VALIDATED,
            "page_verification_status": "QUARANTINED_MATH_REGIONS",
        },
    ]
    bm25.add(texts, metas)

    class _MockEmbedder:
        def embed_query(self, q: str):
            return np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

        def embed_documents(self, docs):
            return np.array([[1.0, 0.0, 0.0, 0.0]] * len(docs), dtype=np.float32)

    faiss_store.add(
        np.array([[1.0, 0.0, 0.0, 0.0]] * 4, dtype=np.float32),
        metas,
    )
    dense = DenseRetriever(embedding_model=_MockEmbedder(), vector_store=faiss_store)
    hybrid = HybridRetriever(lexical_retriever=bm25, dense_retriever=dense)
    svc = RetrievalService(hybrid)

    student_hits = svc.retrieve("Newton second law F = ma", top_k=5, purpose=ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL)
    assert [h.chunk_id for h in student_hits] == ["ok_1"]

    gen_hits = svc.retrieve("Newton second law F = ma", top_k=5, purpose=ContentUsagePurpose.QUESTION_GENERATION_SOURCE)
    assert [h.chunk_id for h in gen_hits] == ["ok_1"]

    with pytest.raises(PermissionError):
        ContentEligibilityPolicy.is_metadata_eligible(
            metas[1], ContentUsagePurpose.INTERNAL_ACADEMIC_REVIEW, reviewer_authorized=False
        )
