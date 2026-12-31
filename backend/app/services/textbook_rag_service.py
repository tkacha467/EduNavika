"""
EI-2: Textbook-Aware Structure Chunking, Dual-Policy BM25 Retrieval,
Provenance Citations & Grounded DRAFT-Only MCQ Generation.

Reuses existing:
- backend.app.retrieval.lexical.bm25.BM25Retriever
- backend.app.services.curriculum_promotion_service.CurriculumPromotionService
- backend.app.services.question_quality_service.QuestionQualityValidator
- backend.app.services.learning_copilot_service.LearningCopilotService._build_ollama_runner
- SymPy (optional quantitative expression verification)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import os
import re
import threading
from typing import Any, Callable, Dict, List, Optional, Sequence
import uuid

from sqlalchemy.orm import Session

from backend.app.domain.enums import QuestionDifficulty, QuestionStatus
from backend.app.ingestion.content_eligibility import ContentEligibilityPolicy
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent
from backend.app.retrieval.lexical.bm25 import BM25Retriever
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService
from backend.app.services.learning_copilot_service import _INFERENCE_SEMAPHORE
from backend.app.services.question_quality_service import QuestionQualityValidator

OFFLINE_MCQ_DEFAULT_NUM_PREDICT = 512
OFFLINE_MCQ_DEFAULT_NUM_CTX = 2048
OFFLINE_MCQ_DEFAULT_TIMEOUT_SECONDS = 120.0
OFFLINE_MCQ_MAX_RETRIES = 1

MCQ_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "question_text": {"type": "string"},
        "option_a": {"type": "string"},
        "option_b": {"type": "string"},
        "option_c": {"type": "string"},
        "option_d": {"type": "string"},
        "correct_option": {"type": "string", "enum": ["A", "B", "C", "D"]},
        "explanation": {"type": "string"},
        "concept_title": {"type": "string"},
        "math_check_expression": {"type": ["string", "null"]},
    },
    "required": [
        "question_text",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "correct_option",
        "explanation",
        "concept_title",
    ],
}


def build_offline_mcq_ollama_runner(
    *,
    ollama_url: Optional[str] = None,
    model_name: Optional[str] = None,
    num_predict: Optional[int] = None,
    num_ctx: Optional[int] = None,
    timeout_seconds: Optional[float] = None,
) -> Callable[[str, str, int, threading.Event], str]:
    """
    Dedicated offline DRAFT MCQ Ollama runner separate from interactive Learning Copilot limits.
    Reuses the shared single-concurrency inference semaphore and enforces loopback-only URL,
    structured JSON schema output, and strict truncation rejection.
    """
    import urllib.request
    from urllib.parse import urlparse

    base_url = (ollama_url or os.getenv("EDUNAVIKA_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
    parsed = urlparse(base_url)
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("NON_LOCAL_OLLAMA_URL_BLOCKED")

    eff_model = model_name or os.getenv("EDUNAVIKA_OLLAMA_MODEL", "gemma3:4b")
    eff_predict = int(num_predict if num_predict is not None else os.getenv("EDUNAVIKA_MCQ_OLLAMA_NUM_PREDICT", str(OFFLINE_MCQ_DEFAULT_NUM_PREDICT)))
    eff_ctx = int(num_ctx if num_ctx is not None else os.getenv("EDUNAVIKA_MCQ_OLLAMA_NUM_CTX", str(OFFLINE_MCQ_DEFAULT_NUM_CTX)))
    eff_timeout = float(timeout_seconds if timeout_seconds is not None else os.getenv("EDUNAVIKA_MCQ_OLLAMA_TIMEOUT_SECONDS", str(OFFLINE_MCQ_DEFAULT_TIMEOUT_SECONDS)))

    def _run(sys_prompt: str, user_prompt: str, max_tok: int, _cancel: threading.Event) -> str:
        acquired = _INFERENCE_SEMAPHORE.acquire(blocking=False)
        if not acquired:
            raise RuntimeError("LOCAL_LLM_BUSY")
        try:
            body = json.dumps(
                {
                    "model": eff_model,
                    "stream": False,
                    "format": MCQ_JSON_SCHEMA,
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "options": {
                        "num_ctx": eff_ctx,
                        "num_predict": min(max(max_tok, eff_predict), eff_predict),
                        "temperature": 0.2,
                    },
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{base_url}/api/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=eff_timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if str(data.get("done_reason") or "").lower() == "length":
                raise ValueError("INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT")
            return str((data.get("message") or {}).get("content") or "")
        finally:
            _INFERENCE_SEMAPHORE.release()

    return _run

CLEAN_STATUSES = frozenset(
    {
        "EXTRACTED_NO_CORRUPTION_DETECTED",
        "VERIFIED",
        "AUTOMATICALLY_VALIDATED",
        "HUMAN_APPROVED",
    }
)
QUARANTINED_OR_UNSAFE_STATUSES = frozenset(
    {
        "BLANK",
        "NEEDS_OCR",
        "NEEDS_MATH_REVIEW",
        "QUARANTINED_MATH_REGIONS",
        "MATH_RECOVERED_UNVERIFIED",
        "QUARANTINED",
        "FAILED",
    }
)
_CORRUPTION_RE = re.compile(r"[\ufffd\ue000-\uf8ff]")
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")

DIFFICULTY_LEVELS: Dict[str, Dict[str, str]] = {
    "FOUNDATION": {
        "description": "Conceptual recall: direct definition, principle, or stated fact grounded in the passage.",
        "orm_difficulty": QuestionDifficulty.EASY.value,
    },
    "DEVELOPING": {
        "description": "Conceptual application: apply a concept from the passage to a simple concrete scenario.",
        "orm_difficulty": QuestionDifficulty.MEDIUM.value,
    },
    "PROFICIENT": {
        "description": "Analytical or numerical reasoning: derive or calculate using relationships stated in the passage.",
        "orm_difficulty": QuestionDifficulty.HARD.value,
    },
    "ADVANCED": {
        "description": "Multi-concept reasoning: connect multiple ideas or evaluate edge cases grounded in the passage.",
        "orm_difficulty": QuestionDifficulty.HARD.value,
    },
}

_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
        "have", "has", "had", "not", "but", "what", "which", "who", "when", "where",
        "why", "how", "into", "than", "then", "its", "their", "there", "also", "only",
        "more", "most", "such", "does", "did", "can", "will", "would", "should",
        "according", "passage", "following", "statement", "statements", "true", "false",
    }
)
_FRONT_MATTER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("NATIONAL_PLEDGE", re.compile(r"(?i)india is my country|rich and varied heritage|national pledge|all indians are my brothers")),
    ("COPYRIGHT_OR_ISBN", re.compile(r"(?i)all rights reserved|isbn\s*[-:]?\s*\d|first edition|reprint\s+\d{4}|published by")),
    ("PREFACE_OR_FOREWORD", re.compile(r"(?i)\b(foreword|preface|acknowledgements?|textbook development committee)\b")),
    ("TABLE_OF_CONTENTS", re.compile(r"(?i)\btable of contents\b|\.{5,}")),
)
_EXERCISE_ONLY_RE = re.compile(r"(?i)^\s*(?:exercises?|review questions?|answer the following|fill in the blanks?)\b")
_AMBIGUOUS_OPT_RE = re.compile(r"(?i)^\s*(?:all of the above|none of the above|both [a-d] and [a-d]|a and b only|none of these|all of these)\s*\.?\s*$")
_UNSAFE_SYMPY_RE = re.compile(r"(?i)__|import|eval|exec|open\s*\(|os\.|sys\.|subprocess|lambda")
_UNSUPPORTED_CLAIM_RE = re.compile(r"(?i)cannot be determined from|not mentioned in the passage|outside the provided passage")


def _content_tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall((text or "").lower()) if len(t) > 2 and t not in _STOPWORDS}


def is_academically_eligible_chunk(
    chunk: "TextbookChunk",
    *,
    require_topic_mapping: bool = True,
) -> tuple[bool, str]:
    """
    Fail-closed academic eligibility filter excluding front matter, boilerplate,
    uncontextualized exercises, unmapped chapters/topics, and corrupted passages.
    """
    clean_ok, clean_reason = is_passage_technically_clean(chunk.text, chunk.verification_status)
    if not clean_ok:
        return False, clean_reason
    if not chunk.chapter_id:
        return False, "UNMAPPED_CHAPTER"
    if require_topic_mapping and not chunk.topic_id:
        return False, "UNMAPPED_TOPIC"

    body = (chunk.text or "").strip()
    for label, pat in _FRONT_MATTER_PATTERNS:
        if pat.search(body):
            return False, f"EXCLUDED_FRONT_MATTER:{label}"
    if _EXERCISE_ONLY_RE.search(body) and len(body) < 350:
        return False, "EXCLUDED_UNCONTEXTUALIZED_EXERCISE"
    if len(re.findall(r"(?m)^\s*\d+\.\s+", body)) >= 3 and len(_content_tokens(body)) < 40:
        return False, "EXCLUDED_UNCONTEXTUALIZED_EXERCISE"
    return True, "OK"


def _sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _normalize_stem(text: str) -> str:
    return _WS_RE.sub(" ", (text or "").strip().lower())


def is_passage_technically_clean(text: str, verification_status: str) -> tuple[bool, str]:
    status_up = (verification_status or "").strip().upper()
    if status_up in QUARANTINED_OR_UNSAFE_STATUSES:
        return False, f"BLOCKED_STATUS:{status_up}"
    if status_up not in CLEAN_STATUSES:
        return False, f"UNVERIFIED_STATUS:{status_up or 'MISSING'}"
    body = (text or "").strip()
    if len(body) < 20:
        return False, "TOO_SHORT_OR_EMPTY"
    if _CORRUPTION_RE.search(body):
        return False, "CORRUPTED_GLYPH_DETECTED"
    return True, "OK"


@dataclass
class TextbookChunk:
    chunk_id: str
    text: str
    standard_grade: Optional[int] = None
    subject_code: Optional[str] = None
    chapter_id: Optional[str] = None
    chapter_title: Optional[str] = None
    topic_id: Optional[str] = None
    topic_title: Optional[str] = None
    language: str = "en"
    textbook_id: Optional[str] = None
    volume_part: Optional[str] = None
    textbook_title: Optional[str] = None
    edition: Optional[str] = None
    pdf_page_number: Optional[int] = None
    printed_page_number: Optional[str] = None
    source_fingerprint: str = ""
    source_content_id: Optional[str] = None
    verification_status: str = "UNKNOWN"
    has_diagrams: bool = False
    has_math_regions: bool = False
    student_approved: bool = False
    content_metadata: Optional[Any] = None
    extra_metadata: Dict[str, Any] = field(default_factory=dict)

    def to_citation(self) -> Dict[str, Any]:
        """Exact provenance citation; missing fields remain None (never fabricated)."""
        citation: Dict[str, Any] = {
            "chunk_id": self.chunk_id,
            "source_content_id": self.source_content_id,
            "textbook_id": self.textbook_id,
            "volume_part": self.volume_part,
            "textbook_title": self.textbook_title,
            "edition": self.edition,
            "standard_grade": self.standard_grade,
            "subject_code": self.subject_code,
            "chapter_id": self.chapter_id,
            "chapter_title": self.chapter_title,
            "topic_id": self.topic_id,
            "topic_title": self.topic_title,
            "language": self.language,
            "pdf_page_number": self.pdf_page_number,
            "printed_page_number": self.printed_page_number,
            "source_fingerprint": self.source_fingerprint,
            "verification_status": self.verification_status,
            "has_diagrams": self.has_diagrams,
            "has_math_regions": self.has_math_regions,
        }
        # Propagate source provenance fields if present in extra_metadata
        for k in ("source_document", "source_page", "source_reference"):
            if k in self.extra_metadata:
                citation[k] = self.extra_metadata[k]
        # Preserve original content_metadata and expose section-role keys safely (never fabricated)
        if self.content_metadata is not None:
            citation["content_metadata"] = self.content_metadata
            parsed: Optional[Dict[str, Any]] = None
            if isinstance(self.content_metadata, dict):
                parsed = self.content_metadata
            elif isinstance(self.content_metadata, str):
                try:
                    raw = json.loads(self.content_metadata)
                    if isinstance(raw, dict):
                        parsed = raw
                except (ValueError, TypeError):
                    parsed = None
            if parsed is not None:
                for k in (
                    "section_role",
                    "classification_status",
                    "classification_method",
                    "classification_evidence",
                    "classification_stage",
                ):
                    if k in parsed:
                        citation[k] = parsed[k]
        return citation


def chunk_textbook_passage(
    *,
    text: str,
    max_chars: int = 1200,
    standard_grade: Optional[int] = None,
    subject_code: Optional[str] = None,
    chapter_id: Optional[str] = None,
    chapter_title: Optional[str] = None,
    topic_id: Optional[str] = None,
    topic_title: Optional[str] = None,
    language: str = "en",
    textbook_id: Optional[str] = None,
    volume_part: Optional[str] = None,
    textbook_title: Optional[str] = None,
    edition: Optional[str] = None,
    pdf_page_number: Optional[int] = None,
    printed_page_number: Optional[str] = None,
    source_content_id: Optional[str] = None,
    verification_status: str = "UNVERIFIED",
    has_diagrams: bool = False,
    has_math_regions: bool = False,
    student_approved: bool = False,
    content_metadata: Optional[Any] = None,
    extra_metadata: Optional[Dict[str, Any]] = None,
) -> List[TextbookChunk]:
    """
    Structure-aware chunker preserving paragraph/equation boundaries and source provenance.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    base_fp = _sha256_text(cleaned)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", cleaned) if p.strip()]
    if not paragraphs:
        paragraphs = [cleaned]

    chunks: List[str] = []
    cur: List[str] = []
    cur_len = 0
    for para in paragraphs:
        if cur and cur_len + len(para) + 2 > max_chars:
            chunks.append("\n\n".join(cur))
            cur = [para]
            cur_len = len(para)
        else:
            cur.append(para)
            cur_len += len(para) + 2
    if cur:
        chunks.append("\n\n".join(cur))

    result: List[TextbookChunk] = []
    for idx, body in enumerate(chunks):
        cid = f"{source_content_id or base_fp[:12]}-p{pdf_page_number or 0}-c{idx}"
        result.append(
            TextbookChunk(
                chunk_id=cid,
                text=body,
                standard_grade=standard_grade,
                subject_code=subject_code,
                chapter_id=chapter_id,
                chapter_title=chapter_title,
                topic_id=topic_id,
                topic_title=topic_title,
                language=language,
                textbook_id=textbook_id,
                volume_part=volume_part,
                textbook_title=textbook_title,
                edition=edition,
                pdf_page_number=pdf_page_number,
                printed_page_number=printed_page_number,
                source_fingerprint=_sha256_text(body),
                source_content_id=source_content_id,
                verification_status=verification_status,
                has_diagrams=has_diagrams,
                has_math_regions=has_math_regions,
                student_approved=student_approved,
                content_metadata=content_metadata,
                extra_metadata=dict(extra_metadata or {}),
            )
        )
    return result


