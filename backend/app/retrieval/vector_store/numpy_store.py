import json
import os
from typing import Any, Dict, List, Optional
import numpy as np
from backend.app.retrieval.vector_store.base import VectorStore


class NumpyVectorStore(VectorStore):
    """Pure-NumPy exact vector store fallback when FAISS native DLLs are unavailable."""

    def __init__(self, dimension: int, use_cosine_similarity: bool = True):
        if int(dimension) <= 0:
            raise ValueError("dimension must be positive")
        self.dimension = int(dimension)
        self.use_cosine_similarity = use_cosine_similarity
        self._vectors: Optional[np.ndarray] = None
        self.metadata: List[Dict[str, Any]] = []

    def add(self, embeddings: np.ndarray, metadata: List[Dict[str, Any]]) -> None:
        arr = np.asarray(embeddings, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.ndim != 2 or arr.shape[1] != self.dimension:
            raise ValueError(f"Expected shape (N, {self.dimension}), got {arr.shape}")
        if not np.all(np.isfinite(arr)):
            raise ValueError("Embeddings contain non-finite (NaN/Inf) values")
        if len(arr) != len(metadata):
            raise ValueError("Number of embeddings must match number of metadata items")
        if self._vectors is None:
            self._vectors = arr.copy()
        else:
            self._vectors = np.vstack([self._vectors, arr])
        self.metadata.extend(metadata)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        if top_k <= 0 or self._vectors is None or len(self.metadata) == 0:
            return []

        q = np.asarray(query_embedding, dtype=np.float32)
        if q.ndim == 2:
            q = q[0]
        if q.shape != (self.dimension,):
            raise ValueError(f"Expected query shape ({self.dimension},), got {q.shape}")
        if not np.all(np.isfinite(q)):
            raise ValueError("Query embedding contains non-finite (NaN/Inf) values")

        if self.use_cosine_similarity:
            q_norm = float(np.linalg.norm(q))
            if q_norm == 0.0:
                scores = np.zeros(len(self.metadata), dtype=np.float32)
            else:
                q_unit = q / q_norm
                v_norms = np.linalg.norm(self._vectors, axis=1, keepdims=True)
                v_unit = np.divide(
                    self._vectors,
                    np.maximum(v_norms, 1e-12),
                    out=np.zeros_like(self._vectors),
                    where=v_norms > 0,
                )
                scores = v_unit @ q_unit
            order = np.argsort(-scores, kind="stable")
        else:
            dists = np.linalg.norm(self._vectors - q, axis=1)
            scores = 1.0 / (1.0 + dists)
            order = np.argsort(dists, kind="stable")

        results: List[Dict[str, Any]] = []
        for idx in order:
            meta = self.metadata[int(idx)]
            if filters and any(meta.get(k) != v for k, v in filters.items()):
                continue
            results.append(
                {
                    "chunk_id": meta.get("chunk_id"),
                    "score": float(scores[int(idx)]),
                    "metadata": meta,
                    "retrieval_method": "dense",
                }
            )
            if len(results) >= top_k:
                break
        return results

    def save(self, path: str) -> None:
        os.makedirs(path, exist_ok=True)
        vectors = self._vectors if self._vectors is not None else np.empty((0, self.dimension), dtype=np.float32)
        np.save(os.path.join(path, "vectors.npy"), vectors, allow_pickle=False)
        with open(os.path.join(path, "metadata.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "dimension": self.dimension,
                    "use_cosine_similarity": self.use_cosine_similarity,
                    "metadata": self.metadata,
                },
                f,
            )

    def load(self, path: str) -> None:
        vectors = np.load(os.path.join(path, "vectors.npy"), allow_pickle=False)
        with open(os.path.join(path, "metadata.json"), "r", encoding="utf-8") as f:
            payload = json.load(f)
        dim = int(payload["dimension"])
        meta = list(payload.get("metadata", []))
        if vectors.ndim != 2 or vectors.shape[1] != dim or len(vectors) != len(meta):
            raise ValueError("Corrupt or mismatched NumpyVectorStore index artifacts")
        if not np.all(np.isfinite(vectors)):
            raise ValueError("Loaded vectors contain non-finite values")
        self.dimension = dim
        self.use_cosine_similarity = bool(payload.get("use_cosine_similarity", True))
        self.metadata = meta
        self._vectors = vectors.astype(np.float32) if len(vectors) > 0 else None
