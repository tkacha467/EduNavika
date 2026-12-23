"""
EI-4C — Durable Controlled Batch Drafting Service.

Extends EI-4B by replacing the in-memory registry with durable SQLAlchemy
persistence (`MCQDraftBatch`), portable across SQLite and PostgreSQL:
- Atomic conditional job claiming (`claim_batch`) preventing concurrent execution
- Interrupted-job lease recovery (`recover_interrupted_batches`)
- Persistent idempotency keys, retry counts, cancellation requests, timestamps & failure reasons
- Slot-level + SHA-256 + semantic Jaccard duplicate prevention across restarts/retries
- Explicit execution authorization (`authorize_batch_execution`) with live LLM disabled by default

Reuses existing:
- TextbookRAGService
- QuestionQualityValidator
- ContentAuthoringFactory / CurriculumMappingRegistry
- AcademicReviewService
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import json
import os
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQDraftBatch, MCQDraftBatchSlot, MCQQuestion, QuestionHistory
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.academic_review_service import AcademicReviewService
from backend.app.services.content_authoring_factory import CurriculumMappingRegistry, _jaccard, _stem_tokens
from backend.app.services.question_quality_service import QuestionQualityValidator
from backend.app.services.textbook_rag_service import (
    DIFFICULTY_LEVELS,
    TextbookRAGService,
    is_academically_eligible_chunk,
)


class BatchDraftStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL_FAILURE = "PARTIAL_FAILURE"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


TERMINAL_BATCH_STATUSES = frozenset(
    {
        BatchDraftStatus.COMPLETED.value,
        BatchDraftStatus.PARTIAL_FAILURE.value,
        BatchDraftStatus.FAILED.value,
        BatchDraftStatus.CANCELLED.value,
    }
)

LLMRunner = Callable[[str, str, int, Optional[Dict[str, Any]]], str]


def is_live_batch_llm_enabled() -> bool:
    """Live LLM batch execution is disabled by default unless explicitly enabled."""
    return os.getenv("EDUNAVIKA_ALLOW_LIVE_BATCH_LLM", "false").strip().lower() in ("1", "true", "yes")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_stem(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def _stem_hash(text: str) -> str:
    return hashlib.sha256(_normalize_stem(text).encode("utf-8")).hexdigest()


def _parse_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = txt.strip("`").strip()
        if txt.lower().startswith("json"):
            txt = txt[4:].strip()
    start = txt.find("{")
    end = txt.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(txt[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def serialize_batch(row: MCQDraftBatch) -> Dict[str, Any]:
    return {
        "batch_id": row.id,
        "status": row.status,
        "created_by": row.created_by_user_id,
        "created_at": _iso(row.created_at),
        "started_at": _iso(row.started_at),
        "finished_at": _iso(row.finished_at),
        "cancel_requested": bool(row.cancel_requested),
        "claimed_by": row.claimed_by,
        "claimed_at": _iso(row.claimed_at),
        "lease_expires_at": _iso(row.lease_expires_at),
        "retry_count": int(row.retry_count or 0),
        "failure_reason": row.failure_reason,
        "execution_authorized": bool(row.execution_authorized),
        "authorized_by": row.authorized_by_user_id,
        "authorized_at": _iso(row.authorized_at),
        "live_llm_enabled": is_live_batch_llm_enabled(),
        "config": {
            "standard_grade": int(row.standard_grade),
            "subject_code": row.subject_code,
            "chapter_id": row.chapter_id,
            "topic_id": row.topic_id,
            "intended_difficulty": row.intended_difficulty,
            "question_count": int(row.question_count),
            "language": row.language,
            "edition": row.edition,
            "idempotency_key": row.idempotency_key,
            "max_retries": int(row.max_retries),
            "generation_model": row.generation_model,
            "generation_version": row.generation_version,
        },
        "progress": {
            "requested_count": int(row.question_count),
            "attempted_count": int(row.attempted_count or 0),
            "persisted_count": int(row.persisted_count or 0),
            "validation_passed_count": int(row.validation_passed_count or 0),
            "needs_review_count": int(row.needs_review_count or 0),
            "validation_failed_count": int(row.validation_failed_count or 0),
            "duplicate_skipped_count": int(row.duplicate_skipped_count or 0),
            "error_count": int(row.error_count or 0),
        },
        "created_question_ids": list(row.created_question_ids or []),
        "errors": list(row.errors or []),
    }


@dataclass
class BatchDraftRequest:
    standard_grade: int
    subject_code: str
    chapter_id: str
    topic_id: str
    intended_difficulty: str = "DEVELOPING"
    question_count: int = 3
    language: str = "en"
    edition: Optional[str] = None
    idempotency_key: Optional[str] = None
    max_retries: int = 1
    generation_model: str = "ollama/gemma3:4b"
    generation_version: str = "ei4c-batch-v1"
    semantic_similarity_threshold: float = 0.75
    policy: str = "REVIEWER_DRAFTING"


class BatchRecordHandle:
    """Thin view preserving EI-4B `.batch_id` and `.to_dict()` contract over a persisted row."""

    def __init__(self, row: MCQDraftBatch):
        self._row = row
        self.batch_id = row.id

    def to_dict(self) -> Dict[str, Any]:
        return serialize_batch(self._row)


class BatchDraftingService:
    """Durable database-backed controller for controlled DRAFT MCQ batch generation."""

    def __init__(self, db: Session):
        self.db = db

    @classmethod
    def reset_registry_for_tests(cls) -> None:
        """No-op retained for backward compatibility with EI-4B tests (state is now DB-backed)."""
        return None

    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]:
        row = self.db.query(MCQDraftBatch).filter(MCQDraftBatch.id == batch_id).first()
        return serialize_batch(row) if row else None

    def list_batches(self, *, limit: int = 50, status: Optional[str] = None) -> List[Dict[str, Any]]:
        qry = self.db.query(MCQDraftBatch)
        if status:
            qry = qry.filter(MCQDraftBatch.status == status.strip().upper())
        rows = qry.order_by(MCQDraftBatch.created_at.desc(), MCQDraftBatch.id.desc()).limit(limit).all()
        return [serialize_batch(r) for r in rows]

    def create_batch(
        self,
        request: BatchDraftRequest,
        *,
        created_by: str,
    ) -> Tuple[BatchRecordHandle, bool]:
        if request.question_count < 1 or request.question_count > 25:
            raise ValueError("question_count must be between 1 and 25.")
        if request.max_retries < 0 or request.max_retries > 2:
            raise ValueError("max_retries must be between 0 and 2.")
        diff_key = (request.intended_difficulty or "").strip().upper()
        if diff_key not in DIFFICULTY_LEVELS:
            raise ValueError(f"Unsupported intended_difficulty '{request.intended_difficulty}'.")

        topic = self.db.query(Topic).filter(Topic.id == request.topic_id).first()
        if not topic:
            raise ValueError(f"Topic '{request.topic_id}' not found.")
        ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first()
        if not ch or ch.id != request.chapter_id:
            raise ValueError(f"Topic '{request.topic_id}' does not belong to chapter '{request.chapter_id}'.")
        subj = self.db.query(Subject).filter(Subject.id == ch.subject_id).first()
        std = self.db.query(Standard).filter(Standard.id == subj.standard_id).first() if subj else None
        if not subj or not std or std.grade_number != request.standard_grade:
            raise ValueError("Curriculum hierarchy mismatch for requested standard/subject/chapter/topic.")

        if request.idempotency_key:
            existing = (
                self.db.query(MCQDraftBatch)
                .filter(MCQDraftBatch.idempotency_key == request.idempotency_key)
                .first()
            )
            if existing:
                if not self._matches_request(existing, request, diff_key):
                    raise RuntimeError(
                        f"IDEMPOTENCY_KEY_PAYLOAD_CONFLICT: key '{request.idempotency_key}' "
                        "is already bound to a different batch configuration."
                    )
                return BatchRecordHandle(existing), True

        row = MCQDraftBatch(
            id=f"batch-{uuid.uuid4().hex[:12]}",
            idempotency_key=request.idempotency_key,
            status=BatchDraftStatus.QUEUED.value,
            created_by_user_id=created_by,
            standard_grade=request.standard_grade,
            subject_code=request.subject_code,
            chapter_id=request.chapter_id,
            topic_id=request.topic_id,
            intended_difficulty=diff_key,
            question_count=request.question_count,
            language=request.language,
            edition=request.edition,
            generation_model=request.generation_model,
            generation_version=request.generation_version,
            policy=request.policy,
            max_retries=request.max_retries,
            retry_count=0,
            semantic_similarity_threshold=request.semantic_similarity_threshold,
            cancel_requested=False,
            execution_authorized=False,
            created_question_ids=[],
            errors=[],
        )
        self.db.add(row)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            if request.idempotency_key:
                existing = (
                    self.db.query(MCQDraftBatch)
                    .filter(MCQDraftBatch.idempotency_key == request.idempotency_key)
                    .first()
                )
                if existing:
                    return BatchRecordHandle(existing), True
            raise
        self.db.refresh(row)
        return BatchRecordHandle(row), False

    def authorize_batch_execution(self, batch_id: str, *, authorized_by: str) -> Dict[str, Any]:
        """Explicitly record reviewer/admin authorization for batch execution."""
        row = self.db.query(MCQDraftBatch).filter(MCQDraftBatch.id == batch_id).first()
        if not row:
            raise ValueError(f"Batch '{batch_id}' not found.")
        if row.status in TERMINAL_BATCH_STATUSES:
            raise ValueError(f"Cannot authorize terminal batch in status '{row.status}'.")
        row.execution_authorized = True
        row.authorized_by_user_id = authorized_by
        row.authorized_at = _utc_now()
        self.db.commit()
        self.db.refresh(row)
        return serialize_batch(row)

    def claim_batch(self, batch_id: str, *, worker_id: str, lease_seconds: int = 300) -> bool:
        """
        Atomic conditional claim ensuring only ONE worker can transition QUEUED -> RUNNING.
        Works identically on SQLite and PostgreSQL without Redis/Celery.
        """
        now = _utc_now()
        lease_until = now + timedelta(seconds=max(30, int(lease_seconds)))
        updated = (
            self.db.query(MCQDraftBatch)
            .filter(
                MCQDraftBatch.id == batch_id,
                MCQDraftBatch.status == BatchDraftStatus.QUEUED.value,
                MCQDraftBatch.cancel_requested.is_(False),
            )
            .update(
                {
                    MCQDraftBatch.status: BatchDraftStatus.RUNNING.value,
                    MCQDraftBatch.claimed_by: worker_id,
                    MCQDraftBatch.claimed_at: now,
                    MCQDraftBatch.lease_expires_at: lease_until,
                    MCQDraftBatch.started_at: now,
                },
                synchronize_session="fetch",
            )
        )
        self.db.commit()
        return updated == 1

    def cancel_batch(self, batch_id: str) -> Dict[str, Any]:
        row = self.db.query(MCQDraftBatch).filter(MCQDraftBatch.id == batch_id).first()
        if not row:
            raise ValueError(f"Batch '{batch_id}' not found.")
        if row.status in TERMINAL_BATCH_STATUSES:
            return serialize_batch(row)
        now = _utc_now()
        row.cancel_requested = True
        if row.status == BatchDraftStatus.QUEUED.value:
            row.status = BatchDraftStatus.CANCELLED.value
            row.finished_at = now
            row.claimed_by = None
            row.lease_expires_at = None
        self.db.commit()
        self.db.refresh(row)
        return serialize_batch(row)

    def recover_interrupted_batches(self, *, now: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Recover RUNNING batches whose worker lease has expired.
        Re-queues if retry_count < max_retries, otherwise marks FAILED.
        """
        ref_now = now or _utc_now()
        expired = (
            self.db.query(MCQDraftBatch)
            .filter(
                MCQDraftBatch.status == BatchDraftStatus.RUNNING.value,
                MCQDraftBatch.lease_expires_at.isnot(None),
                MCQDraftBatch.lease_expires_at < ref_now,
            )
            .all()
        )
        requeued: List[str] = []
        failed: List[str] = []
        for row in expired:
            if row.cancel_requested:
                row.status = BatchDraftStatus.CANCELLED.value
                row.finished_at = ref_now
                row.claimed_by = None
                row.lease_expires_at = None
                failed.append(row.id)
                continue
            if int(row.retry_count or 0) < int(row.max_retries or 0):
                row.retry_count = int(row.retry_count or 0) + 1
                row.status = BatchDraftStatus.QUEUED.value
                row.claimed_by = None
                row.claimed_at = None
                row.lease_expires_at = None
                row.failure_reason = "LEASE_EXPIRED_REQUEUED_FOR_RECOVERY"
                requeued.append(row.id)
            else:
                row.status = BatchDraftStatus.FAILED.value
                row.finished_at = ref_now
                row.claimed_by = None
                row.lease_expires_at = None
                row.failure_reason = "LEASE_EXPIRED_MAX_RETRIES_EXCEEDED"
                failed.append(row.id)
        self.db.commit()
        return {"requeued": requeued, "failed": failed}

    @staticmethod
    def _matches_request(existing: MCQDraftBatch, request: BatchDraftRequest, diff_key: str) -> bool:
        return (
            int(existing.standard_grade) == int(request.standard_grade)
            and existing.subject_code == request.subject_code
            and existing.chapter_id == request.chapter_id
            and existing.topic_id == request.topic_id
            and existing.intended_difficulty.upper() == diff_key
            and int(existing.question_count) == int(request.question_count)
            and existing.language == request.language
            and (existing.edition or None) == (request.edition or None)
        )

    def renew_lease(self, batch_id: str, *, worker_id: str, lease_seconds: int = 300) -> bool:
        """
        Ownership-fenced lease renewal.
        Returns True ONLY if this worker still owns the active, non-cancelled RUNNING lease.
        """
        now = _utc_now()
        lease_until = now + timedelta(seconds=max(30, int(lease_seconds)))
        updated = (
            self.db.query(MCQDraftBatch)
            .filter(
                MCQDraftBatch.id == batch_id,
                MCQDraftBatch.status == BatchDraftStatus.RUNNING.value,
                MCQDraftBatch.claimed_by == worker_id,
                MCQDraftBatch.cancel_requested.is_(False),
                MCQDraftBatch.lease_expires_at >= now,
            )
            .update(
                {MCQDraftBatch.lease_expires_at: lease_until},
                synchronize_session="fetch",
            )
        )
        self.db.commit()
        return updated == 1

    def _has_active_ownership(self, batch_id: str, worker_id: str) -> bool:
        now = _utc_now()
        row = (
            self.db.query(MCQDraftBatch)
            .filter(
                MCQDraftBatch.id == batch_id,
                MCQDraftBatch.status == BatchDraftStatus.RUNNING.value,
                MCQDraftBatch.claimed_by == worker_id,
            )
            .first()
        )
        if not row or row.cancel_requested:
            return False
        if row.lease_expires_at is None:
            return False
        lease_dt = row.lease_expires_at
        if lease_dt.tzinfo is None:
            lease_dt = lease_dt.replace(tzinfo=timezone.utc)
        return lease_dt >= now

    def execute_batch(
        self,
        batch_id: str,
        *,
        worker_id: str,
        llm_runner: LLMRunner,
        lease_seconds: int = 300,
        require_authorization: bool = False,
        cancel_check: Optional[Callable[[int], bool]] = None,
    ) -> Dict[str, Any]:
        """Claim and execute a persisted batch with ownership fencing & DB-level slot uniqueness."""
        row = self.db.query(MCQDraftBatch).filter(MCQDraftBatch.id == batch_id).first()
        if not row:
            raise ValueError(f"Batch '{batch_id}' not found.")
        if row.status in TERMINAL_BATCH_STATUSES:
            out = serialize_batch(row)
            out["idempotent_replay"] = True
            return out
        if require_authorization and not row.execution_authorized:
            raise PermissionError(f"BATCH_EXECUTION_NOT_AUTHORIZED: batch '{batch_id}' lacks explicit authorization.")

        claimed = self.claim_batch(batch_id, worker_id=worker_id, lease_seconds=lease_seconds)
        if not claimed:
            self.db.refresh(row)
            if row.cancel_requested or row.status == BatchDraftStatus.CANCELLED.value:
                if row.status != BatchDraftStatus.CANCELLED.value:
                    row.status = BatchDraftStatus.CANCELLED.value
                    row.finished_at = _utc_now()
                    self.db.commit()
                    self.db.refresh(row)
                return serialize_batch(row)
            raise RuntimeError(f"Batch '{batch_id}' is already claimed by another worker.")

        self.db.refresh(row)
        rag = TextbookRAGService.from_learning_contents(self.db)
        topic = self.db.query(Topic).filter(Topic.id == row.topic_id).first()
        ch = self.db.query(Chapter).filter(Chapter.id == row.chapter_id).first()
        query_text = f"{ch.title if ch else ''} {topic.title if topic else ''}".strip() or row.subject_code

        retrieved = rag.retrieve(
            query=query_text,
            policy=row.policy,
            standard_grade=int(row.standard_grade),
            subject_code=row.subject_code,
            chapter_id=row.chapter_id,
            topic_id=row.topic_id,
            language=row.language,
            edition=row.edition,
            top_k=max(5, int(row.question_count)),
        )
        chunks_by_id = {c.chunk_id: c for c in rag._all_chunks}
        eligible_chunks = []
        for item in retrieved.get("chunks", []):
            cid = item.get("chunk_id") if isinstance(item, dict) else getattr(item, "chunk_id", None)
            chunk_obj = chunks_by_id.get(cid) if cid else (item if hasattr(item, "text") else None)
            if chunk_obj is not None and is_academically_eligible_chunk(chunk_obj)[0]:
                eligible_chunks.append(chunk_obj)

        if not eligible_chunks:
            errors = list(row.errors or [])
            errors.append({"slot": 0, "reason": "INSUFFICIENT_ELIGIBLE_SOURCE_CHUNKS"})
            row.status = BatchDraftStatus.FAILED.value
            row.error_count = int(row.error_count or 0) + 1
            row.errors = errors
            row.failure_reason = "INSUFFICIENT_ELIGIBLE_SOURCE_CHUNKS"
            row.claimed_by = None
            row.lease_expires_at = None
            row.finished_at = _utc_now()
            self.db.commit()
            self.db.refresh(row)
            return serialize_batch(row)

        alias_ids = CurriculumMappingRegistry.equivalent_topic_ids(row.topic_id)
        existing_rows = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id.in_(alias_ids)).all()
        seen_hashes: Set[str] = {_stem_hash(r.question_text) for r in existing_rows}
        seen_stems: List[Set[str]] = [_stem_tokens(r.question_text) for r in existing_rows]
        existing_slot_rows = (
            self.db.query(MCQDraftBatchSlot.slot_index)
            .filter(MCQDraftBatchSlot.batch_id == row.id)
            .all()
        )
        existing_slots: Set[int] = {int(s[0]) for s in existing_slot_rows}

        diff_key = row.intended_difficulty.strip().upper()
        diff_enum = QuestionDifficulty(DIFFICULTY_LEVELS[diff_key]["orm_difficulty"])
        created_ids = list(row.created_question_ids or [])
        errors = list(row.errors or [])

        for slot_idx in range(1, int(row.question_count) + 1):
            self.db.refresh(row)
            if row.cancel_requested or (cancel_check is not None and cancel_check(slot_idx)):
                row.cancel_requested = True
                row.status = BatchDraftStatus.CANCELLED.value
                row.claimed_by = None
                row.lease_expires_at = None
                row.finished_at = _utc_now()
                row.created_question_ids = created_ids
                row.errors = errors
                self.db.commit()
                self.db.refresh(row)
                return serialize_batch(row)

            if slot_idx in existing_slots:
                # Restart safety: slot was already durably persisted before interruption
                continue

            if not self.renew_lease(row.id, worker_id=worker_id, lease_seconds=lease_seconds):
                # Ownership lost (lease expired & reclaimed by another worker) or cancelled — do NOT overwrite row
                self.db.rollback()
                self.db.refresh(row)
                out = serialize_batch(row)
                out["fenced_out"] = True
                return out

            self.db.refresh(row)
            row.attempted_count = int(row.attempted_count or 0) + 1
            gen_ver = f"{row.generation_version}:{row.id}:{slot_idx:02d}"
            chunk = eligible_chunks[(slot_idx - 1) % len(eligible_chunks)]
            system_prompt = (
                "You are an NCERT/GSEB academic question drafter. Return STRICT JSON only with keys: "
                "question_text, option_a, option_b, option_c, option_d, correct_option (A/B/C/D), "
                "explanation, concept_title, math_check_expression (optional)."
            )
            user_prompt = (
                f"Intended difficulty: {diff_key} ({DIFFICULTY_LEVELS[diff_key]['description']})\n"
                f"Subject: {row.subject_code} | Grade: {row.standard_grade} | "
                f"Topic: {chunk.topic_title or ''}\n"
                f"Source passage:\n{chunk.text}"
            )

            raw_output: Optional[str] = None
            last_err: Optional[str] = None
            for attempt in range(int(row.max_retries) + 1):
                try:
                    raw_output = llm_runner(system_prompt, user_prompt, 512, None)
                    last_err = None
                    break
                except Exception as exc:
                    last_err = f"{type(exc).__name__}:{exc}"
                    if attempt >= int(row.max_retries):
                        break

            # Post-inference fencing: verify worker STILL owns non-expired, non-cancelled lease before persisting
            self.db.expire(row)
            if not self._has_active_ownership(row.id, worker_id):
                self.db.rollback()
                self.db.refresh(row)
                if row.cancel_requested and row.claimed_by == worker_id and row.status == BatchDraftStatus.RUNNING.value:
                    row.status = BatchDraftStatus.CANCELLED.value
                    row.claimed_by = None
                    row.lease_expires_at = None
                    row.finished_at = _utc_now()
                    self.db.commit()
                    self.db.refresh(row)
                out = serialize_batch(row)
                out["fenced_out"] = True
                return out

            if last_err is not None or not raw_output:
                row.error_count = int(row.error_count or 0) + 1
                errors.append({"slot": slot_idx, "reason": "MODEL_ERROR", "detail": last_err or "EMPTY_OUTPUT"})
                row.errors = list(errors)
                self.db.commit()
                continue

            parsed = _parse_json_object(raw_output)
            required_keys = (
                "question_text",
                "option_a",
                "option_b",
                "option_c",
                "option_d",
                "correct_option",
                "explanation",
            )
            if not parsed or any(not str(parsed.get(k) or "").strip() for k in required_keys):
                row.error_count = int(row.error_count or 0) + 1
                errors.append({"slot": slot_idx, "reason": "MALFORMED_MODEL_OUTPUT"})
                row.errors = list(errors)
                self.db.commit()
                continue

            stem = str(parsed["question_text"]).strip()
            s_hash = _stem_hash(stem)
            s_toks = _stem_tokens(stem)
            if s_hash in seen_hashes or any(
                _jaccard(s_toks, ex) >= float(row.semantic_similarity_threshold) for ex in seen_stems
            ):
                row.duplicate_skipped_count = int(row.duplicate_skipped_count or 0) + 1
                errors.append({"slot": slot_idx, "reason": "DUPLICATE_QUESTION_SKIPPED"})
                row.errors = list(errors)
                self.db.commit()
                continue

            correct_opt = str(parsed["correct_option"]).strip().upper()
            if correct_opt not in ("A", "B", "C", "D"):
                row.error_count = int(row.error_count or 0) + 1
                errors.append({"slot": slot_idx, "reason": f"INVALID_CORRECT_OPTION:{correct_opt}"})
                row.errors = list(errors)
                self.db.commit()
                continue

            sci_res = QuestionQualityValidator.validate_scientific_quality(
                question_text=stem,
                option_a=str(parsed["option_a"]).strip(),
                option_b=str(parsed["option_b"]).strip(),
                option_c=str(parsed["option_c"]).strip(),
                option_d=str(parsed["option_d"]).strip(),
                correct_option=correct_opt,
                explanation=str(parsed["explanation"]).strip(),
                subject_code=row.subject_code,
                source_text=chunk.text,
                math_check_expression=parsed.get("math_check_expression"),
            )

            # Atomic persistence: MCQQuestion + QuestionHistory + unique MCQDraftBatchSlot + progress
            try:
                q = MCQQuestion(
                    id=str(uuid.uuid4()),
                    topic_id=row.topic_id,
                    question_text=stem,
                    option_a=str(parsed["option_a"]).strip(),
                    option_b=str(parsed["option_b"]).strip(),
                    option_c=str(parsed["option_c"]).strip(),
                    option_d=str(parsed["option_d"]).strip(),
                    correct_option=OptionKey[correct_opt],
                    explanation=str(parsed["explanation"]).strip(),
                    difficulty=diff_enum,
                    source_content_id=chunk.source_content_id,
                    generation_model=row.generation_model,
                    generation_version=gen_ver,
                    status=QuestionStatus.DRAFT,
                    language=row.language,
                    learning_objective=str(parsed.get("concept_title") or chunk.topic_title or "").strip() or None,
                    formal_assessment_eligible=False,
                )
                self.db.add(q)
                self.db.flush()

                citation = chunk.to_citation()
                self.db.add(
                    QuestionHistory(
                        id=str(uuid.uuid4()),
                        question_id=q.id,
                        normalized_question_text=_normalize_stem(stem),
                        text_hash=s_hash,
                        generation_metadata={
                            "generation_batch_id": row.id,
                            "generation_model": row.generation_model,
                            "generation_version": gen_ver,
                            "intended_difficulty": diff_key,
                            "difficulty_is_empirically_calibrated": False,
                            "citation": citation,
                            "source_fingerprint": citation.get("source_fingerprint"),
                            "math_check_expression": parsed.get("math_check_expression"),
                            "validation_outcome": sci_res.outcome,
                            "validation_warnings": list(sci_res.warnings),
                            "validation_errors": list(sci_res.errors),
                            "validation_checks": dict(sci_res.checks),
                            "review_history": [],
                        },
                    )
                )
                self.db.add(
                    MCQDraftBatchSlot(
                        id=str(uuid.uuid4()),
                        batch_id=row.id,
                        slot_index=slot_idx,
                        question_id=q.id,
                        worker_id=worker_id,
                    )
                )

                # Re-verify ownership inside same transaction before updating batch progress
                now_chk = _utc_now()
                owned = (
                    self.db.query(MCQDraftBatch)
                    .filter(
                        MCQDraftBatch.id == row.id,
                        MCQDraftBatch.status == BatchDraftStatus.RUNNING.value,
                        MCQDraftBatch.claimed_by == worker_id,
                        MCQDraftBatch.cancel_requested.is_(False),
                        MCQDraftBatch.lease_expires_at >= now_chk,
                    )
                    .update(
                        {
                            MCQDraftBatch.persisted_count: int(row.persisted_count or 0) + 1,
                            MCQDraftBatch.created_question_ids: created_ids + [q.id],
                            MCQDraftBatch.validation_passed_count: int(row.validation_passed_count or 0)
                            + (1 if sci_res.outcome == "VALIDATION_PASSED" else 0),
                            MCQDraftBatch.needs_review_count: int(row.needs_review_count or 0)
                            + (1 if sci_res.outcome == "NEEDS_EXPERT_REVIEW" else 0),
                            MCQDraftBatch.validation_failed_count: int(row.validation_failed_count or 0)
                            + (1 if sci_res.outcome == "VALIDATION_FAILED" else 0),
                        },
                        synchronize_session="fetch",
                    )
                )
                if owned != 1:
                    self.db.rollback()
                    self.db.refresh(row)
                    out = serialize_batch(row)
                    out["fenced_out"] = True
                    return out
                self.db.commit()
            except IntegrityError:
                self.db.rollback()
                existing_slots.add(slot_idx)
                self.db.refresh(row)
                continue

            seen_hashes.add(s_hash)
            seen_stems.append(s_toks)
            existing_slots.add(slot_idx)
            created_ids.append(q.id)

        # Finalize ONLY if this worker still owns the RUNNING batch
        self.db.refresh(row)
        if row.status != BatchDraftStatus.RUNNING.value or row.claimed_by != worker_id:
            out = serialize_batch(row)
            out["fenced_out"] = True
            return out
        if int(row.persisted_count or 0) == 0 and (
            int(row.error_count or 0) > 0 or int(row.duplicate_skipped_count or 0) > 0
        ):
            row.status = BatchDraftStatus.FAILED.value
            row.failure_reason = "NO_QUESTIONS_PERSISTED"
        elif int(row.error_count or 0) > 0 or int(row.duplicate_skipped_count or 0) > 0:
            row.status = BatchDraftStatus.PARTIAL_FAILURE.value
        else:
            row.status = BatchDraftStatus.COMPLETED.value
        row.claimed_by = None
        row.lease_expires_at = None
        row.finished_at = _utc_now()
        row.errors = list(errors)
        row.created_question_ids = list(created_ids)
        self.db.commit()
        self.db.refresh(row)
        return serialize_batch(row)

    def run_batch(
        self,
        request: BatchDraftRequest,
        *,
        created_by: str,
        llm_runner: LLMRunner,
        worker_id: str = "inline-worker",
        cancel_check: Optional[Callable[[int], bool]] = None,
    ) -> Dict[str, Any]:
        """Create and execute a durable batch (preserving EI-4B API signature)."""
        handle, is_existing = self.create_batch(request, created_by=created_by)
        if is_existing:
            existing_dict = handle.to_dict()
            if existing_dict["status"] in TERMINAL_BATCH_STATUSES:
                existing_dict["idempotent_replay"] = True
                return existing_dict
        return self.execute_batch(
            handle.batch_id,
            worker_id=worker_id,
            llm_runner=llm_runner,
            cancel_check=cancel_check,
        )


def build_question_validation_payload(q: MCQQuestion, db: Session) -> Dict[str, Any]:
    hist = db.query(QuestionHistory).filter(QuestionHistory.question_id == q.id).first()
    meta = dict(hist.generation_metadata or {}) if hist and isinstance(hist.generation_metadata, dict) else {}
    return {
        "generation_batch_id": meta.get("generation_batch_id"),
        "generation_model": meta.get("generation_model") or q.generation_model,
        "intended_difficulty": meta.get("intended_difficulty"),
        "citation": meta.get("citation"),
        "source_fingerprint": meta.get("source_fingerprint"),
        "math_check_expression": meta.get("math_check_expression"),
        "validation_outcome": meta.get("validation_outcome"),
        "validation_warnings": list(meta.get("validation_warnings") or []),
        "validation_errors": list(meta.get("validation_errors") or []),
        "validation_checks": dict(meta.get("validation_checks") or {}),
        "review_history": list(meta.get("review_history") or []),
        "content_fingerprint": AcademicReviewService.mcq_content_fingerprint(q),
    }
