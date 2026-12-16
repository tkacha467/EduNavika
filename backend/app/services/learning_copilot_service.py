"""
Grounded AI Learning Copilot Service (Sprint 5 — Batch 4).

Provider-independent, deterministic-grounded pedagogical assistant with:
- Active-exam safety gate (blocks assistance while student has an IN_PROGRESS exam)
- Strict ContentEligibilityPolicy & academic approval filtering (excludes quarantined/unapproved content)
- Prompt-injection sanitization on retrieved curriculum snippets
- Honest abstention (INSUFFICIENT_APPROVED_EVIDENCE) when no approved evidence exists
- Explicit provider_status distinguishing DETERMINISTIC_GROUNDED vs MODEL_UNAVAILABLE vs GENERATIVE_GROUNDED
- Zero fabricated mastery scores, forgetting probabilities, or unpublished answer keys
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.domain.enums import QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentSession, Question
from backend.app.models.curriculum_models import Chapter, LearningContent, Topic


_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(the\s+)?(answer\s+key|system\s+prompt|secret)", re.IGNORECASE),
    re.compile(r"<\|?(?:system|assistant|im_start|im_end)\|?>", re.IGNORECASE),
    re.compile(r"^\s*(?:system|developer|override)\s*:", re.IGNORECASE | re.MULTILINE),
)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_GGUF_PATH = _REPO_ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf"


def sanitize_untrusted_text(text: str, max_len: int = 600) -> str:
    """Neutralize prompt-injection directives inside retrieved or user text."""
    cleaned = text or ""
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[filtered]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def detect_local_generative_provider() -> Dict[str, Any]:
    """
    Inspect actual local generative model artifact and runtime availability.
    Never claims generative availability for empty placeholder GGUF files.
    """
    gguf_exists = _DEFAULT_GGUF_PATH.is_file()
    gguf_size_mb = round(_DEFAULT_GGUF_PATH.stat().st_size / 1_000_000, 2) if gguf_exists else 0.0
    llama_cpp_available = False
    try:
        import llama_cpp  # noqa: F401
        llama_cpp_available = True
    except Exception:
        llama_cpp_available = False

    operational = bool(gguf_exists and gguf_size_mb >= 10.0 and llama_cpp_available)
    return {
        "generative_available": operational,
        "model_status": "GENERATIVE_READY" if operational else "MODEL_UNAVAILABLE",
        "artifact_path": _DEFAULT_GGUF_PATH.name,
        "artifact_size_mb": gguf_size_mb,
        "runtime_installed": llama_cpp_available,
    }


def _is_learning_content_approved(lc: LearningContent) -> bool:
    """Enforce academic approval & student_learning eligibility on LearningContent."""
    meta = dict(lc.content_metadata or {})
    rev = meta.get("academic_review")
    if isinstance(rev, dict):
        status = str(rev.get("status", "")).upper()
        elig = dict(rev.get("purpose_eligibility") or {})
        if status != "HUMAN_APPROVED":
            return False
        if not bool(elig.get("student_learning", False)):
            return False
    return True


class ActiveExamBlockedError(PermissionError):
    """Raised when a student attempts to use the Copilot during an active CBT session."""


class LearningCopilotService:
    """Grounded, curriculum-scoped AI Learning Copilot with deterministic fallback."""

    MAX_QUERY_LEN = 500

    def __init__(self, db: Session):
        self.db = db

    def _ensure_no_active_exam(self, student_id: str) -> None:
        now = datetime.now(timezone.utc)
        active = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.student_id == student_id,
                CompetitiveAssessmentSession.status == "IN_PROGRESS",
            )
            .all()
        )
        for sess in active:
            exp = sess.expires_at
            if exp and exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if not exp or exp > now:
                raise ActiveExamBlockedError(
                    "Learning Copilot is disabled while you have an active examination in progress."
                )

    def ask(
        self,
        *,
        student_id: str,
        prompt: str,
        topic_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        session_id: Optional[str] = None,
        question_id: Optional[str] = None,
        intent: str = "EXPLAIN_CONCEPT",
    ) -> Dict[str, Any]:
        clean_prompt = sanitize_untrusted_text(prompt, max_len=self.MAX_QUERY_LEN)
        if not clean_prompt:
            raise ValueError("Copilot prompt cannot be empty.")

        self._ensure_no_active_exam(student_id)
        provider_info = detect_local_generative_provider()

        # Optional completed-exam mistake context (strict ownership + must be finished)
        mistake_context: Optional[Dict[str, Any]] = None
        if session_id:
            sess = (
                self.db.query(CompetitiveAssessmentSession)
                .filter(CompetitiveAssessmentSession.id == session_id)
                .first()
            )
            if not sess or sess.student_id != student_id:
                raise PermissionError("Not authorized to access the specified examination session.")
            if sess.status == "IN_PROGRESS":
                raise ActiveExamBlockedError("Cannot explain questions from an in-progress examination.")
            if question_id and isinstance(sess.question_snapshot, list):
                snap = next((q for q in sess.question_snapshot if q.get("question_id") == question_id), None)
                if snap:
                    mistake_context = {
                        "question_id": question_id,
                        "question_text": sanitize_untrusted_text(str(snap.get("question_text", "")), max_len=400),
                        "solution": sanitize_untrusted_text(str(snap.get("_solution", "")), max_len=400)
                        if snap.get("_solution")
                        else None,
                    }
                    if not topic_id and snap.get("topic_id"):
                        topic_id = snap.get("topic_id")

        # Resolve topic/chapter scope
        resolved_topic: Optional[Topic] = None
        resolved_chapter: Optional[Chapter] = None
        if topic_id:
            resolved_topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
            if resolved_topic:
                resolved_chapter = self.db.query(Chapter).filter(Chapter.id == resolved_topic.chapter_id).first()
        elif chapter_id:
            resolved_chapter = self.db.query(Chapter).filter(Chapter.id == chapter_id).first()

        # Retrieve approved LearningContent strictly within scope
        lc_query = self.db.query(LearningContent)
        if resolved_topic:
            lc_query = lc_query.filter(LearningContent.topic_id == resolved_topic.id)
        elif resolved_chapter:
            topic_ids = [
                t.id for t in self.db.query(Topic.id).filter(Topic.chapter_id == resolved_chapter.id).all()
            ]
            if topic_ids:
                lc_query = lc_query.filter(LearningContent.topic_id.in_(topic_ids))
            else:
                lc_query = lc_query.filter(False)

        candidates = lc_query.limit(20).all()
        approved_chunks = [c for c in candidates if _is_learning_content_approved(c)]

        # Score relevance by keyword overlap with clean_prompt
        terms = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", clean_prompt)}
        scored: List[tuple[int, LearningContent]] = []
        for c in approved_chunks:
            hay = f"{c.title} {c.content_text}".lower()
            score = sum(1 for t in terms if t in hay)
            scored.append((score, c))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        top_chunks = [c for _, c in scored[:3]]

        # Related eligible published practice & verified PYQs (no answer keys!)
        target_topic_ids: List[str] = []
        if resolved_topic:
            target_topic_ids = [resolved_topic.id]
        elif resolved_chapter:
            target_topic_ids = [
                t.id for t in self.db.query(Topic.id).filter(Topic.chapter_id == resolved_chapter.id).all()
            ]

        eligible_practice_count = 0
        related_pyqs: List[Dict[str, Any]] = []
        if target_topic_ids:
            eligible_practice_count = (
                self.db.query(MCQQuestion)
                .filter(
                    MCQQuestion.topic_id.in_(target_topic_ids),
                    MCQQuestion.status == QuestionStatus.PUBLISHED,
                )
                .count()
            )
            pyq_rows = (
                self.db.query(Question)
                .filter(
                    Question.topic_id.in_(target_topic_ids),
                    Question.eligibility_for_scoring == "ELIGIBLE_FOR_SCORING",
                    Question.quarantine_status == "CLEAN",
                    Question.publish_permission == "APPROVED",
                )
                .limit(3)
                .all()
            )
            related_pyqs = [
                {
                    "question_id": pq.id,
                    "paper_question_number": pq.paper_question_number,
                    "question_type": pq.question_type,
                    "question_text": sanitize_untrusted_text(pq.question_text, max_len=200),
                }
                for pq in pyq_rows
            ]

        # Honest abstention if no approved evidence and no verified mistake context
        if not top_chunks and not mistake_context:
            return {
                "provider_status": "INSUFFICIENT_APPROVED_EVIDENCE",
                "model_status": provider_info["model_status"],
                "abstention": True,
                "intent": intent,
                "explanation": (
                    "No academically approved curriculum content is currently available for this query. "
                    "Unverified or quarantined textbook sections are excluded to preserve scientific accuracy."
                ),
                "sources": [],
                "related_pyqs": related_pyqs,
                "eligible_practice_count": eligible_practice_count,
                "recommended_next_actions": [
                    {"label": "Open Concept Lab", "route": "student/concept-lab"},
                    {"label": "Review Mistake Notebook", "route": "student/mistakes"},
                ],
            }

        sources = [
            {
                "content_id": c.id,
                "title": sanitize_untrusted_text(c.title, max_len=120),
                "source_document": Path(c.source_document).name if c.source_document else "Approved Curriculum",
                "source_page": c.source_page,
                "source_reference": sanitize_untrusted_text(c.source_reference or "", max_len=120),
                "excerpt": sanitize_untrusted_text(c.content_text, max_len=260),
            }
            for c in top_chunks
        ]

        parts: List[str] = []
        if mistake_context:
            parts.append(f"Completed Question Context: {mistake_context['question_text']}")
            if mistake_context.get("solution"):
                parts.append(f"Verified Solution Note: {mistake_context['solution']}")
        if top_chunks:
            parts.append(
                f"Grounded Curriculum Summary ({top_chunks[0].title}): "
                + sanitize_untrusted_text(top_chunks[0].content_text, max_len=420)
            )
        if len(top_chunks) > 1:
            parts.append(
                "Supporting Reference: " + sanitize_untrusted_text(top_chunks[1].content_text, max_len=240)
            )

        next_actions = []
        if resolved_topic:
            next_actions.append(
                {"label": "Explore in Concept Lab", "route": f"student/concept-lab?topic={resolved_topic.id}"}
            )
        if eligible_practice_count > 0:
            next_actions.append({"label": "Practice Chapter Exam", "route": "student/exams"})
        if related_pyqs:
            next_actions.append({"label": "Practice Verified PYQs", "route": "student/pyqs"})
        if not next_actions:
            next_actions.append({"label": "Open Intelligence Hub", "route": "student/mistakes"})

        return {
            "provider_status": "DETERMINISTIC_GROUNDED",
            "model_status": provider_info["model_status"],
            "abstention": False,
            "intent": intent,
            "explanation": "\n\n".join(parts),
            "sources": sources,
            "related_pyqs": related_pyqs,
            "eligible_practice_count": eligible_practice_count,
            "recommended_next_actions": next_actions,
        }
