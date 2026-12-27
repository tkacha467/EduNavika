import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set

ACTIVE_STANDARDS = {11, 12}
ACTIVE_SUBJECTS = {"physics", "chemistry", "mathematics", "biology"}
_STOPWORDS = {
    "what", "does", "is", "are", "the", "a", "an", "of", "in", "on", "to", "for",
    "and", "or", "how", "why", "when", "where", "which", "explain", "state", "define",
}


def _content_tokens(text: str) -> Set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 2 and t not in _STOPWORDS}


@dataclass
class RAGEvidenceDecision:
    sufficient: bool
    reason: str
    eligible_hits: List[Dict[str, Any]] = field(default_factory=list)
    supplied_chunk_ids: List[str] = field(default_factory=list)
    abstention_message: Optional[str] = None


@dataclass
class CitationValidationResult:
    valid: bool
    cited_ids: List[str] = field(default_factory=list)
    rejected_citations: List[str] = field(default_factory=list)
    safe_response: str = ""
    reason: str = "OK"


class RAGEvidenceGate:
    """Deterministic pre-LLM evidence sufficiency and scope gate."""

    def __init__(
        self,
        bm25_min_score: float = 0.5,
        dense_min_score: float = 0.25,
        min_lexical_overlap: int = 1,
    ):
        self.bm25_min_score = bm25_min_score
        self.dense_min_score = dense_min_score
        self.min_lexical_overlap = min_lexical_overlap

    def evaluate(
        self,
        query: str,
        hits: List[Dict[str, Any]],
        requested_standard: Optional[int] = None,
        requested_subject: Optional[str] = None,
    ) -> RAGEvidenceDecision:
        if requested_standard is not None and requested_standard not in ACTIVE_STANDARDS:
            return RAGEvidenceDecision(
                sufficient=False,
                reason=f"RETIRED_OR_UNSUPPORTED_STANDARD:{requested_standard}",
                abstention_message="INSUFFICIENT_CONTEXT",
            )
        if requested_subject is not None and requested_subject.strip().lower() not in ACTIVE_SUBJECTS:
            return RAGEvidenceDecision(
                sufficient=False,
                reason=f"UNSUPPORTED_SUBJECT:{requested_subject}",
                abstention_message="INSUFFICIENT_CONTEXT",
            )

        q_tokens = _content_tokens(query)
        if not q_tokens:
            return RAGEvidenceDecision(
                sufficient=False,
                reason="EMPTY_OR_AMBIGUOUS_QUERY",
                abstention_message="INSUFFICIENT_CONTEXT",
            )

        eligible: List[Dict[str, Any]] = []
        for h in hits or []:
            meta = h.get("metadata", {}) or {}
            std = meta.get("standard")
            subj = (meta.get("subject") or "").strip().lower()
            if std is not None and std not in ACTIVE_STANDARDS:
                continue
            if requested_standard is not None and std != requested_standard:
                continue
            if requested_subject is not None and subj != requested_subject.strip().lower():
                continue
            if meta.get("quarantine_status") in ("QUARANTINED", "FAILED") or meta.get("publish_permission") == "FORBIDDEN":
                continue

            content = meta.get("content") or meta.get("text") or ""
            overlap = len(q_tokens & _content_tokens(content))
            method = (h.get("retrieval_method") or "hybrid").lower()
            score = float(h.get("score") or 0.0)

            if method == "lexical" and score < self.bm25_min_score:
                continue
            if method == "dense" and score < self.dense_min_score:
                continue
            # Never rely on raw RRF rank alone: require meaningful lexical token overlap
            if overlap < self.min_lexical_overlap:
                continue

            cid = h.get("chunk_id") or meta.get("chunk_id")
            if not cid or cid == "chunk_id":
                continue
            eligible.append(h)

        if not eligible:
            return RAGEvidenceDecision(
                sufficient=False,
                reason="NO_SUFFICIENT_SCOPED_EVIDENCE",
                abstention_message="INSUFFICIENT_CONTEXT",
            )

        return RAGEvidenceDecision(
            sufficient=True,
            reason="SUFFICIENT_EVIDENCE",
            eligible_hits=eligible,
            supplied_chunk_ids=[str(h.get("chunk_id") or h.get("metadata", {}).get("chunk_id")) for h in eligible],
        )


class CitationIntegrityValidator:
    """Validates LLM output citations strictly against supplied chunk IDs."""

    _TAG_RE = re.compile(r"\[([A-Za-z0-9_.:-]+)\]")

    @classmethod
    def validate(cls, response_text: str, supplied_chunk_ids: Iterable[str]) -> CitationValidationResult:
        allowed = set(str(x) for x in supplied_chunk_ids if x and str(x) != "chunk_id")
        raw_tags = cls._TAG_RE.findall(response_text or "")
        if not raw_tags:
            return CitationValidationResult(
                valid=False,
                cited_ids=[],
                rejected_citations=[],
                safe_response="INSUFFICIENT_CONTEXT",
                reason="MISSING_CITATIONS",
            )

        rejected = [t for t in raw_tags if t == "chunk_id" or t not in allowed]
        if rejected:
            return CitationValidationResult(
                valid=False,
                cited_ids=raw_tags,
                rejected_citations=rejected,
                safe_response="INSUFFICIENT_CONTEXT",
                reason=f"INVALID_OR_PLACEHOLDER_CITATIONS:{','.join(rejected)}",
            )

        return CitationValidationResult(
            valid=True,
            cited_ids=raw_tags,
            rejected_citations=[],
            safe_response=response_text,
            reason="OK",
        )
