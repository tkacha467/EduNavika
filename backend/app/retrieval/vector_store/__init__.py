from .base import VectorStore
from .faiss_store import FAISSStore
from .numpy_store import NumpyVectorStore
from .pgvector_store import PGVectorStore


def get_vector_store(
    dimension: int,
    backend: str = "auto",
    use_cosine_similarity: bool = True,
) -> VectorStore:
    """Select vector store backend; 'auto' prefers FAISS and falls back to NumpyVectorStore."""
    mode = (backend or "auto").lower()
    if mode == "numpy":
        return NumpyVectorStore(dimension=dimension, use_cosine_similarity=use_cosine_similarity)
    if mode == "faiss":
        return FAISSStore(dimension=dimension, use_cosine_similarity=use_cosine_similarity)
    if mode == "auto":
        try:
            return FAISSStore(dimension=dimension, use_cosine_similarity=use_cosine_similarity)
        except RuntimeError:
            return NumpyVectorStore(dimension=dimension, use_cosine_similarity=use_cosine_similarity)
    raise ValueError(f"Unsupported vector store backend: {backend}")


__all__ = ["VectorStore", "FAISSStore", "NumpyVectorStore", "PGVectorStore", "get_vector_store"]
