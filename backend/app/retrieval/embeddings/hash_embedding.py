import hashlib
import re
from typing import List
import numpy as np
from backend.app.retrieval.embeddings.base import EmbeddingModel


class LocalHashEmbeddingModel(EmbeddingModel):
    """Deterministic CPU-only feature-hashing embedding fallback (zero external DLLs)."""

    def __init__(self, model_name: str = "local-hash-384", dimension: int = 384, normalize_embeddings: bool = True):
        self.model_name = model_name
        self._dimension = int(dimension)
        self.normalize_embeddings = normalize_embeddings

    @property
    def dimension(self) -> int:
        return self._dimension

    def _embed_one(self, text: str) -> np.ndarray:
        vec = np.zeros(self._dimension, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
        for tok in tokens:
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, "little")
            idx = val % self._dimension
            sign = 1.0 if ((val >> 63) & 1) == 0 else -1.0
            vec[idx] += sign
        if self.normalize_embeddings:
            norm = float(np.linalg.norm(vec))
            if norm > 0.0:
                vec /= norm
        return vec

    def embed_query(self, query: str) -> np.ndarray:
        return self._embed_one(query)

    def embed_documents(self, documents: List[str]) -> np.ndarray:
        if not documents:
            return np.empty((0, self._dimension), dtype=np.float32)
        return np.vstack([self._embed_one(doc) for doc in documents]).astype(np.float32)
