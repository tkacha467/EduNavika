from dataclasses import dataclass
import json
import os
import re
import sqlite3
import threading
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from rank_bm25 import BM25Okapi
from tokenizers import Tokenizer
from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.retrieval.embeddings.onnx_minilm import OnnxMiniLMEmbeddingModel
from backend.app.retrieval.index_manifest import load_faiss_bundle_verified
from backend.app.retrieval.rrf import reciprocal_rank_fusion
from backend.app.retrieval.token_chunking import (
    TokenChunkConfig,
    aggregate_chunks_to_parents,
    chunk_corpus_records,
)

VALID_RETRIEVAL_MODES = (
    "bm25_record",
    "bm25_chunk",
    "dense_fp32",
    "dense_int8",
    "hybrid_fp32",
    "hybrid_int8",
)
EXPERIMENTAL_MODES = {"dense_fp32", "dense_int8", "hybrid_fp32", "hybrid_int8"}
DEFAULT_RETRIEVAL_MODE = "bm25_chunk"


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


@dataclass
class RetrievalResponse:
    mode_requested: str
    mode_used: str
    experimental: bool
    fallback_triggered: bool
    fallback_reason: Optional[str]
    results: List[Dict[str, Any]]


class RuntimeRetrievalProvider:
    def __init__(
        self,
        db_path: str,
        model_dir: str,
        fp32_bundle_dir: str,
        int8_bundle_dir: str,
        corpus_fingerprint: str,
        chunk_config: Optional[TokenChunkConfig] = None,
    ):
        self.db_path = db_path
        self.model_dir = model_dir
        self.fp32_bundle_dir = fp32_bundle_dir
        self.int8_bundle_dir = int8_bundle_dir
        self.corpus_fingerprint = corpus_fingerprint
        self.chunk_config = chunk_config or TokenChunkConfig(window_tokens=224, overlap_tokens=32, special_tokens_reserved=2)
        self._lock = threading.Lock()
        self._records: Optional[List[Dict[str, Any]]] = None
        self._bm25_rec: Optional[BM25Okapi] = None
        self._chunks: Optional[List[Dict[str, Any]]] = None
        self._bm25_chk: Optional[BM25Okapi] = None
        self._dense_cache: Dict[str, Tuple[OnnxMiniLMEmbeddingModel, Any]] = {}

    def _ensure_lexical(self) -> None:
        if self._records is not None and self._chunks is not None:
            return
        with self._lock:
            if self._records is not None and self._chunks is not None:
                return
            con = sqlite3.connect(f"file:{self.db_path}?mode=ro&immutable=1", uri=True)
            con.row_factory = sqlite3.Row
            rows = con.execute("""
                SELECT lc.id, lc.topic_id, lc.content_text, lc.source_page,
                       lc.chunk_identifier, lc.content_metadata,
                       t.title AS topic_title, c.id AS chapter_id, c.title AS chapter_title,
                       s.name AS subject_name, st.grade_number AS standard_grade,
                       tv.title AS volume_title
                FROM learning_contents lc
                JOIN topics t ON lc.topic_id = t.id
                JOIN chapters c ON t.chapter_id = c.id
                JOIN subjects s ON c.subject_id = s.id
                JOIN standards st ON s.standard_id = st.id
                LEFT JOIN textbook_volumes tv ON tv.id = json_extract(lc.content_metadata, '$.textbook_id')
                ORDER BY lc.id
            """).fetchall()
            con.close()

            records: List[Dict[str, Any]] = []
            for r in rows:
                meta = json.loads(r["content_metadata"]) if r["content_metadata"] else {}
                if not ContentEligibilityPolicy.is_candidate_explanation_eligible(meta):
                    continue
                records.append({
                    "learning_content_id": r["id"],
                    "parent_chunk_id": r["chunk_identifier"],
                    "content_text": r["content_text"] or "",
                    "metadata": {
                        "chunk_id": r["chunk_identifier"],
                        "parent_chunk_id": r["chunk_identifier"],
                        "parent_learning_content_id": r["id"],
                        "textbook_id": meta.get("textbook_id"),
                        "textbook_volume": r["volume_title"] or meta.get("textbook_volume") or "UNKNOWN",
                        "subject": r["subject_name"],
                        "standard": r["standard_grade"],
                        "chapter_id": r["chapter_id"],
                        "chapter_title": r["chapter_title"],
                        "topic_id": r["topic_id"],
                        "topic_title": r["topic_title"],
                        "source_page": r["source_page"],
                        "classification_status": meta.get("classification_status"),
                        "section_role": meta.get("section_role"),
                        "content": r["content_text"] or "",
                    },
                })
            tok_path = os.path.join(self.model_dir, "tokenizer.json")
            tok = Tokenizer.from_file(tok_path)
            chunk_objs = chunk_corpus_records(records, tok, self.chunk_config)
            chunk_dicts = [{"chunk_id": c.chunk_id, "text": c.text, "metadata": {**c.metadata, "content": c.text}} for c in chunk_objs]
            self._records = records
            self._bm25_rec = BM25Okapi([_tokenize(r["content_text"]) for r in records])
            self._chunks = chunk_dicts
            self._bm25_chk = BM25Okapi([_tokenize(c["text"]) for c in chunk_dicts])

    def _ensure_dense(self, variant: str) -> Tuple[OnnxMiniLMEmbeddingModel, Any]:
        with self._lock:
            if variant in self._dense_cache:
                return self._dense_cache[variant]
            rel_onnx = "onnx/model.onnx" if variant == "fp32" else "onnx/model_quint8_avx2.onnx"
            bundle_dir = self.fp32_bundle_dir if variant == "fp32" else self.int8_bundle_dir
            model = OnnxMiniLMEmbeddingModel(
                model_dir=self.model_dir,
                onnx_relative_path=rel_onnx,
                max_length=self.chunk_config.window_tokens,
                batch_size=4,
                intra_op_num_threads=6,
                inter_op_num_threads=1,
            )
            art_meta = model.get_artifact_metadata()
            chunk_cfg_dict = {
                "window_tokens": self.chunk_config.window_tokens,
                "overlap_tokens": self.chunk_config.overlap_tokens,
                "special_tokens_reserved": self.chunk_config.special_tokens_reserved,
            }
            store = load_faiss_bundle_verified(
                bundle_dir=bundle_dir,
                expected_corpus_fingerprint=self.corpus_fingerprint,
                expected_model_sha256=art_meta["model_sha256"],
                expected_tokenizer_sha256=art_meta["tokenizer_sha256"],
                expected_chunking_config=chunk_cfg_dict,
            )
            self._dense_cache[variant] = (model, store)
            return model, store

    def _matches_scope(self, meta: Dict[str, Any], filters: Optional[Dict[str, Any]]) -> bool:
        if not ContentEligibilityPolicy.is_candidate_explanation_eligible(meta):
            return False
        if not filters:
            return True
        for k, v in filters.items():
            if v is None:
                continue
            mv = meta.get(k)
            if isinstance(v, str) and isinstance(mv, str):
                if mv.strip().lower() != v.strip().lower():
                    return False
            elif mv != v:
                return False
        return True

    def _search_bm25_record(self, query: str, top_k: int, filters: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        assert self._records is not None and self._bm25_rec is not None
        scores = self._bm25_rec.get_scores(_tokenize(query))
        out: List[Dict[str, Any]] = []
        for idx in np.argsort(-scores):
            rec = self._records[int(idx)]
            if not self._matches_scope(rec["metadata"], filters):
                continue
            out.append({
                "chunk_id": rec["parent_chunk_id"],
                "score": float(scores[int(idx)]),
                "metadata": rec["metadata"],
                "retrieval_method": "lexical",
            })
            if len(out) >= top_k:
                break
        return out

    def _search_bm25_chunk(self, query: str, fetch_k: int, filters: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        assert self._chunks is not None and self._bm25_chk is not None
        scores = self._bm25_chk.get_scores(_tokenize(query))
        out: List[Dict[str, Any]] = []
        for idx in np.argsort(-scores):
            chk = self._chunks[int(idx)]
            if not self._matches_scope(chk["metadata"], filters):
                continue
            out.append({
                "chunk_id": chk["chunk_id"],
                "score": float(scores[int(idx)]),
                "metadata": chk["metadata"],
                "retrieval_method": "lexical",
            })
            if len(out) >= fetch_k:
                break
        return out

    def search(
        self,
        query: str,
        *,
        mode: str = DEFAULT_RETRIEVAL_MODE,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        allow_fallback: bool = True,
    ) -> RetrievalResponse:
        if mode not in VALID_RETRIEVAL_MODES:
            raise ValueError(f"Unsupported retrieval mode: {mode}")
        self._ensure_lexical()
        is_exp = mode in EXPERIMENTAL_MODES

        if mode == "bm25_record":
            return RetrievalResponse(mode, mode, False, False, None, self._search_bm25_record(query, top_k, filters))

        if mode == "bm25_chunk":
            raw = self._search_bm25_chunk(query, max(top_k * 8, 40), filters)
            return RetrievalResponse(mode, mode, False, False, None, aggregate_chunks_to_parents(raw, top_k=top_k))

        variant = "fp32" if mode.endswith("fp32") else "int8"
        try:
            model, store = self._ensure_dense(variant)
            qv = model.embed_query(query)
            dn_raw = store.search(qv, top_k=max(top_k * 8, 40), filters=filters)
            dn_raw = [r for r in dn_raw if self._matches_scope(r.get("metadata", {}), filters)]
            for r in dn_raw:
                if "content" not in r["metadata"] and self._chunks is not None:
                    cid = r["chunk_id"]
                    match = next((c for c in self._chunks if c["chunk_id"] == cid), None)
                    if match:
                        r["metadata"]["content"] = match["text"]
            if mode.startswith("dense_"):
                return RetrievalResponse(mode, mode, True, False, None, aggregate_chunks_to_parents(dn_raw, top_k=top_k))
            bm_raw = self._search_bm25_chunk(query, max(top_k * 8, 40), filters)
            fused = reciprocal_rank_fusion([bm_raw, dn_raw], k=60)
            return RetrievalResponse(mode, mode, True, False, None, aggregate_chunks_to_parents(fused, top_k=top_k))
        except Exception as exc:
            if not allow_fallback:
                raise
            raw = self._search_bm25_chunk(query, max(top_k * 8, 40), filters)
            return RetrievalResponse(
                mode_requested=mode,
                mode_used="bm25_chunk",
                experimental=is_exp,
                fallback_triggered=True,
                fallback_reason=f"{type(exc).__name__}: {exc}",
                results=aggregate_chunks_to_parents(raw, top_k=top_k),
            )
