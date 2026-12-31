from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from backend.app.ingestion.content_eligibility import (
    ContentEligibilityPolicy,
    ContentUsagePurpose,
)
from backend.app.retrieval.hybrid import HybridRetriever  # noqa: F401

class RetrievalResult(BaseModel):
    chunk_id: str
    score: float
    rank: int
    content: str
    standard: Optional[int] = None
    subject: Optional[str] = None
    chapter: Optional[str] = None
    topic: Optional[str] = None
    source_document: Optional[str] = None
    source_page: Optional[int] = None
    source_reference: Optional[str] = None
    section_role: Optional[str] = None
    classification_status: Optional[str] = None
    content_metadata: Optional[Any] = None
    retrieval_method: str

class RetrievalService:
    def __init__(self, retriever: Any):
        """
        Initialize with a retriever (e.g., HybridRetriever).
        """
        self.retriever = retriever

    def retrieve(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
        purpose: Optional[ContentUsagePurpose] = None,
        reviewer_authorized: bool = False,
        enforce_explanation_eligibility: bool = False,
    ) -> List[RetrievalResult]:
        """
        Retrieve relevant chunks based on a query, optional filters, optional
        purpose-specific ContentEligibilityPolicy enforcement, and optional
        Stage 1.7.6/1.7.8 section-role explanation eligibility enforcement.
        """
        fetch_k = top_k * 3 if (purpose is not None or enforce_explanation_eligibility) else top_k
        if enforce_explanation_eligibility:
            raw_results = self.retriever.search(
                query,
                top_k=fetch_k,
                filters=filters,
                enforce_explanation_eligibility=True,
            )
        else:
            raw_results = self.retriever.search(query, top_k=fetch_k, filters=filters)

        results = []
        for res in raw_results:
            meta = res.get("metadata", {})
            if purpose is not None and not ContentEligibilityPolicy.is_metadata_eligible(
                meta, purpose, reviewer_authorized=reviewer_authorized
            ):
                continue
            # Final defensive gate before results leave RetrievalService
            if enforce_explanation_eligibility and not ContentEligibilityPolicy.is_candidate_explanation_eligible(meta):
                continue

            result = RetrievalResult(
                chunk_id=res.get("chunk_id") or meta.get("region_id") or f"doc_{len(results)}",
                score=res["score"],
                rank=len(results) + 1,
                content=meta.get("content", ""),
                standard=meta.get("standard"),
                subject=meta.get("subject"),
                chapter=meta.get("chapter"),
                topic=meta.get("topic"),
                source_document=meta.get("source_document"),
                source_page=meta.get("source_page"),
                source_reference=meta.get("source_reference"),
                section_role=meta.get("section_role"),
                classification_status=meta.get("classification_status"),
                content_metadata=meta.get("content_metadata"),
                retrieval_method=res.get("retrieval_method", "hybrid"),
            )
            results.append(result)
            if len(results) >= top_k:
                break

        return results

    def retrieve_textbook_explanations(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[RetrievalResult]:
        """Dedicated textbook explanation retrieval with eligibility ALWAYS enforced."""
        return self.retrieve(
            query,
            filters=filters,
            top_k=top_k,
            purpose=ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL,
            enforce_explanation_eligibility=True,
        )
