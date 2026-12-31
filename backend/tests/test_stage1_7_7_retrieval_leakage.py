"""Stage 1.7.7 adversarial retrieval-leakage validation tests.

Proves that excluded textbook content (SUMMARY, EXERCISES, ANSWERS, INDEX, NOTES,
POINTS_TO_PONDER, BIBLIOGRAPHY, GLYPH_CORRUPTED, UNRESOLVED, REJECTED, missing/malformed
metadata) can NEVER leak into BM25, Dense, or Hybrid RRF results even when its relevance
score exceeds eligible BODY content, while non-textbook sources pass through intact.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import numpy as np

from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.retrieval.dense import DenseRetriever
from backend.app.retrieval.hybrid import HybridRetriever
from backend.app.retrieval.lexical.bm25 import BM25Retriever


class _FakeEmbedding:
    """Deterministic unit-vector embedding model for testing Dense/Hybrid without FAISS."""

    def embed_documents(self, texts: List[str]) -> np.ndarray:
        # Deliberately give excluded candidates higher similarity to query [1, 0]
        return np.array(
            [[1.0, 0.0] if "EXCLUDED" in t else [0.6, 0.8] for t in texts],
            dtype=np.float32,
        )

    def embed_query(self, query: str) -> np.ndarray:
        return np.array([1.0, 0.0], dtype=np.float32)


class _InMemoryVectorStore:
    """Minimal VectorStore stub returning cosine-ordered results with metadata intact."""

    def __init__(self) -> None:
        self.embeddings: Optional[np.ndarray] = None
        self.metadata: List[Dict[str, Any]] = []

    def add(self, embeddings: np.ndarray, metadata: List[Dict[str, Any]]) -> None:
        self.embeddings = embeddings
        self.metadata = list(metadata)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        assert self.embeddings is not None
        scores = self.embeddings @ query_embedding
        order = np.argsort(scores)[::-1]
        out: List[Dict[str, Any]] = []
        for idx in order:
            meta = self.metadata[idx]
            if filters and any(meta.get(k) != v for k, v in filters.items()):
                continue
            out.append(
                {
                    "chunk_id": meta["chunk_id"],
                    "score": float(scores[idx]),
                    "metadata": meta,
                    "retrieval_method": "dense",
                }
            )
            if len(out) >= top_k:
                break
        return out


def _build_adversarial_corpus():
    # Every excluded doc repeats "kinetic theory gas" heavily so BM25 ranks it HIGHER than BODY
    entries = [
        ("body_ok", "kinetic theory gas pressure", {"section_role": "BODY", "classification_status": "VERIFIED"}, "TEXTBOOK_PASSAGE"),
        ("ex_sum", "EXCLUDED kinetic theory gas kinetic theory gas summary", {"section_role": "SUMMARY", "classification_status": "VERIFIED"}, "TEXTBOOK_PASSAGE"),
        ("ex_exc", "EXCLUDED kinetic theory gas kinetic theory gas exercises", {"section_role": "EXERCISES", "classification_status": "VERIFIED"}, "TEXTBOOK_PASSAGE"),
        ("ex_ans", "EXCLUDED kinetic theory gas kinetic theory gas answers", {"section_role": "ANSWERS", "classification_status": "VERIFIED"}, "TEXTBOOK_PASSAGE"),
        ("ex_idx", "EXCLUDED kinetic theory gas kinetic theory gas index", {"section_role": "INDEX", "classification_status": "VERIFIED"}, "TEXTBOOK_PASSAGE"),
        ("ex_nts", "EXCLUDED kinetic theory gas kinetic theory gas notes", {"section_role": "NOTES", "classification_status": "VERIFIED"}, "TEXTBOOK_PASSAGE"),
        ("ex_gly", "EXCLUDED kinetic theory gas kinetic theory gas glyph", {"section_role": "GLYPH_CORRUPTED", "classification_status": "UNRESOLVED"}, "TEXTBOOK_PASSAGE"),
        ("ex_unr", "EXCLUDED kinetic theory gas kinetic theory gas unres", {"section_role": "BODY", "classification_status": "UNRESOLVED"}, "TEXTBOOK_PASSAGE"),
        ("ex_rej", "EXCLUDED kinetic theory gas kinetic theory gas rejec", {"section_role": "BODY", "classification_status": "REJECTED"}, "TEXTBOOK_PASSAGE"),
        ("ex_mis", "EXCLUDED kinetic theory gas kinetic theory gas missi", None, "TEXTBOOK_PASSAGE"),
        ("ex_bad", "EXCLUDED kinetic theory gas kinetic theory gas malfo", "{bad-json", "TEXTBOOK_PASSAGE"),
        ("nontb", "kinetic theory gas simulation lab note", None, "CONCEPT_LAB"),
    ]
    texts = [e[1] for e in entries]
    metas = []
    for cid, _txt, cm, stype in entries:
        meta: Dict[str, Any] = {
            "chunk_id": cid,
            "source_type": stype,
            "topic_id": f"tp_{cid}",
            "source_page": 100,
            "source_document": "Std 11 Physics (Part 2)",
            "source_reference": f"ref_{cid}",
        }
        if cm is not None:
            meta["content_metadata"] = json.dumps(cm) if isinstance(cm, dict) else cm
        metas.append(meta)
    return texts, metas


def test_bm25_blocks_all_excluded_even_with_higher_score() -> None:
    texts, metas = _build_adversarial_corpus()
    bm25 = BM25Retriever()
    bm25.add(texts, metas)

    # Without gate, excluded items DO leak at the top (proving adversarial setup is valid)
    unfiltered = bm25.search("kinetic theory gas", top_k=12, enforce_explanation_eligibility=False)
    unfiltered_ids = {r["chunk_id"] for r in unfiltered}
    assert "ex_sum" in unfiltered_ids and "ex_exc" in unfiltered_ids

    # With Stage 1.7.7 gate: ZERO excluded textbook candidates leak; BODY + non-textbook remain
    filtered = bm25.search("kinetic theory gas", top_k=12, enforce_explanation_eligibility=True)
    returned_ids = {r["chunk_id"] for r in filtered}
    assert returned_ids == {"body_ok", "nontb"}


def test_dense_blocks_all_excluded_even_with_higher_similarity() -> None:
    texts, metas = _build_adversarial_corpus()
    dense = DenseRetriever(_FakeEmbedding(), _InMemoryVectorStore())
    dense.add(texts, metas)

    filtered = dense.search("kinetic theory gas", top_k=12, enforce_explanation_eligibility=True)
    returned_ids = {r["chunk_id"] for r in filtered}
    assert returned_ids == {"body_ok", "nontb"}


def test_hybrid_fusion_blocks_all_excluded_and_preserves_metadata() -> None:
    texts, metas = _build_adversarial_corpus()
    bm25 = BM25Retriever()
    dense = DenseRetriever(_FakeEmbedding(), _InMemoryVectorStore())
    hybrid = HybridRetriever(bm25, dense)
    hybrid.add(texts, metas)

    filtered = hybrid.search("kinetic theory gas", top_k=12, enforce_explanation_eligibility=True)
    returned_ids = {r["chunk_id"] for r in filtered}
    assert returned_ids == {"body_ok", "nontb"}

    # Verify required metadata fields propagate cleanly through RRF fusion
    body_hit = next(r for r in filtered if r["chunk_id"] == "body_ok")
    meta = body_hit["metadata"]
    for field in ("content_metadata", "topic_id", "source_page", "source_document", "source_reference"):
        assert field in meta
    assert ContentEligibilityPolicy.is_candidate_explanation_eligible(meta) is True
    assert json.loads(meta["content_metadata"])["section_role"] == "BODY"
    assert json.loads(meta["content_metadata"])["classification_status"] == "VERIFIED"


def test_candidate_eligibility_policy_matrix() -> None:
    assert ContentEligibilityPolicy.is_candidate_explanation_eligible(
        {"source_type": "TEXTBOOK_PASSAGE", "section_role": "BODY", "classification_status": "VERIFIED"}
    ) is True
    assert ContentEligibilityPolicy.is_candidate_explanation_eligible(
        {"source_type": "CONCEPT_LAB"}
    ) is True
    for bad in (
        {"source_type": "TEXTBOOK_PASSAGE"},
        {"source_type": "TEXTBOOK_PASSAGE", "content_metadata": "{bad"},
        {"source_type": "TEXTBOOK_PASSAGE", "section_role": "SUMMARY", "classification_status": "VERIFIED"},
        {"source_type": "TEXTBOOK_PASSAGE", "section_role": "BODY", "classification_status": "UNRESOLVED"},
        {"source_type": "TEXTBOOK_PASSAGE", "section_role": "BODY", "classification_status": "REJECTED"},
        {"source_type": "TEXTBOOK_PASSAGE", "section_role": "GLYPH_CORRUPTED", "classification_status": "UNRESOLVED"},
    ):
        assert ContentEligibilityPolicy.is_candidate_explanation_eligible(bad) is False
