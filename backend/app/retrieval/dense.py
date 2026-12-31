from typing import List, Dict, Any, Optional
from backend.app.retrieval.embeddings.base import EmbeddingModel
from backend.app.retrieval.vector_store.base import VectorStore

class DenseRetriever:
    def __init__(self, embedding_model: EmbeddingModel, vector_store: VectorStore):
        self.embedding_model = embedding_model
        self.vector_store = vector_store

    def add(self, texts: List[str], metadata: List[Dict[str, Any]]) -> None:
        if len(texts) != len(metadata):
            raise ValueError("Number of texts must match number of metadata items")
            
        embeddings = self.embedding_model.embed_documents(texts)
        self.vector_store.add(embeddings, metadata)

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        enforce_explanation_eligibility: bool = False,
    ) -> List[Dict[str, Any]]:
        query_embedding = self.embedding_model.embed_query(query)
        fetch_k = max(top_k * 3, 20) if enforce_explanation_eligibility else top_k
        results = self.vector_store.search(query_embedding, fetch_k, filters)
        if enforce_explanation_eligibility:
            from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy

            results = [
                r
                for r in results
                if ContentEligibilityPolicy.is_candidate_explanation_eligible(r.get("metadata", {}))
            ]
        return results[:top_k]
