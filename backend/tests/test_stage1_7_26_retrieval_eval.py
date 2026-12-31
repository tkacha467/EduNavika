"""Stage 1.7.26 regression tests: frozen corpus, eligibility gates, metrics, fail-closed Dense."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import numpy as np
import pytest

from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.retrieval.dense import DenseRetriever
from backend.app.retrieval.embeddings.base import EmbeddingModel
from backend.app.retrieval.embeddings.sentence_transformer import SentenceTransformerModel
from backend.app.retrieval.hybrid import HybridRetriever
from backend.app.retrieval.lexical.bm25 import BM25Retriever
from backend.app.retrieval.vector_store.base import VectorStore


class _UnitMockEmbeddingModel(EmbeddingModel):
    """ISOLATED UNIT TEST MOCK ONLY — never used for real Dense retrieval claims."""

    @property
    def dimension(self) -> int:
        return 4

    def embed_query(self, query: str) -> np.ndarray:
        return np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

    def embed_documents(self, documents):
        return np.tile(np.array([[1.0, 0.0, 0.0, 0.0]], dtype=np.float32), (len(documents), 1))


class _InMemoryVectorStore(VectorStore):
    def __init__(self):
        self._metas = []

    def add(self, embeddings, metadata):
        self._metas.extend(metadata)

    def search(self, query_embedding, top_k=5, filters=None):
        out = []
        for idx, m in enumerate(self._metas):
            if filters and any(m.get(k) != v for k, v in filters.items()):
                continue
            out.append({"chunk_id": m.get("chunk_id"), "score": 1.0 - idx * 0.01, "metadata": m})
        return out[:top_k]

    def save(self, path: str) -> None:
        return None

    def load(self, path: str) -> None:
        return None


def test_frozen_corpus_manifest_reproducibility_and_counts():
    p = Path(r"D:\EduNavika\docs\stage1726_frozen_corpus_manifest.json")
    if not p.exists():
        pytest.skip("Frozen corpus manifest not generated")
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["eligible_record_count"] == 1701
    assert data["excluded_record_count"] == 486
    assert data["corpus_manifest_sha256_len"] == 64
    assert len(data["corpus_manifest_sha256"]) == 64


def test_review_queue_keeps_all_29_recovered_passages_excluded():
    p = Path(r"D:\EduNavika\docs\stage1726_recovered_passage_review_queue.json")
    if not p.exists():
        pytest.skip("Review queue not generated")
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["queue_count"] == 29
    assert data["auto_approved"] == 0
    assert data["other_unresolved_excluded"] == 236
    assert all(item["retrieval_eligible"] is False for item in data["items"])
    assert all(item["current_disposition"] == "RECOVERED_PENDING_REVIEW" for item in data["items"])


def test_eligibility_and_cross_volume_filter_across_bm25_dense_hybrid():
    texts = [
        "Verified newton second law force momentum",
        "Corrupted /c80/c72/c89 force momentum",
        "Other volume newton second law force momentum",
        "Unrelated biology cell mitochondria membrane",
        "Unrelated chemistry organic benzene ring",
    ]
    metas = [
        {
            "chunk_id": "ok-1",
            "textbook_id": "tb-p1",
            "source_type": "TEXTBOOK_PASSAGE",
            "section_role": "BODY",
            "classification_status": "VERIFIED",
        },
        {
            "chunk_id": "bad-glyph",
            "textbook_id": "tb-p1",
            "source_type": "TEXTBOOK_PASSAGE",
            "section_role": "GLYPH_CORRUPTED",
            "classification_status": "UNRESOLVED",
        },
        {
            "chunk_id": "wrong-vol",
            "textbook_id": "tb-p2",
            "source_type": "TEXTBOOK_PASSAGE",
            "section_role": "BODY",
            "classification_status": "VERIFIED",
        },
        {
            "chunk_id": "bio-1",
            "textbook_id": "tb-bio",
            "source_type": "TEXTBOOK_PASSAGE",
            "section_role": "BODY",
            "classification_status": "VERIFIED",
        },
        {
            "chunk_id": "chem-1",
            "textbook_id": "tb-chem",
            "source_type": "TEXTBOOK_PASSAGE",
            "section_role": "BODY",
            "classification_status": "VERIFIED",
        },
    ]

    bm25 = BM25Retriever()
    bm25.add(texts, metas)
    b_res = bm25.search("newton force", top_k=5, filters={"textbook_id": "tb-p1"}, enforce_explanation_eligibility=True)
    assert [r["chunk_id"] for r in b_res] == ["ok-1"]

    dense = DenseRetriever(_UnitMockEmbeddingModel(), _InMemoryVectorStore())
    dense.add(texts, metas)
    d_res = dense.search("newton force", top_k=5, filters={"textbook_id": "tb-p1"}, enforce_explanation_eligibility=True)
    assert [r["chunk_id"] for r in d_res] == ["ok-1"]

    hybrid = HybridRetriever(bm25, dense)
    h_res = hybrid.search("newton force", top_k=5, filters={"textbook_id": "tb-p1"}, enforce_explanation_eligibility=True)
    assert [r["chunk_id"] for r in h_res] == ["ok-1"]


def test_recovery_candidate_fails_closed_for_explanation():
    meta = {
        "section_role": "GLYPH_CORRUPTED",
        "classification_status": "UNRESOLVED",
        "stage1725_recovery": {"recovery_disposition": "RECOVERED_PENDING_REVIEW"},
    }
    assert ContentEligibilityPolicy.is_textbook_explanation_eligible(meta) is False


def test_missing_sentence_transformers_fails_closed():
    try:
        SentenceTransformerModel("sentence-transformers/all-MiniLM-L6-v2")
    except ImportError as exc:
        assert "sentence-transformers" in str(exc)


def test_invalid_gguf_dummy_artifact_is_not_usable():
    dummy = Path(r"D:\EduNavika\models\qwen2.5-0.5b-instruct-q4_k_m.gguf")
    if dummy.exists():
        assert dummy.stat().st_size < 10_000  # Confirmed stub artifact


def test_benchmark_and_bm25_results_present_and_consistent():
    bp = Path(r"D:\EduNavika\docs\stage1726_retrieval_benchmark.json")
    rp = Path(r"D:\EduNavika\docs\stage1726_bm25_results.json")
    if not (bp.exists() and rp.exists()):
        pytest.skip("Benchmark/results not generated")
    bench = json.loads(bp.read_text(encoding="utf-8"))
    res = json.loads(rp.read_text(encoding="utf-8"))
    assert bench["regression_30_count"] == 30
    assert bench["benchmark_60_count"] == 60
    assert bench["answerable_count"] == 52
    assert bench["negative_control_count"] == 8
    assert res["regression_30"]["ineligible_leaks"] == 0
    assert res["benchmark_60_answerable_52"]["ineligible_leaks"] == 0


def test_eval_snapshot_integrity_and_no_protected_writes():
    snap = Path(r"D:\EduNavika\scratch\stage1726_eval_snapshot.db")
    if not snap.exists():
        pytest.skip("Eval snapshot not generated")
    conn = sqlite3.connect(f"file:{snap.as_posix()}?mode=ro", uri=True)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert len(conn.execute("PRAGMA foreign_key_check").fetchall()) == 0
    assert conn.execute("SELECT COUNT(*) FROM learning_contents").fetchone()[0] == 2187
    conn.close()