class TextbookRAGService:
    """
    Dual-policy textbook-aware BM25 retrieval + grounded DRAFT-only MCQ generation.
    """

    def __init__(self, chunks: Sequence[TextbookChunk] = ()):
        self._all_chunks: List[TextbookChunk] = list(chunks)

    def add_chunks(self, chunks: Sequence[TextbookChunk]) -> None:
        self._all_chunks.extend(chunks)

    @classmethod
    def from_learning_contents(
        cls,
        db: Session,
        *,
        standard_grade: Optional[int] = None,
        subject_code: Optional[str] = None,
        chapter_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        language: str = "en",
    ) -> "TextbookRAGService":
        """Build index from runtime LearningContent rows preserving approval metadata."""
        from backend.app.domain.product_scope import SUPPORTED_GRADES, ProductScopePolicy
        from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic

        if standard_grade is not None and not ProductScopePolicy.is_supported_grade(standard_grade):
            return cls([])

        q = (
            db.query(LearningContent, Topic, Chapter, Subject, Standard)
            .join(Topic, Topic.id == LearningContent.topic_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .join(Standard, Standard.id == Subject.standard_id)
            .filter(Standard.grade_number.in_(list(SUPPORTED_GRADES)))
        )
        if standard_grade is not None:
            q = q.filter(Standard.grade_number == standard_grade)
        if subject_code is not None:
            q = q.filter(Subject.code == subject_code)
        if chapter_id is not None:
            q = q.filter(Chapter.id == chapter_id)
        if topic_id is not None:
            q = q.filter(Topic.id == topic_id)

        chunks: List[TextbookChunk] = []
        for lc, top, ch, subj, std in q.all():
            raw_meta = lc.content_metadata
            if isinstance(raw_meta, dict):
                meta = dict(raw_meta)
            elif isinstance(raw_meta, str):
                try:
                    parsed_meta = json.loads(raw_meta)
                    meta = dict(parsed_meta) if isinstance(parsed_meta, dict) else {}
                except (ValueError, TypeError):
                    meta = {}
            else:
                meta = {}
            approved = CurriculumPromotionService.is_learning_content_approved(lc)
            rev = dict(meta.get("academic_review") or {})
            v_status = (
                "HUMAN_APPROVED"
                if approved
                else str(meta.get("verification_status") or rev.get("status") or "UNVERIFIED")
            )
            chunks.extend(
                chunk_textbook_passage(
                    text=lc.content_text or "",
                    standard_grade=std.grade_number,
                    subject_code=subj.code,
                    chapter_id=ch.id,
                    chapter_title=ch.title,
                    topic_id=top.id,
                    topic_title=top.title,
                    language=str(meta.get("language") or language),
                    textbook_id=meta.get("textbook_id"),
                    volume_part=meta.get("volume_part"),
                    textbook_title=meta.get("textbook_title"),
                    edition=meta.get("edition"),
                    pdf_page_number=meta.get("pdf_page_number"),
                    printed_page_number=meta.get("printed_page_number"),
                    source_content_id=lc.id,
                    verification_status=v_status,
                    has_diagrams=bool(meta.get("has_diagrams", False)),
                    has_math_regions=bool(meta.get("has_math_regions", False)),
                    student_approved=approved,
                    content_metadata=raw_meta,
                    extra_metadata={
                        "source_document": getattr(lc, "source_document", None),
                        "source_page": getattr(lc, "source_page", None),
                        "source_reference": getattr(lc, "source_reference", None),
                    },
                )
            )
        return cls(chunks)

    def retrieve(
        self,
        *,
        query: str,
        policy: str = "STUDENT_LEARNING",
        top_k: int = 5,
        standard_grade: Optional[int] = None,
        subject_code: Optional[str] = None,
        chapter_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        language: Optional[str] = None,
        edition: Optional[str] = None,
        textbook_id: Optional[str] = None,
        volume_part: Optional[str] = None,
        textbook_title: Optional[str] = None,
        require_academic_eligibility: bool = True,
        require_topic_mapping: bool = True,
        enforce_section_role_eligibility: bool = False,
    ) -> Dict[str, Any]:
        """
        Strict metadata-filtered dual-policy retrieval.
        Policies:
        - STUDENT_LEARNING: HUMAN_APPROVED and student_learning=True only.
        - REVIEWER_DRAFTING: technically clean, academically eligible source passages only.
        """
        pol = (policy or "").strip().upper()
        if pol not in {"STUDENT_LEARNING", "REVIEWER_DRAFTING"}:
            raise ValueError(f"Unsupported retrieval policy: {policy}")

        eligible: List[TextbookChunk] = []
        excluded_reasons: Dict[str, int] = {}
        for c in self._all_chunks:
            if standard_grade is not None and c.standard_grade != standard_grade:
                continue
            if subject_code is not None and c.subject_code != subject_code:
                continue
            if chapter_id is not None and c.chapter_id != chapter_id:
                continue
            if topic_id is not None and c.topic_id != topic_id:
                continue
            if language is not None and c.language != language:
                continue
            if edition is not None and c.edition != edition:
                continue
            if textbook_title is not None and c.textbook_title != textbook_title:
                continue
            if textbook_id is not None and c.textbook_id != textbook_id:
                continue
            if volume_part is not None and c.volume_part != volume_part:
                continue

            if require_academic_eligibility:
                clean_ok, reason = is_academically_eligible_chunk(
                    c, require_topic_mapping=require_topic_mapping
                )
            else:
                clean_ok, reason = is_passage_technically_clean(c.text, c.verification_status)
            if not clean_ok:
                excluded_reasons[reason] = excluded_reasons.get(reason, 0) + 1
                continue
            if pol == "STUDENT_LEARNING" and not c.student_approved:
                excluded_reasons["NOT_HUMAN_APPROVED_FOR_STUDENT"] = (
                    excluded_reasons.get("NOT_HUMAN_APPROVED_FOR_STUDENT", 0) + 1
                )
                continue
            eligible.append(c)

        if not eligible:
            return {
                "status": "INSUFFICIENT_EVIDENCE",
                "policy": pol,
                "chunks": [],
                "citations": [],
                "excluded_reasons": excluded_reasons,
                "message": "No eligible verified textbook passages match the requested filters.",
            }

        texts = [c.text for c in eligible]
        metas = [{**c.to_citation(), "text": c.text} for c in eligible]
        retriever = BM25Retriever()
        retriever.add(texts, metas)
        hits = retriever.search(
            query,
            top_k=top_k,
            enforce_explanation_eligibility=enforce_section_role_eligibility,
        )

        # BM25Okapi IDF collapses to <= 0 on tiny scoped corpora (N <= 2); use deterministic overlap fallback
        if not hits and len(eligible) <= 3:
            q_toks = set(_TOKEN_RE.findall((query or "").lower()))
            scored: List[tuple[float, TextbookChunk]] = []
            for c in eligible:
                d_toks = set(_TOKEN_RE.findall(c.text.lower()))
                overlap = len(q_toks & d_toks)
                if overlap > 0:
                    scored.append((overlap / max(1, len(q_toks)), c))
            scored.sort(key=lambda x: x[0], reverse=True)
            for sc, c in scored[:top_k]:
                hits.append(
                    {
                        "chunk_id": c.chunk_id,
                        "score": float(sc),
                        "metadata": {**c.to_citation(), "text": c.text},
                        "retrieval_method": "scoped_token_overlap",
                    }
                )

        # Final defensive context validation before any hit becomes final RAG context
        if enforce_section_role_eligibility:
            hits = [
                h
                for h in hits
                if ContentEligibilityPolicy.is_candidate_explanation_eligible(h.get("metadata", {}))
            ]

        if not hits:
            return {
                "status": "INSUFFICIENT_EVIDENCE",
                "policy": pol,
                "chunks": [],
                "citations": [],
                "excluded_reasons": excluded_reasons,
                "message": "No matching evidence found in eligible textbook passages.",
            }

        citations = [
            {k: v for k, v in h["metadata"].items() if k != "text"}
            for h in hits
        ]
        return {
            "status": "EVIDENCE_FOUND",
            "policy": pol,
            "chunks": hits,
            "citations": citations,
            "excluded_reasons": excluded_reasons,
        }

    def retrieve_for_explanation(
        self,
        *,
        query: str,
        top_k: int = 5,
        standard_grade: Optional[int] = None,
        subject_code: Optional[str] = None,
        chapter_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        language: Optional[str] = None,
        edition: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dedicated student explanation retrieval enforcing section-role eligibility by default."""
        return self.retrieve(
            query=query,
            policy="STUDENT_LEARNING",
            top_k=top_k,
            standard_grade=standard_grade,
            subject_code=subject_code,
            chapter_id=chapter_id,
            topic_id=topic_id,
            language=language,
            edition=edition,
            require_academic_eligibility=True,
            require_topic_mapping=True,
            enforce_section_role_eligibility=True,
        )


def _verify_sympy_equation(expr: Optional[str]) -> Dict[str, Any]:
    if not expr or not str(expr).strip():
        return {"checked": False, "valid": None, "reason": "NO_EQUATION"}
    raw = str(expr).strip()
    if _UNSAFE_SYMPY_RE.search(raw):
        return {"checked": True, "valid": False, "reason": "UNSAFE_EXPRESSION_BLOCKED"}
    if "==" not in raw:
        return {"checked": False, "valid": None, "reason": "NOT_AN_EQUALITY"}
    try:
        import sympy as sp

        lhs_s, rhs_s = raw.split("==", 1)
        lhs = sp.sympify(lhs_s.strip())
        rhs = sp.sympify(rhs_s.strip())
        diff = sp.simplify(lhs - rhs)
        is_ok = diff == 0
        return {"checked": True, "valid": bool(is_ok), "reason": "EXACT_MATCH" if is_ok else f"NON_ZERO_DIFF:{diff}"}
    except Exception as exc:
        return {"checked": True, "valid": False, "reason": f"SYMPY_PARSE_ERROR:{type(exc).__name__}"}


def _parse_mcq_json(raw_output: str) -> Optional[Dict[str, Any]]:
    text = (raw_output or "").strip()
    if not text:
        return None
    m = _JSON_FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    try:
        parsed = json.loads(text)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def generate_grounded_draft_mcq(
    *,
    chunk: TextbookChunk,
    db: Optional[Session] = None,
    intended_difficulty: str = "DEVELOPING",
    require_topic_mapping: bool = True,
    llm_runner: Optional[Callable[[str, str, int, threading.Event], str]] = None,
    timeout_seconds: float = OFFLINE_MCQ_DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = OFFLINE_MCQ_MAX_RETRIES,
) -> Dict[str, Any]:
    """
    Generate ONE structured DRAFT-only MCQ strictly grounded in an academically eligible
    textbook chunk. Intended difficulty levels (FOUNDATION, DEVELOPING, PROFICIENT, ADVANCED)
    are NOT empirically calibrated difficulty.
    Allows at most one bounded retry on truncated/malformed JSON output.
    Never auto-approves or publishes generated content.
    """
    elig_ok, reason = is_academically_eligible_chunk(chunk, require_topic_mapping=require_topic_mapping)
    if not elig_ok:
        return {"status": "REJECTED_SOURCE", "errors": [reason], "citation": chunk.to_citation()}

    level_key = (intended_difficulty or "DEVELOPING").strip().upper()
    legacy_map = {"EASY": "FOUNDATION", "MEDIUM": "DEVELOPING", "HARD": "PROFICIENT"}
    level_key = legacy_map.get(level_key, level_key)
    if level_key not in DIFFICULTY_LEVELS:
        return {
            "status": "REJECTED_INVALID_DIFFICULTY",
            "errors": [f"UNKNOWN_DIFFICULTY_LEVEL:{level_key}"],
            "citation": chunk.to_citation(),
        }
    level_spec = DIFFICULTY_LEVELS[level_key]

    bounded_retries = max(0, min(OFFLINE_MCQ_MAX_RETRIES, int(max_retries)))
    eff_predict = int(os.getenv("EDUNAVIKA_MCQ_OLLAMA_NUM_PREDICT", str(OFFLINE_MCQ_DEFAULT_NUM_PREDICT)))
    eff_ctx = int(os.getenv("EDUNAVIKA_MCQ_OLLAMA_NUM_CTX", str(OFFLINE_MCQ_DEFAULT_NUM_CTX)))
    if llm_runner is None:
        llm_runner = build_offline_mcq_ollama_runner(
            num_predict=eff_predict,
            num_ctx=eff_ctx,
            timeout_seconds=timeout_seconds,
        )

    sys_prompt = (
        "You are an academic question drafter. Generate exactly ONE original multiple-choice question "
        "STRICTLY grounded in the provided textbook passage. Respond with ONLY valid JSON having keys: "
        "question_text, option_a, option_b, option_c, option_d, correct_option (A/B/C/D), "
        "explanation, concept_title, math_check_expression (optional 'lhs == rhs' or null). "
        "Keep explanation concise (2-3 sentences). Do not use 'All of the above' or 'None of the above'. "
        "All four options must be distinct. Do not invent facts outside the passage."
    )
    user_prompt = (
        f"Textbook: {chunk.textbook_title or 'Unknown'} | Edition: {chunk.edition or 'Unknown'} | "
        f"Standard: {chunk.standard_grade} | Subject: {chunk.subject_code} | "
        f"Chapter: {chunk.chapter_title or 'Unknown'} | Topic: {chunk.topic_title or 'Unknown'} | "
        f"Page: {chunk.pdf_page_number}\n"
        f"Intended Difficulty: {level_key} — {level_spec['description']}\n"
        f"Passage:\n{chunk.text}"
    )

    gen_cfg = {
        "num_predict": eff_predict,
        "num_ctx": eff_ctx,
        "structured_schema": True,
        "attempts": 0,
    }
    raw_response = ""
    parsed: Optional[Dict[str, Any]] = None
    last_error: Optional[str] = None
    for attempt in range(1, bounded_retries + 2):
        gen_cfg["attempts"] = attempt
        try:
            raw_response = llm_runner(sys_prompt, user_prompt, eff_predict, threading.Event())
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if "INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT" in last_error and attempt <= bounded_retries:
                continue
            return {
                "status": "MODEL_ERROR",
                "errors": [last_error],
                "generation_config": gen_cfg,
                "citation": chunk.to_citation(),
            }
        parsed = _parse_mcq_json(raw_response)
        if parsed is not None:
            break
        last_error = "INVALID_JSON_RESPONSE"
        if attempt <= bounded_retries:
            continue

    if not parsed:
        return {
            "status": "REJECTED_MALFORMED_OUTPUT",
            "errors": [last_error or "INVALID_JSON_RESPONSE"],
            "raw_preview": (raw_response or "")[:300],
            "generation_config": gen_cfg,
            "citation": chunk.to_citation(),
        }

    required_keys = ("question_text", "option_a", "option_b", "option_c", "option_d", "correct_option", "explanation")
    missing = [k for k in required_keys if not str(parsed.get(k) or "").strip()]
    if missing:
        return {
            "status": "REJECTED_MALFORMED_OUTPUT",
            "errors": [f"MISSING_KEYS:{','.join(missing)}"],
            "citation": chunk.to_citation(),
        }

    correct_opt = str(parsed["correct_option"]).strip().upper()
    if correct_opt not in {"A", "B", "C", "D"}:
        return {
            "status": "REJECTED_MALFORMED_OUTPUT",
            "errors": [f"INVALID_CORRECT_OPTION:{correct_opt}"],
            "citation": chunk.to_citation(),
        }

    diff_val = level_spec["orm_difficulty"]

    errors: List[str] = []
    warnings: List[str] = []

    # 1. Duplicate screening against existing DB stems
    norm_new = _normalize_stem(str(parsed["question_text"]))
    new_tokens = set(_TOKEN_RE.findall(norm_new))
    if db is not None and chunk.topic_id:
        existing_stems = [
            r[0]
            for r in db.query(MCQQuestion.question_text)
            .filter(MCQQuestion.topic_id == chunk.topic_id)
            .all()
        ]
        for ex in existing_stems:
            ex_norm = _normalize_stem(ex)
            if ex_norm == norm_new:
                errors.append("EXACT_DUPLICATE_QUESTION")
                break
            ex_toks = set(_TOKEN_RE.findall(ex_norm))
            if new_tokens and ex_toks:
                jacc = len(new_tokens & ex_toks) / len(new_tokens | ex_toks)
                if jacc >= 0.85:
                    errors.append("NEAR_DUPLICATE_QUESTION")
                    break

    # 2. Structural QuestionQualityValidator
    if db is not None:
        q_res = QuestionQualityValidator.validate_candidate(
            db,
            topic_id=chunk.topic_id,
            question_text=str(parsed["question_text"]),
            option_a=str(parsed["option_a"]),
            option_b=str(parsed["option_b"]),
            option_c=str(parsed["option_c"]),
            option_d=str(parsed["option_d"]),
            correct_option=correct_opt,
            explanation=str(parsed["explanation"]),
            source_content_id=chunk.source_content_id,
            language=chunk.language,
            generation_version="ei4a-gemma3-4b-v1",
        )
        if not q_res.is_structurally_valid:
            errors.extend(q_res.errors)

    # 3. EI-4A Scientific QA (explanation alignment, exclusivity, leakage, units, SymPy)
    sci_res = QuestionQualityValidator.validate_scientific_quality(
        question_text=str(parsed["question_text"]),
        option_a=str(parsed["option_a"]),
        option_b=str(parsed["option_b"]),
        option_c=str(parsed["option_c"]),
        option_d=str(parsed["option_d"]),
        correct_option=correct_opt,
        explanation=str(parsed["explanation"]),
        subject_code=chunk.subject_code,
        source_text=chunk.text,
        math_check_expression=parsed.get("math_check_expression"),
    )
    errors.extend(sci_res.errors)
    warnings.extend(sci_res.warnings)
    sympy_res = sci_res.checks.get("sympy_check", {"checked": False, "valid": None, "reason": "NO_EQUATION"})

    if errors:
        return {
            "status": "REJECTED_VALIDATION",
            "validation_outcome": "VALIDATION_FAILED",
            "errors": errors,
            "warnings": warnings,
            "sympy_check": sympy_res,
            "candidate": parsed,
            "citation": chunk.to_citation(),
        }

    if warnings:
        val_outcome = "NEEDS_EXPERT_REVIEW"
        ret_status = "NEEDS_EXPERT_REVIEW"
    else:
        val_outcome = "VALIDATION_PASSED"
        ret_status = "DRAFT_READY_FOR_HUMAN_REVIEW"

    return {
        "status": ret_status,
        "validation_outcome": val_outcome,
        "warnings": warnings,
        "question_status": QuestionStatus.DRAFT.value,
        "formal_assessment_eligible": False,
        "generation_config": gen_cfg,
        "candidate": {
            "id": str(uuid.uuid4()),
            "question_text": str(parsed["question_text"]).strip(),
            "option_a": str(parsed["option_a"]).strip(),
            "option_b": str(parsed["option_b"]).strip(),
            "option_c": str(parsed["option_c"]).strip(),
            "option_d": str(parsed["option_d"]).strip(),
            "correct_option": correct_opt,
            "explanation": str(parsed["explanation"]).strip(),
            "difficulty": diff_val,
            "intended_difficulty": level_key,
            "difficulty_is_empirically_calibrated": False,
            "concept_title": str(parsed.get("concept_title") or chunk.topic_title or "").strip(),
            "language": chunk.language,
            "status": QuestionStatus.DRAFT.value,
            "formal_assessment_eligible": False,
            "citation": chunk.to_citation(),
        },
        "sympy_check": sympy_res,
    }
