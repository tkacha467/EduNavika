"""Stage 1.7.8 production enforcement tests for RetrievalService & TextbookRAGService."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import numpy as np

from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.retrieval.dense import DenseRetriever
from backend.app.retrieval.hybrid import HybridRetriever
from backend.app.retrieval.lexical.bm25 import BM25Retriever
from backend.app.retrieval.service import RetrievalService
from backend.app.services.textbook_rag_service import TextbookChunk, TextbookRAGService


class _AdversarialEmbed:
    def embed_documents(self, texts: List[str]) -> np.ndarray:
        return np.array(
            [[1.0, 0.0] if "EXCLUDED" in t else [0.5, 0.866] for t in texts],
            dtype=np.float32,
        )

    def embed_query(self, query: str) -> np.ndarray:
        return np.array([1.0, 0.0], dtype=np.float32)


class _MemStore:
    def __init__(self) -> None:
        self.emb: Optional[np.ndarray] = None
        self.meta: List[Dict[str, Any]] = []

    def add(self, embeddings: np.ndarray, metadata: List[Dict[str, Any]]) -> None:
        self.emb = embeddings
        self.meta = list(metadata)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        assert self.emb is not None
        scores = self.emb @ query_embedding
        order = np.argsort(scores)[::-1]
        out: List[Dict[str, Any]] = []
        for idx in order:
            m = self.meta[idx]
            if filters and any(m.get(k) != v for k, v in filters.items()):
                continue
            out.append({"chunk_id": m["chunk_id"], "score": float(scores[idx]), "metadata": m, "retrieval_method": "dense"})
            if len(out) >= top_k:
                break
        return out


def test_retrieval_service_dedicated_explanation_method_blocks_leakage() -> None:
    docs = [
        ("body_1", "waves superposition interference amplitude", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "Verified body explanation on wave superposition.",
            "source_document": "Std 11 Physics (Part 2)",
            "source_page": 137,
            "source_reference": "Ch 14 p.137",
            "section_role": "BODY",
            "classification_status": "VERIFIED",
            "content_metadata": json.dumps({"section_role": "BODY", "classification_status": "VERIFIED"}),
        }),
        ("ex_sum", "EXCLUDED waves superposition interference amplitude waves", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "SUMMARY of waves.",
            "content_metadata": json.dumps({"section_role": "SUMMARY", "classification_status": "VERIFIED"}),
        }),
        ("ex_exc", "EXCLUDED waves superposition interference amplitude waves", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "EXERCISES for waves.",
            "content_metadata": json.dumps({"section_role": "EXERCISES", "classification_status": "VERIFIED"}),
        }),
        ("ex_ans", "EXCLUDED waves superposition interference amplitude waves", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "ANSWERS key.",
            "content_metadata": json.dumps({"section_role": "ANSWERS", "classification_status": "VERIFIED"}),
        }),
        ("ex_gly", "EXCLUDED waves superposition interference amplitude waves", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "/c80/c72/c89/c83/c73/c67/c83",
            "content_metadata": json.dumps({"section_role": "GLYPH_CORRUPTED", "classification_status": "UNRESOLVED"}),
        }),
        ("ex_missing", "EXCLUDED waves superposition interference amplitude waves", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "Unannotated textbook chunk.",
        }),
        ("ex_malformed", "EXCLUDED waves superposition interference amplitude waves", {
            "source_type": "TEXTBOOK_PASSAGE",
            "processing_status": "HUMAN_REVIEWED",
            "content": "Malformed metadata.",
            "content_metadata": "{not-json",
        }),
        ("nontb_lab", "waves superposition interactive lab", {
            "source_type": "CONCEPT_LAB",
            "processing_status": "HUMAN_REVIEWED",
            "content": "Interactive wave superposition simulation.",
        }),
    ]
    bm25 = BM25Retriever()
    dense = DenseRetriever(_AdversarialEmbed(), _MemStore())
    hybrid = HybridRetriever(bm25, dense)
    metas = [{"chunk_id": cid, **m} for cid, _t, m in docs]
    hybrid.add([t for _c, t, _m in docs], metas)

    svc = RetrievalService(hybrid)
    results = svc.retrieve_textbook_explanations("waves superposition", top_k=10)
    ids = {r.chunk_id for r in results}
    assert ids == {"body_1", "nontb_lab"}

    body = next(r for r in results if r.chunk_id == "body_1")
    assert body.section_role == "BODY"
    assert body.classification_status == "VERIFIED"
    assert body.source_page == 137
    assert body.content_metadata is not None
    assert ContentEligibilityPolicy.is_candidate_explanation_eligible(
        {"source_type": "TEXTBOOK_PASSAGE", "content_metadata": body.content_metadata}
    ) is True


def test_textbook_rag_service_retrieve_for_explanation_fails_closed() -> None:
    """Actual TextbookRAGService.retrieve_for_explanation() rejects chunks lacking VERIFIED BODY metadata."""
    chunk = TextbookChunk(
        chunk_id="c1",
        text="Newton second law relates force and acceleration F = m a.",
        standard_grade=11,
        subject_code="PHY11",
        chapter_id="ch4",
        chapter_title="Laws of Motion",
        topic_id="tp4_2",
        topic_title="Second Law",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
        student_approved=True,
    )
    svc = TextbookRAGService.__new__(TextbookRAGService)
    svc._all_chunks = [chunk]

    # Without section-role metadata, dedicated explanation retrieval fails closed (INSUFFICIENT_EVIDENCE)
    res = svc.retrieve_for_explanation(query="Newton second law", standard_grade=11, subject_code="PHY11")
    assert res["status"] == "INSUFFICIENT_EVIDENCE"
    assert res["chunks"] == []
