"""
Unified Chapter & Combined-Chapter Examination Service (Sprint 1 — Batches 2 & 5).

Reuses CompetitiveAssessmentSession, CompetitiveAssessmentResponse,
CompetitiveScoringEngine, and EventRecorderService without introducing a
redundant assessment table.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence
import uuid

from sqlalchemy.orm import Session

from backend.app.domain.enums import EventType, QuestionStatus
from backend.app.domain.marking_policies import (
    UnresolvedMarkingPolicyError,
    evaluate_question_with_policy,
    resolve_marking_policy,
    validate_policy_for_paper,
)
from backend.app.domain.pyq_identity import (
    build_canonical_paper_identity,
    deduplicate_language_variants,
    detect_single_topic_fallback_ids,
    extract_subject_from_evidence,
    is_fallback_curriculum_mapping,
    is_question_publication_eligible,
    is_rights_cleared,
    sqlalchemy_publication_eligible_filters,
)
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import (
    CompetitiveAssessmentResponse,
    CompetitiveAssessmentSession,
    ExamPaper,
    Question,
)
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept
from backend.app.services.competitive_assessment_service import (
    LATENCY_GRACE_PERIOD_SECONDS,
    CompetitiveScoringEngine,
)


DIFFICULTY_BANDS = (
    "EASY",
    "EASY_MEDIUM",
    "MEDIUM",
    "MEDIUM_HARD",
    "HARD",
    "ADVANCED",
)
VALID_RESPONSE_STATUSES = {
    "UNANSWERED",
    "ANSWERED",
    "MARKED_FOR_REVIEW",
    "ANSWERED_AND_MARKED",
}


class InsufficientQuestionCapacityError(ValueError):
    def __init__(self, message: str, diagnostics: Dict[str, Any]):
        super().__init__(message)
        self.diagnostics = diagnostics


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _normalize_difficulty_band(raw: Any) -> str:
    val = str(getattr(raw, "value", raw) or "MEDIUM").strip().upper()
    if val in DIFFICULTY_BANDS:
        return val
    return "MEDIUM"


class ChapterExamService:
    """Blueprint-driven chapter, combined-chapter, and full-subject CBT service."""

    MIN_EVIDENCE_ITEMS_FOR_WEAKNESS = 3

    def __init__(self, db: Session):
        self.db = db

    def _collect_eligible_pool(
        self,
        *,
        chapter_ids: Sequence[str],
        student_id: str,
    ) -> Dict[str, Any]:
        topics = self.db.query(Topic).filter(Topic.chapter_id.in_(list(chapter_ids))).all()
        topic_ids = [t.id for t in topics]
        topic_map = {t.id: t for t in topics}
        ch_map = {
            c.id: c
            for c in self.db.query(Chapter).filter(Chapter.id.in_(list(chapter_ids))).all()
        }
        subj_map = {
            s.id: s
            for s in self.db.query(Subject).filter(Subject.id.in_([c.subject_id for c in ch_map.values()])).all()
        }

        if not topic_ids:
            return {"candidates": [], "unseen": [], "seen_ids": set(), "chapter_counts": {}}

        # Prior student exposure from CompetitiveAssessmentResponse
        seen_ids = {
            r[0]
            for r in self.db.query(CompetitiveAssessmentResponse.question_id)
            .join(
                CompetitiveAssessmentSession,
                CompetitiveAssessmentSession.id == CompetitiveAssessmentResponse.session_id,
            )
            .filter(CompetitiveAssessmentSession.student_id == student_id)
            .all()
        }

        candidates: List[Dict[str, Any]] = []
        chapter_counts: Dict[str, Dict[str, int]] = {
            cid: {"eligible_total": 0, "unseen_available": 0} for cid in chapter_ids
        }

        # 1. Competitive Question records (fail-closed: verified + clean + approved + rights-cleared)
        comp_qs = (
            self.db.query(Question)
            .filter(
                Question.topic_id.in_(topic_ids),
                *sqlalchemy_publication_eligible_filters(Question),
            )
            .order_by(Question.created_at.asc(), Question.id.asc())
            .all()
        )
        for q in comp_qs:
            tp = topic_map.get(q.topic_id)
            ch = ch_map.get(tp.chapter_id) if tp else None
            su = subj_map.get(ch.subject_id) if ch else None
            is_unseen = q.id not in seen_ids
            if ch and ch.id in chapter_counts:
                chapter_counts[ch.id]["eligible_total"] += 1
                if is_unseen:
                    chapter_counts[ch.id]["unseen_available"] += 1
            candidates.append(
                {
                    "question_id": q.id,
                    "source_model": "Question",
                    "question_type": q.question_type,
                    "question_text": q.question_text,
                    "diagram_asset_url": q.diagram_asset_url,
                    "options": [
                        {
                            "option_key": o.option_key,
                            "option_text": o.option_text,
                            "diagram_asset_url": o.diagram_asset_url,
                        }
                        for o in q.options
                    ],
                    "topic_id": q.topic_id,
                    "topic_title": tp.title if tp else "General",
                    "chapter_id": ch.id if ch else None,
                    "chapter_title": ch.title if ch else "Unknown",
                    "subject_name": su.name if su else "Science",
                    "is_unseen": is_unseen,
                    "_difficulty_band": _normalize_difficulty_band(q.difficulty_tier),
                    "_correct_answer_raw": q.correct_answer_raw,
                    "_correct_options": [o.option_key for o in q.options if o.is_correct],
                    "_min_val": q.numerical_min_val,
                    "_max_val": q.numerical_max_val,
                    "_epsilon": q.numerical_tolerance_epsilon,
                    "_solution": q.solution_text,
                    "_ncert_citation": q.ncert_citation,
                    "_evaluation_policy": q.evaluation_policy,
                    "_scoring_policy_version": q.scoring_policy_version,
                    "_official_status": q.official_status,
                }
            )

        # 2. Approved/Published MCQQuestion records (or isolated dev-demo fixture when explicitly enabled)
        from sqlalchemy import or_, and_
        from backend.app.core.config import settings as _app_settings

        mcq_status_cond = MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED])
        if _app_settings.ALLOW_DEV_DEMO_FIXTURES:
            mcq_status_cond = or_(
                mcq_status_cond,
                and_(
                    MCQQuestion.status == QuestionStatus.DRAFT,
                    MCQQuestion.generation_version == "dev-demo-fixture-v1",
                ),
            )
        mcq_qs = (
            self.db.query(MCQQuestion)
            .filter(
                MCQQuestion.topic_id.in_(topic_ids),
                mcq_status_cond,
            )
            .order_by(MCQQuestion.created_at.asc(), MCQQuestion.id.asc())
            .all()
        )
        for m in mcq_qs:
            tp = topic_map.get(m.topic_id)
            ch = ch_map.get(tp.chapter_id) if tp else None
            su = subj_map.get(ch.subject_id) if ch else None
            is_unseen = m.id not in seen_ids
            if ch and ch.id in chapter_counts:
                chapter_counts[ch.id]["eligible_total"] += 1
                if is_unseen:
                    chapter_counts[ch.id]["unseen_available"] += 1
            corr_key = m.correct_option.value if hasattr(m.correct_option, "value") else str(m.correct_option)
            candidates.append(
                {
                    "question_id": m.id,
                    "source_model": "MCQQuestion",
                    "question_type": "SCQ",
                    "question_text": m.question_text,
                    "diagram_asset_url": None,
                    "options": [
                        {"option_key": "A", "option_text": m.option_a, "diagram_asset_url": None},
                        {"option_key": "B", "option_text": m.option_b, "diagram_asset_url": None},
                        {"option_key": "C", "option_text": m.option_c, "diagram_asset_url": None},
                        {"option_key": "D", "option_text": m.option_d, "diagram_asset_url": None},
                    ],
                    "topic_id": m.topic_id,
                    "topic_title": tp.title if tp else "General",
                    "chapter_id": ch.id if ch else None,
                    "chapter_title": ch.title if ch else "Unknown",
                    "subject_name": su.name if su else "Science",
                    "is_unseen": is_unseen,
                    "_difficulty_band": _normalize_difficulty_band(m.difficulty),
                    "_correct_answer_raw": corr_key,
                    "_correct_options": [corr_key],
                    "_min_val": None,
                    "_max_val": None,
                    "_epsilon": None,
                    "_solution": m.explanation,
                    "_ncert_citation": None,
                }
            )

        unseen = [c for c in candidates if c["is_unseen"]]
        return {
            "candidates": candidates,
            "unseen": unseen,
            "seen_ids": seen_ids,
            "chapter_counts": chapter_counts,
        }

    def check_availability(self, *, chapter_ids: Sequence[str], student_id: str) -> Dict[str, Any]:
        pool = self._collect_eligible_pool(chapter_ids=chapter_ids, student_id=student_id)
        return {
            "chapter_ids": list(chapter_ids),
            "eligible_total": len(pool["candidates"]),
            "unseen_available": len(pool["unseen"]),
            "chapter_breakdown": pool["chapter_counts"],
        }

    @staticmethod
    def _compose_exposure_aware_selection(
        candidates: List[Dict[str, Any]],
        question_count: int,
    ) -> List[Dict[str, Any]]:
        """
        Select and order items with template/chapter diversity and hidden progressive
        difficulty (EASY -> ADVANCED) without ever exposing difficulty bands to clients.
        """
        diff_rank = {b: idx for idx, b in enumerate(DIFFICULTY_BANDS)}
        # Interleave across chapters/topics first so combined-chapter tests cover multiple chapters
        buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for c in candidates:
            key = str(c.get("chapter_id") or c.get("topic_id") or "default")
            buckets[key].append(c)

        diverse: List[Dict[str, Any]] = []
        bucket_keys = sorted(buckets.keys())
        while len(diverse) < question_count and any(buckets.values()):
            for k in bucket_keys:
                if buckets[k] and len(diverse) < question_count:
                    diverse.append(buckets[k].pop(0))

        diverse.sort(key=lambda c: diff_rank.get(c.get("_difficulty_band", "MEDIUM"), 2))
        return diverse

    def start_exam(
        self,
        *,
        student_id: str,
        exam_code: str = "NCERT_CHAPTER",
        mode: str = "SINGLE_CHAPTER",
        chapter_ids: Sequence[str],
        question_count: int = 10,
        duration_minutes: int = 30,
        allow_repeat: bool = False,
        paper_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not chapter_ids:
            if mode == "WEAK_CONCEPT":
                from backend.app.models import TopicPerformance
                weak_rows = (
                    self.db.query(Topic.chapter_id)
                    .join(TopicPerformance, TopicPerformance.topic_id == Topic.id)
                    .filter(TopicPerformance.student_id == student_id, TopicPerformance.accuracy < 60.0)
                    .distinct()
                    .all()
                )
                if not weak_rows:
                    weak_rows = (
                        self.db.query(Topic.chapter_id)
                        .join(TopicPerformance, TopicPerformance.topic_id == Topic.id)
                        .filter(TopicPerformance.student_id == student_id)
                        .distinct()
                        .all()
                    )
                chapter_ids = [r[0] for r in weak_rows]
            elif mode == "FULL_MOCK":
                subj_filter = (
                    ("Physics", "Chemistry", "Biology")
                    if exam_code.upper().startswith("NEET")
                    else ("Physics", "Chemistry", "Mathematics")
                )
                ch_rows = (
                    self.db.query(Chapter.id)
                    .join(Subject, Chapter.subject_id == Subject.id)
                    .join(Standard, Subject.standard_id == Standard.id)
                    .filter(
                        Standard.grade_number.in_([11, 12]),
                        Standard.is_active.is_(True),
                        Subject.name.in_(subj_filter),
                    )
                    .all()
                )
                chapter_ids = [r[0] for r in ch_rows]
            if not chapter_ids:
                raise ValueError("At least one chapter_id must be selected.")

        pool = self._collect_eligible_pool(chapter_ids=chapter_ids, student_id=student_id)
        unseen = pool["unseen"]
        all_candidates = pool["candidates"]

        if len(unseen) >= question_count:
            selected = self._compose_exposure_aware_selection(unseen, question_count)
            freshness_note = "ALL_FRESH_UNSEEN"
        elif allow_repeat and len(all_candidates) >= question_count:
            seen_part = [c for c in all_candidates if not c["is_unseen"]]
            selected = self._compose_exposure_aware_selection(unseen + seen_part, question_count)
            freshness_note = "MIXED_WITH_PRIOR_EXPOSURE"
        else:
            raise InsufficientQuestionCapacityError(
                (
                    f"Insufficient eligible questions: requested {question_count}, "
                    f"unseen={len(unseen)}, eligible_total={len(all_candidates)}."
                ),
                diagnostics={
                    "requested": question_count,
                    "unseen_available": len(unseen),
                    "eligible_total": len(all_candidates),
                    "allow_repeat": allow_repeat,
                    "chapter_breakdown": pool["chapter_counts"],
                },
            )

        now = datetime.now(timezone.utc)
        duration_seconds = duration_minutes * 60
        expires_at = now + timedelta(seconds=duration_seconds)
        session_id = str(uuid.uuid4())

        snapshot: List[Dict[str, Any]] = []
        for idx, item in enumerate(selected, start=1):
            snap = dict(item)
            snap["order"] = idx
            snapshot.append(snap)

        session = CompetitiveAssessmentSession(
            id=session_id,
            student_id=student_id,
            exam_code=exam_code,
            mode=mode,
            chapter_id=chapter_ids[0] if len(chapter_ids) == 1 else None,
            paper_id=paper_id,
            started_at=now,
            expires_at=expires_at,
            duration_seconds=duration_seconds,
            status="IN_PROGRESS",
            question_snapshot=snapshot,
        )
        self.db.add(session)
        for q in snapshot:
            self.db.add(
                CompetitiveAssessmentResponse(
                    session_id=session_id,
                    question_id=q["question_id"],
                    question_order=q["order"],
                    selected_options=[],
                    status="UNANSWERED",
                    time_spent_seconds=0,
                )
            )
        self.db.commit()
        self.db.refresh(session)

        payload = self.format_client_session(session)
        payload["freshness_note"] = freshness_note
        payload["selected_chapter_ids"] = list(chapter_ids)
        return payload

    def get_session_for_student(self, session_id: str) -> CompetitiveAssessmentSession:
        sess = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(CompetitiveAssessmentSession.id == session_id)
            .first()
        )
        if not sess:
            raise ValueError("Exam session not found.")
        return sess

    def finalize_if_expired(self, session: CompetitiveAssessmentSession) -> bool:
        """Auto-finalize an IN_PROGRESS session whose server deadline + grace period has passed."""
        if session.status != "IN_PROGRESS":
            return False
        now = datetime.now(timezone.utc)
        expires = _ensure_utc(session.expires_at)
        if now > expires + timedelta(seconds=LATENCY_GRACE_PERIOD_SECONDS):
            self.submit_exam(session.id, auto_timed_out=True)
            self.db.refresh(session)
            return True
        return False

    def format_client_session(self, session: CompetitiveAssessmentSession) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        expires = _ensure_utc(session.expires_at)
        remaining = max(0, int((expires - now).total_seconds())) if session.status == "IN_PROGRESS" else 0

        # Auto-finalize if expired beyond grace period
        if self.finalize_if_expired(session):
            return self.get_exam_results(session.id)

        resp_map = {
            r.question_id: r
            for r in self.db.query(CompetitiveAssessmentResponse)
            .filter(CompetitiveAssessmentResponse.session_id == session.id)
            .all()
        }

        # Strip ALL secret/internal fields (_correct_*, _solution, _difficulty_band, etc.)
        public_questions = []
        for q in session.question_snapshot:
            r = resp_map.get(q["question_id"])
            public_questions.append(
                {
                    "question_id": q["question_id"],
                    "order": q["order"],
                    "question_type": q["question_type"],
                    "question_text": q["question_text"],
                    "diagram_asset_url": q.get("diagram_asset_url"),
                    "options": q["options"],
                    "topic_id": q.get("topic_id"),
                    "topic_title": q.get("topic_title"),
                    "chapter_id": q.get("chapter_id"),
                    "chapter_title": q.get("chapter_title"),
                    "subject_name": q.get("subject_name"),
                    "saved_response": {
                        "selected_options": r.selected_options if r else [],
                        "numerical_value": r.numerical_value if r else None,
                        "status": r.status if r else "UNANSWERED",
                        "time_spent_seconds": r.time_spent_seconds if r else 0,
                    },
                }
            )

        return {
            "session_id": session.id,
            "exam_code": session.exam_code,
            "mode": session.mode,
            "status": session.status,
            "started_at": _ensure_utc(session.started_at).isoformat(),
            "expires_at": expires.isoformat(),
            "duration_seconds": session.duration_seconds,
            "time_remaining_seconds": remaining,
            "total_questions": len(public_questions),
            "questions": public_questions,
        }

    def save_response(
        self,
        *,
        session_id: str,
        question_id: str,
        selected_options: Optional[List[str]] = None,
        numerical_value: Optional[float] = None,
        status: str = "ANSWERED",
        time_spent_seconds: int = 0,
    ) -> Dict[str, Any]:
        sess = self.get_session_for_student(session_id)
        if sess.status != "IN_PROGRESS":
            raise ValueError(f"Cannot modify response: session status is {sess.status}.")

        now = datetime.now(timezone.utc)
        expires = _ensure_utc(sess.expires_at)
        is_strict = (
            sess.exam_code in {"JEE_MAIN", "JEE_ADVANCED", "NEET_UG"}
            or sess.mode == "ORIGINAL_PAPER_SIMULATION"
        )
        if is_strict and now > expires:
            raise ValueError("STRICT_DEADLINE_EXCEEDED: Examination answering deadline has passed.")
        if now > expires + timedelta(seconds=LATENCY_GRACE_PERIOD_SECONDS):
            self.submit_exam(session_id, auto_timed_out=True)
            raise ValueError("Examination deadline exceeded; session has been finalized.")

        if status not in VALID_RESPONSE_STATUSES:
            raise ValueError(f"Invalid response status '{status}'.")

        resp = (
            self.db.query(CompetitiveAssessmentResponse)
            .filter(
                CompetitiveAssessmentResponse.session_id == session_id,
                CompetitiveAssessmentResponse.question_id == question_id,
            )
            .first()
        )
        if not resp:
            raise ValueError("Question not assigned to this exam session.")

        resp.selected_options = [s.strip().upper() for s in (selected_options or []) if s]
        resp.numerical_value = numerical_value
        resp.status = status
        resp.time_spent_seconds = max(0, int(time_spent_seconds))
        self.db.commit()
        return {
            "success": True,
            "session_id": session_id,
            "question_id": question_id,
            "status": resp.status,
            "selected_options": resp.selected_options,
            "numerical_value": resp.numerical_value,
            "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        }

    def _evaluate_question_response(
        self,
        q: Dict[str, Any],
        r: Optional[CompetitiveAssessmentResponse],
        exam_code: str,
    ) -> tuple[float, bool, bool]:
        """Evaluate a single snapshot question against a saved response."""
        sel_opts = (r.selected_options or []) if r else []
        num_val = r.numerical_value if r else None
        has_answer = bool(sel_opts) or (num_val is not None)
        pol_ver = q.get("_scoring_policy_version")
        eval_pol = q.get("_evaluation_policy")
        if pol_ver is not None or (eval_pol and str(eval_pol).upper() not in ("", "UNRESOLVED_POLICY")):
            policy = resolve_marking_policy(pol_ver or eval_pol, require_verified=True)
            pts, is_corr, attempted, _outcome = evaluate_question_with_policy(
                policy=policy,
                question_type=q["question_type"],
                selected_options=sel_opts if (r and r.status != "UNANSWERED") else [],
                numerical_value=num_val if (r and r.status != "UNANSWERED") else None,
                correct_answer_raw=q.get("_correct_answer_raw"),
                correct_options=q.get("_correct_options", []),
                min_val=q.get("_min_val"),
                max_val=q.get("_max_val"),
                epsilon=q.get("_epsilon"),
                official_status=q.get("_official_status"),
                evaluation_policy=eval_pol,
            )
            return pts, is_corr, attempted

        if not has_answer or (r and r.status == "UNANSWERED"):
            return 0.0, False, False

        qtype = q["question_type"]
        if qtype == "SCQ":
            pts, is_corr = CompetitiveScoringEngine.evaluate_scq(
                sel_opts[0] if sel_opts else None,
                q.get("_correct_answer_raw"),
                exam_code=exam_code,
            )
        elif qtype in ("MCQ_MULTIPLE", "MCQ_MULTI"):
            pts, is_corr = CompetitiveScoringEngine.evaluate_mcq_multi_jee_advanced(
                sel_opts, q.get("_correct_options", [])
            )
        elif qtype in ("MATCHING", "MATCH"):
            pts, is_corr = CompetitiveScoringEngine.evaluate_matching(
                sel_opts[0] if sel_opts else None,
                q.get("_correct_answer_raw"),
            )
        else:
            pts, is_corr = CompetitiveScoringEngine.evaluate_numerical(
                num_val,
                q.get("_min_val"),
                q.get("_max_val"),
                epsilon=q.get("_epsilon"),
                exam_code=exam_code,
            )
        return pts, is_corr, True

    def submit_exam(self, session_id: str, *, auto_timed_out: bool = False) -> Dict[str, Any]:
        sess = self.get_session_for_student(session_id)
        if sess.status in ("SUBMITTED", "EXPIRED"):
            return self.get_exam_results(session_id)

        now = datetime.now(timezone.utc)
        responses = {
            r.question_id: r
            for r in self.db.query(CompetitiveAssessmentResponse)
            .filter(CompetitiveAssessmentResponse.session_id == session_id)
            .all()
        }

        total_score = 0.0
        max_score = 0.0
        correct_count = 0
        incorrect_count = 0
        unattempted_count = 0

        eval_by_qid: Dict[str, bool] = {}

        for q in sess.question_snapshot:
            qid = q["question_id"]
            r = responses.get(qid)
            max_pts = 4.0 if sess.exam_code != "JEE_ADVANCED" else 3.0
            max_score += max_pts

            pts, is_corr, attempted = self._evaluate_question_response(q, r, sess.exam_code)
            eval_by_qid[qid] = is_corr
            if not attempted:
                unattempted_count += 1
                continue

            total_score += pts
            if is_corr:
                correct_count += 1
            else:
                incorrect_count += 1

        target_status = "EXPIRED" if auto_timed_out else "SUBMITTED"
        payload = {
            **(sess.submission_payload or {}),
            "submitted_at": now.isoformat(),
            "total_score": round(total_score, 2),
            "max_possible_score": round(max_score, 2),
            "correct_count": correct_count,
            "incorrect_count": incorrect_count,
            "unattempted_count": unattempted_count,
        }
        # Atomic conditional claim prevents duplicate scoring & duplicate LearningEvents
        # across concurrent workers on both SQLite and PostgreSQL.
        claimed = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.id == session_id,
                CompetitiveAssessmentSession.status == "IN_PROGRESS",
            )
            .update(
                {"status": target_status, "submission_payload": payload},
                synchronize_session=False,
            )
        )
        self.db.commit()
        if claimed == 0:
            self.db.expire_all()
            return self.get_exam_results(session_id)
        self.db.refresh(sess)

        # Record ordinary LearningEvents (strictly separate from longitudinal R4 ground truth)
        from backend.app.services.event_recorder import EventRecorderService

        recorder = EventRecorderService
        for q in sess.question_snapshot:
            qid = q["question_id"]
            tp_id = q.get("topic_id")
            r = responses.get(qid)
            if not tp_id or not r:
                continue
            has_answer = bool(r.selected_options) or (r.numerical_value is not None)
            if not has_answer or r.status == "UNANSWERED":
                continue
            is_corr = eval_by_qid.get(qid, False)
            try:
                recorder.record_event(
                    db=self.db,
                    student_id=sess.student_id,
                    topic_id=tp_id,
                    event_type=EventType.MCQ_ATTEMPT,
                    correctness=is_corr,
                    score=100.0 if is_corr else 0.0,
                    response_time_ms=int((r.time_spent_seconds or 0) * 1000),
                    session_id=sess.id,
                    hint_used=None,
                    idempotency_key=f"chapter_exam:{sess.id}:{qid}",
                    event_metadata={
                        "source": "sprint1_chapter_exam",
                        "exam_code": sess.exam_code,
                        "hint_telemetry_available": False,
                    },
                    auto_commit=True,
                )
            except Exception:
                pass

        return self.get_exam_results(session_id)

    @classmethod
    def finalize_expired_sessions_batch(cls, db: Session, *, batch_size: int = 50) -> Dict[str, Any]:
        """
        Unattended, restart-safe, bounded finalization sweep for expired IN_PROGRESS sessions.
        Safe across concurrent workers via atomic conditional status claim in submit_exam.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=LATENCY_GRACE_PERIOD_SECONDS)
        expired_sessions = (
            db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.status == "IN_PROGRESS",
                CompetitiveAssessmentSession.expires_at <= cutoff,
            )
            .order_by(CompetitiveAssessmentSession.expires_at.asc())
            .limit(batch_size)
            .all()
        )
        svc = cls(db)
        finalized_ids: List[str] = []
        for s in expired_sessions:
            res = svc.submit_exam(s.id, auto_timed_out=True)
            if res.get("status") == "EXPIRED":
                finalized_ids.append(s.id)
        return {"checked": len(expired_sessions), "finalized_count": len(finalized_ids), "finalized_ids": finalized_ids}

    def get_exam_results(self, session_id: str) -> Dict[str, Any]:
        sess = self.get_session_for_student(session_id)
        if sess.status == "IN_PROGRESS":
            if not self.finalize_if_expired(sess):
                raise ValueError("Results are unavailable until the examination is submitted.")

        responses = {
            r.question_id: r
            for r in self.db.query(CompetitiveAssessmentResponse)
            .filter(CompetitiveAssessmentResponse.session_id == session_id)
            .all()
        }

        ch_stats: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"chapter_id": None, "chapter_title": "Unknown", "attempted": 0, "correct": 0}
        )
        concept_stats: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"topic_id": None, "concept_title": "Unknown", "attempted": 0, "correct": 0}
        )
        total_time_s = 0
        review_items = []

        # Lookup CurriculumConcept titles where mapped
        topic_ids = [q["topic_id"] for q in sess.question_snapshot if q.get("topic_id")]
        concepts_by_topic = {
            c.topic_id: c.title
            for c in self.db.query(CurriculumConcept).filter(CurriculumConcept.topic_id.in_(topic_ids)).all()
        } if topic_ids else {}

        for q in sess.question_snapshot:
            qid = q["question_id"]
            r = responses.get(qid)
            sel = (r.selected_options or []) if r else []
            num_v = r.numerical_value if r else None
            pts, is_corr, attempted = self._evaluate_question_response(q, r, sess.exam_code)
            total_time_s += (r.time_spent_seconds or 0) if r else 0

            cid = q.get("chapter_id") or "unassigned"
            ch_stats[cid]["chapter_id"] = q.get("chapter_id")
            ch_stats[cid]["chapter_title"] = q.get("chapter_title") or "Unknown"
            if attempted:
                ch_stats[cid]["attempted"] += 1
                if is_corr:
                    ch_stats[cid]["correct"] += 1

            tid = q.get("topic_id")
            if tid:
                concept_stats[tid]["topic_id"] = tid
                concept_stats[tid]["concept_title"] = concepts_by_topic.get(tid) or q.get("topic_title") or "Topic"
                if attempted:
                    concept_stats[tid]["attempted"] += 1
                    if is_corr:
                        concept_stats[tid]["correct"] += 1

            review_items.append(
                {
                    "order": q["order"],
                    "question_id": qid,
                    "question_text": q["question_text"],
                    "options": q["options"],
                    "chapter_title": q.get("chapter_title"),
                    "topic_title": q.get("topic_title"),
                    "selected_options": sel,
                    "numerical_value": num_v,
                    "correct_answer": q.get("_correct_answer_raw"),
                    "is_correct": is_corr,
                    "points_awarded": round(pts, 2),
                    "solution": q.get("_solution"),
                    "ncert_citation": q.get("_ncert_citation"),
                }
            )

        chapter_performance = []
        recommendations = []
        for entry in ch_stats.values():
            att = entry["attempted"]
            acc = round(entry["correct"] / att, 4) if att > 0 else None
            if att < self.MIN_EVIDENCE_ITEMS_FOR_WEAKNESS:
                ev_status = "INSUFFICIENT_EVIDENCE"
            elif acc is not None and acc < 0.60:
                ev_status = "NEEDS_PRACTICE"
                if entry["chapter_id"]:
                    recommendations.append(
                        f"Practice more questions in '{entry['chapter_title']}' (observed {entry['correct']}/{att} correct)."
                    )
            else:
                ev_status = "ADEQUATE_OBSERVED_PERFORMANCE"
            chapter_performance.append(
                {
                    **entry,
                    "accuracy": acc,
                    "evidence_status": ev_status,
                }
            )

        concept_performance = []
        for entry in concept_stats.values():
            att = entry["attempted"]
            acc = round(entry["correct"] / att, 4) if att > 0 else None
            ev_status = (
                "INSUFFICIENT_EVIDENCE"
                if att < self.MIN_EVIDENCE_ITEMS_FOR_WEAKNESS
                else ("NEEDS_PRACTICE" if (acc is not None and acc < 0.60) else "ADEQUATE_OBSERVED_PERFORMANCE")
            )
            concept_performance.append({**entry, "accuracy": acc, "evidence_status": ev_status})

        sub_meta = sess.submission_payload or {}
        correct_cnt = int(sub_meta.get("correct_count", sum(1 for item in review_items if item["is_correct"])))
        incorrect_cnt = int(
            sub_meta.get(
                "incorrect_count",
                sum(
                    1
                    for item in review_items
                    if (item["selected_options"] or item["numerical_value"] is not None)
                    and not item["is_correct"]
                ),
            )
        )
        unattempted_cnt = int(sub_meta.get("unattempted_count", len(review_items) - correct_cnt - incorrect_cnt))
        total_sc = float(sub_meta.get("total_score", sum(item["points_awarded"] for item in review_items)))
        max_sc = float(
            sub_meta.get(
                "max_possible_score",
                len(review_items) * (4.0 if sess.exam_code != "JEE_ADVANCED" else 3.0),
            )
        )
        attempted_total = correct_cnt + incorrect_cnt
        return {
            "session_id": sess.id,
            "status": sess.status,
            "exam_code": sess.exam_code,
            "mode": sess.mode,
            "submitted_at": sub_meta.get("submitted_at"),
            "total_score": round(total_sc, 2),
            "max_possible_score": round(max_sc, 2),
            "correct_count": correct_cnt,
            "incorrect_count": incorrect_cnt,
            "unattempted_count": unattempted_cnt,
            "accuracy": round(correct_cnt / attempted_total, 4) if attempted_total > 0 else None,
            "time_consumed_seconds": total_time_s,
            "chapter_performance": chapter_performance,
            "concept_performance": concept_performance,
            "recommendations": recommendations,
            "question_review": review_items,
            "analytics_note": "Observed examination performance only; not a calibrated mastery or forgetting probability.",
        }

    def get_pyq_papers_catalog(self, *, exam_family: Optional[str] = None) -> Dict[str, Any]:
        """Return 2015–2026 PYQ paper inventory merged with live DB verified question counts."""
        from backend.app.services.pyq_manifest_service import build_granular_pyq_manifest

        manifest = build_granular_pyq_manifest(output_path=None)
        papers_by_ident = {p.paper_identifier: p for p in self.db.query(ExamPaper).all()}

        out: List[Dict[str, Any]] = []
        for rec in manifest["records"]:
            if exam_family and rec["exam_family"] != exam_family:
                continue
            # Match DB paper_identifier (e.g. NEET_2021_M4 or record_id)
            db_paper = papers_by_ident.get(rec["record_id"])
            if not db_paper and rec["exam_family"] == "NEET_UG" and rec["year"] == 2021:
                db_paper = papers_by_ident.get("NEET_2021_M4")

            verified_cnt = 0
            rights_pending_cnt = 0
            review_pending_cnt = 0
            paper_ident = db_paper.paper_identifier if db_paper else rec["record_id"]
            if db_paper:
                verified_cnt = (
                    self.db.query(Question)
                    .filter(
                        Question.exam_paper_id == db_paper.id,
                        *sqlalchemy_publication_eligible_filters(Question),
                    )
                    .count()
                )
                key_verified_qs = (
                    self.db.query(Question.rights_status)
                    .filter(
                        Question.exam_paper_id == db_paper.id,
                        Question.answer_verification_status == "VERIFIED",
                        Question.eligibility_for_scoring == "ELIGIBLE_FOR_SCORING",
                        Question.quarantine_status == "CLEAN",
                    )
                    .all()
                )
                rights_pending_cnt = sum(1 for (rs,) in key_verified_qs if not is_rights_cleared(rs))
                review_pending_cnt = (
                    self.db.query(Question)
                    .filter(
                        Question.exam_paper_id == db_paper.id,
                        Question.answer_verification_status != "VERIFIED",
                    )
                    .count()
                )

            expected = rec.get("expected_question_count") or (db_paper.total_questions if db_paper else None)
            if db_paper and verified_cnt > 0 and expected and verified_cnt >= expected:
                avail = "COMPLETE_VERIFIED"
            elif db_paper and verified_cnt > 0:
                avail = "PARTIALLY_VERIFIED"
            else:
                avail = rec["availability_status"]

            sim_eligible = bool(
                avail == "COMPLETE_VERIFIED"
                and rec.get("official_answer_key_verified")
                and verified_cnt > 0
            )
            out.append(
                {
                    **rec,
                    "paper_identifier": paper_ident,
                    "availability_status": avail,
                    "verified_question_count": verified_cnt,
                    "rights_pending_count": rights_pending_cnt,
                    "review_pending_count": review_pending_cnt,
                    "simulation_eligible": sim_eligible,
                }
            )

        return {"summary": manifest["summary"], "papers": out}

    def get_unified_pyq_catalogue(
        self,
        *,
        is_privileged: bool = False,
        exam_code: Optional[str] = None,
        year: Optional[int] = None,
        exam_date: Optional[str] = None,
        session: Optional[str] = None,
        shift: Optional[str] = None,
        paper: Optional[str] = None,
        language: Optional[str] = None,
        subject_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        question_type: Optional[str] = None,
        eligibility: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Dict[str, Any]:
        """
        Unified read-only PYQ catalogue (EI-7B.3).
        - Deduplicates EN/HI language variants without losing availability metadata
        - Separates availability, extraction, verification, curriculum mapping,
          marking-policy, and publication-rights statuses
        - Enforces role-based visibility: students never receive restricted question content,
          answers, restricted diagrams, or internal source PDF paths
        """
        from backend.app.services.pyq_manifest_service import build_granular_pyq_manifest

        page = max(1, int(page))
        page_size = min(100, max(1, int(page_size)))

        all_papers = self.db.query(ExamPaper).all()
        paper_map = {p.id: p for p in all_papers}
        all_qs = self.db.query(Question).all()
        fallback_topic_ids = detect_single_topic_fallback_ids(all_qs)

        topics_map = {t.id: t for t in self.db.query(Topic).all()}
        chapters_map = {c.id: c for c in self.db.query(Chapter).all()}
        subjects_map = {s.id: s for s in self.db.query(Subject).all()}

        # Build canonical paper-level entries from manifest (deduped across EN/HI variants)
        manifest = build_granular_pyq_manifest(output_path=None)
        paper_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for rec in manifest["records"]:
            cpid = build_canonical_paper_identity(
                exam_code=rec["exam_family"],
                exam_year=rec["year"],
                session=rec.get("session"),
                shift=rec.get("shift"),
                paper_code=rec.get("paper_code"),
                exam_date=rec.get("exam_date"),
            )
            paper_groups[cpid].append(rec)

        paper_items: List[Dict[str, Any]] = []
        for cpid, recs in sorted(paper_groups.items()):
            langs = sorted({str(r.get("language") or "EN").upper() for r in recs})
            primary = recs[0]
            avail = (
                "LOCAL_PDF_AVAILABLE"
                if any(r["availability_status"] != "MISSING_FROM_LOCAL_CORPUS" for r in recs)
                else "MISSING"
            )
            item: Dict[str, Any] = {
                "entry_kind": "PAPER_SLOT",
                "canonical_paper_id": cpid,
                "exam_code": primary["exam_family"],
                "year": primary["year"],
                "exam_date": primary.get("exam_date"),
                "session": primary.get("session"),
                "shift": primary.get("shift"),
                "paper": primary.get("paper_code"),
                "available_languages": langs,
                "availability_status": avail,
                "extraction_status": "NOT_EXTRACTED",
                "answer_verification_status": "VERIFIED" if any(r.get("official_answer_key_verified") for r in recs) else "UNVERIFIED",
                "curriculum_mapping_status": "UNMAPPED",
                "marking_policy_status": "UNVERIFIED_OR_PENDING",
                "publication_rights_status": "PENDING_LEGAL_REVIEW" if avail != "MISSING" else "NOT_ACQUIRED",
                "publication_eligible": False,
                "official_source_url": primary.get("source_url"),
            }
            if is_privileged:
                item["local_filenames"] = [r.get("local_filename") for r in recs if r.get("local_filename")]
            paper_items.append(item)

        # Build canonical question-level records (grouped for EN/HI variant preservation)
        q_raw_records: List[Dict[str, Any]] = []
        for q in all_qs:
            ep = paper_map.get(q.exam_paper_id)
            tp = topics_map.get(q.topic_id)
            ch = chapters_map.get(tp.chapter_id) if tp else None
            su = subjects_map.get(ch.subject_id) if ch else None
            ev_subj = extract_subject_from_evidence(q.official_status_evidence)
            is_unmapped = is_fallback_curriculum_mapping(
                q, tp, detected_fallback_topic_ids=fallback_topic_ids
            )
            pub_ok = is_question_publication_eligible(q)
            pol_id = q.scoring_policy_version or q.evaluation_policy
            pol_status = "UNVERIFIED_OR_PENDING"
            if pol_id:
                try:
                    pol = resolve_marking_policy(pol_id, require_verified=True)
                    validate_policy_for_paper(
                        pol,
                        exam_code=ep.exam_code if ep else "",
                        exam_year=ep.exam_year if ep else None,
                        question_type=q.question_type,
                    )
                    pol_status = "VERIFIED"
                except UnresolvedMarkingPolicyError:
                    pol_status = "UNVERIFIED_OR_PENDING"

            identity_resolved = bool(ep is not None and q.paper_question_number is not None)
            lang = "EN"
            if ep and "HI" in (ep.paper_identifier or "").upper():
                lang = "HI"

            if pub_ok:
                elig_bucket = "PUBLICATION_ELIGIBLE"
            elif q.answer_verification_status == "VERIFIED" and not is_rights_cleared(q.rights_status):
                elig_bucket = "KEY_VERIFIED_RIGHTS_PENDING"
            elif q.quarantine_status != "CLEAN":
                elig_bucket = "QUARANTINED"
            else:
                elig_bucket = "EXTRACTED_UNVERIFIED"

            rec: Dict[str, Any] = {
                "entry_kind": "QUESTION",
                "question_id": q.id,
                "exam_code": ep.exam_code if ep else "UNKNOWN",
                "year": ep.exam_year if ep else None,
                "exam_year": ep.exam_year if ep else 0,
                "exam_date": ep.exam_date.isoformat() if (ep and ep.exam_date) else None,
                "session": ep.session_or_shift if ep else None,
                "shift": ep.session_or_shift if ep else None,
                "paper": ep.paper_code if ep else None,
                "paper_code": ep.paper_code if ep else None,
                "language": lang,
                "subject_code": ev_subj or (su.name if su else "UNKNOWN"),
                "subject_id": None if is_unmapped else (su.id if su else None),
                "chapter_id": None if is_unmapped else (ch.id if ch else None),
                "topic_id": None if is_unmapped else q.topic_id,
                "section_code": q.question_type,
                "official_question_number": q.paper_question_number,
                "question_type": q.question_type,
                "identity_resolved": identity_resolved,
                "availability_status": "LOCAL_PDF_AVAILABLE" if ep else "UNKNOWN",
                "extraction_status": q.verification_status,
                "answer_verification_status": q.answer_verification_status,
                "curriculum_mapping_status": "UNMAPPED" if is_unmapped else "MAPPED",
                "marking_policy_id": pol_id,
                "marking_policy_status": pol_status,
                "publication_rights_status": q.rights_status,
                "publication_eligible": pub_ok,
                "eligibility_bucket": elig_bucket,
                "quarantine_status": q.quarantine_status,
            }
            # Role-based visibility: NEVER expose restricted stems, answers, diagrams, or internal paths to students
            if is_privileged:
                rec["question_text"] = q.question_text
                rec["correct_answer_raw"] = q.correct_answer_raw
                rec["diagram_asset_url"] = q.diagram_asset_url
                rec["source_pdf_path"] = ep.source_pdf_path if ep else None
            elif pub_ok:
                rec["question_text"] = q.question_text
                rec["diagram_asset_url"] = q.diagram_asset_url
            q_raw_records.append(rec)

        deduped_qs = deduplicate_language_variants(q_raw_records)
        unmapped_total = sum(1 for r in deduped_qs if r["curriculum_mapping_status"] == "UNMAPPED")
        unresolved_id_total = sum(1 for r in deduped_qs if not r["identity_resolved"])

        # Apply filters
        def _matches(r: Dict[str, Any]) -> bool:
            if exam_code and str(r.get("exam_code") or "").upper() != exam_code.upper():
                return False
            if year is not None and r.get("year") != year:
                return False
            if exam_date and r.get("exam_date") != exam_date:
                return False
            if session and session.lower() not in str(r.get("session") or "").lower():
                return False
            if shift and shift.lower() not in str(r.get("shift") or "").lower():
                return False
            if paper and paper.upper() not in str(r.get("paper") or "").upper():
                return False
            if language and language.upper() not in [x.upper() for x in (r.get("available_languages") or [r.get("language") or ""])]:
                return False
            if subject_id and r.get("subject_id") != subject_id:
                return False
            if chapter_id and r.get("chapter_id") != chapter_id:
                return False
            if topic_id and r.get("topic_id") != topic_id:
                return False
            if question_type and str(r.get("question_type") or "").upper() != question_type.upper():
                return False
            if eligibility:
                el = eligibility.upper()
                if el == "UNMAPPED" and r.get("curriculum_mapping_status") != "UNMAPPED":
                    return False
                if el == "MISSING" and r.get("availability_status") != "MISSING":
                    return False
                if el not in ("UNMAPPED", "MISSING") and r.get("eligibility_bucket") != el:
                    return False
            return True

        filtered_qs = [r for r in deduped_qs if _matches(r)]
        filtered_papers = [p for p in paper_items if _matches(p)]

        total_qs = len(filtered_qs)
        start = (page - 1) * page_size
        end = start + page_size
        # Strip nested raw variant payloads for students to guarantee zero hidden field leakage
        page_qs = []
        for r in filtered_qs[start:end]:
            clean = {k: v for k, v in r.items() if k != "variants"}
            clean["variant_count"] = len(r.get("variants") or [])
            page_qs.append(clean)

        return {
            "summary": {
                "total_paper_slots": len(filtered_papers),
                "total_unique_questions": total_qs,
                "unmapped_questions_total": unmapped_total,
                "unresolved_identity_questions_total": unresolved_id_total,
                "publication_eligible_count": sum(1 for r in filtered_qs if r["publication_eligible"]),
            },
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total_items": total_qs,
                "total_pages": max(1, (total_qs + page_size - 1) // page_size),
            },
            "papers": filtered_papers,
            "questions": page_qs,
        }

    def start_pyq_paper_session(
        self,
        *,
        student_id: str,
        paper_identifier: str,
        simulation: bool = False,
        question_count: Optional[int] = None,
        duration_minutes: int = 60,
    ) -> Dict[str, Any]:
        """
        Start either an authentic ORIGINAL_PAPER_SIMULATION (only when complete & verified,
        preserving original question order) or VERIFIED_PYQ_PRACTICE over verified items.
        """
        paper = self.db.query(ExamPaper).filter(ExamPaper.paper_identifier == paper_identifier).first()
        if not paper:
            raise ValueError(f"Paper '{paper_identifier}' is not ingested in the active database.")

        verified_qs = (
            self.db.query(Question)
            .filter(
                Question.exam_paper_id == paper.id,
                *sqlalchemy_publication_eligible_filters(Question),
            )
            .order_by(Question.paper_question_number.asc(), Question.id.asc())
            .all()
        )
        if not verified_qs:
            raise InsufficientQuestionCapacityError(
                f"Paper '{paper_identifier}' has 0 publication-eligible (verified & rights-cleared) questions.",
                diagnostics={"paper_identifier": paper_identifier, "verified_count": 0},
            )

        if simulation and len(verified_qs) < (paper.total_questions or 1):
            raise InsufficientQuestionCapacityError(
                (
                    f"Full original-paper simulation is unavailable for '{paper_identifier}': "
                    f"{len(verified_qs)}/{paper.total_questions} questions verified."
                ),
                diagnostics={
                    "paper_identifier": paper_identifier,
                    "verified_count": len(verified_qs),
                    "expected_total": paper.total_questions,
                },
            )

        selected_qs = verified_qs if simulation else verified_qs[: (question_count or len(verified_qs))]
        # Validate marking policies are bound to this exact paper/year/question_type BEFORE creating session
        policy_snapshots: Dict[str, Dict[str, Any]] = {}
        for q in selected_qs:
            pol_id = q.scoring_policy_version or q.evaluation_policy
            if pol_id and str(pol_id).upper() not in ("", "UNRESOLVED_POLICY"):
                pol = resolve_marking_policy(pol_id, require_verified=True)
                validate_policy_for_paper(
                    pol,
                    exam_code=paper.exam_code,
                    exam_year=paper.exam_year,
                    question_type=q.question_type,
                )
                policy_snapshots[pol.policy_id] = pol.to_snapshot()
        now = datetime.now(timezone.utc)
        duration_seconds = duration_minutes * 60
        expires_at = now + timedelta(seconds=duration_seconds)
        session_id = str(uuid.uuid4())

        snapshot: List[Dict[str, Any]] = []
        for idx, q in enumerate(selected_qs, start=1):
            opts = [
                {
                    "option_key": o.option_key,
                    "option_text": o.option_text,
                    "diagram_asset_url": o.diagram_asset_url,
                }
                for o in sorted(q.options, key=lambda x: x.sort_order)
            ]
            snapshot.append(
                {
                    "order": idx,
                    "paper_question_number": q.paper_question_number,
                    "question_id": q.id,
                    "source_model": "Question",
                    "question_type": q.question_type,
                    "question_text": q.question_text,
                    "diagram_asset_url": q.diagram_asset_url,
                    "options": opts,
                    "topic_id": q.topic_id,
                    "topic_title": q.topic.title if q.topic else "PYQ",
                    "chapter_id": q.topic.chapter_id if q.topic else None,
                    "chapter_title": q.topic.chapter.title if (q.topic and q.topic.chapter) else "Previous Year Paper",
                    "subject_name": paper.exam_code,
                    "_correct_answer_raw": q.correct_answer_raw,
                    "_correct_options": [o.option_key for o in q.options if o.is_correct],
                    "_min_val": q.numerical_min_val,
                    "_max_val": q.numerical_max_val,
                    "_epsilon": q.numerical_tolerance_epsilon,
                    "_solution": q.solution_text,
                    "_ncert_citation": q.ncert_citation or f"{paper.paper_identifier} Q{q.paper_question_number}",
                    "_evaluation_policy": q.evaluation_policy,
                    "_scoring_policy_version": q.scoring_policy_version,
                    "_official_status": q.official_status,
                }
            )

        sess = CompetitiveAssessmentSession(
            id=session_id,
            student_id=student_id,
            exam_code=paper.exam_code,
            mode="ORIGINAL_PAPER_SIMULATION" if simulation else "VERIFIED_PYQ_PRACTICE",
            paper_id=paper.id,
            started_at=now,
            expires_at=expires_at,
            duration_seconds=duration_seconds,
            status="IN_PROGRESS",
            question_snapshot=snapshot,
            submission_payload={"marking_policy_snapshots": policy_snapshots} if policy_snapshots else None,
        )
        self.db.add(sess)
        for snap in snapshot:
            self.db.add(
                CompetitiveAssessmentResponse(
                    session_id=session_id,
                    question_id=snap["question_id"],
                    question_order=snap["order"],
                    selected_options=[],
                    status="UNANSWERED",
                    time_spent_seconds=0,
                )
            )
        self.db.commit()
        self.db.refresh(sess)
        return self.format_client_session(sess)

    def get_concept_performance_map(
        self,
        *,
        student_id: str,
        allowed_grade_numbers: Sequence[int],
    ) -> Dict[str, Any]:
        """
        Build an evidence-based Concept Performance Map (Batch 8) from actual observed
        LearningEvents & verified PYQ counts. Never fabricates mastery or forgetting probabilities.
        """
        events = (
            self.db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == student_id,
                LearningEvent.topic_id.isnot(None),
            )
            .all()
        )
        obs_by_topic: Dict[str, Dict[str, int]] = defaultdict(lambda: {"attempts": 0, "correct": 0})
        for ev in events:
            if ev.correctness is None:
                continue
            obs_by_topic[ev.topic_id]["attempts"] += 1
            if ev.correctness:
                obs_by_topic[ev.topic_id]["correct"] += 1

        # Aggregate publication-eligible & non-fallback PYQ count per topic cleanly
        pyq_counts: Dict[str, int] = {}
        all_eligible_pyqs = (
            self.db.query(Question)
            .filter(*sqlalchemy_publication_eligible_filters(Question))
            .all()
        )
        fallback_topic_ids = detect_single_topic_fallback_ids(all_eligible_pyqs)
        topic_title_map = {t.id: t for t in self.db.query(Topic).all()}
        for q_row in all_eligible_pyqs:
            tp_obj = topic_title_map.get(q_row.topic_id)
            if is_fallback_curriculum_mapping(
                q_row,
                tp_obj,
                detected_fallback_topic_ids=fallback_topic_ids,
            ):
                continue
            pyq_counts[q_row.topic_id] = pyq_counts.get(q_row.topic_id, 0) + 1

        rows = (
            self.db.query(Topic, Chapter, Subject, Standard)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .join(Standard, Standard.id == Subject.standard_id)
            .filter(Standard.grade_number.in_(list(allowed_grade_numbers)), Standard.is_active == True)
            .order_by(Standard.grade_number.asc(), Subject.name.asc(), Chapter.chapter_number.asc(), Topic.topic_order.asc())
            .all()
        )

        concepts: List[Dict[str, Any]] = []
        recommendations: List[str] = []
        assessed_count = 0
        unassessed_count = 0

        for topic, ch, subj, std in rows:
            obs = obs_by_topic.get(topic.id, {"attempts": 0, "correct": 0})
            att = obs["attempts"]
            corr = obs["correct"]
            acc = round(corr / att, 4) if att > 0 else None
            if att == 0:
                status_label = "UNASSESSED"
                unassessed_count += 1
            elif att < self.MIN_EVIDENCE_ITEMS_FOR_WEAKNESS:
                status_label = "INSUFFICIENT_EVIDENCE"
                assessed_count += 1
            elif acc is not None and acc < 0.60:
                status_label = "NEEDS_PRACTICE"
                assessed_count += 1
                recommendations.append(
                    f"Practice '{topic.title}' ({subj.name}, Ch. {ch.chapter_number}): {corr}/{att} observed correct."
                )
            else:
                status_label = "ADEQUATE_OBSERVED_PERFORMANCE"
                assessed_count += 1

            concepts.append(
                {
                    "topic_id": topic.id,
                    "concept_title": topic.title,
                    "chapter_id": ch.id,
                    "chapter_title": ch.title,
                    "subject_name": subj.name,
                    "grade_number": std.grade_number,
                    "attempt_count": att,
                    "correct_count": corr,
                    "observed_accuracy": acc,
                    "evidence_status": status_label,
                    "verified_pyq_count": pyq_counts.get(topic.id, 0),
                }
            )

        return {
            "summary": {
                "total_concepts": len(concepts),
                "assessed_concepts": assessed_count,
                "unassessed_concepts": unassessed_count,
            },
            "concepts": concepts,
            "recommendations": recommendations[:10],
            "governance_note": (
                "Observed assessment evidence only. Does not fabricate mastery percentages, "
                "predicted forgetting probabilities, or unverified psychological diagnoses."
            ),
        }

    def get_mistake_notebook(
        self,
        *,
        student_id: str,
        subject_filter: Optional[str] = None,
        chapter_filter: Optional[str] = None,
        resolved_filter: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Derive the student's Mistake Notebook directly from persistent submitted/expired
        exam session snapshots. Never invents misconceptions or resolves merely on viewing.
        """
        sessions = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.student_id == student_id,
                CompetitiveAssessmentSession.status.in_(["SUBMITTED", "EXPIRED"]),
            )
            .order_by(CompetitiveAssessmentSession.started_at.asc())
            .all()
        )

        history_by_qid: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        latest_correct_by_qid: Dict[str, bool] = {}
        correct_qids_by_topic: Dict[str, set[str]] = defaultdict(set)

        for sess in sessions:
            resps = {
                r.question_id: r
                for r in self.db.query(CompetitiveAssessmentResponse)
                .filter(CompetitiveAssessmentResponse.session_id == sess.id)
                .all()
            }
            sub_at = (sess.submission_payload or {}).get("submitted_at") or (
                _ensure_utc(sess.started_at).isoformat() if sess.started_at else None
            )
            for q in sess.question_snapshot or []:
                qid = q["question_id"]
                r = resps.get(qid)
                _pts, is_corr, attempted = self._evaluate_question_response(q, r, sess.exam_code)
                latest_correct_by_qid[qid] = bool(attempted and is_corr)
                if attempted and is_corr and q.get("topic_id"):
                    correct_qids_by_topic[q["topic_id"]].add(qid)
                if not attempted or not is_corr:
                    sel = (r.selected_options or []) if r else []
                    num_v = r.numerical_value if r else None
                    history_by_qid[qid].append(
                        {
                            "session_id": sess.id,
                            "exam_code": sess.exam_code,
                            "question_id": qid,
                            "question_text": q.get("question_text", ""),
                            "question_type": q.get("question_type", "SCQ"),
                            "subject_name": q.get("subject_name") or "Science",
                            "chapter_id": q.get("chapter_id"),
                            "chapter_title": q.get("chapter_title") or "Chapter",
                            "topic_id": q.get("topic_id"),
                            "topic_title": q.get("topic_title") or "Topic",
                            "submitted_response": (
                                str(num_v) if num_v is not None else (", ".join(sel) if sel else "Unattempted")
                            ),
                            "correct_answer": q.get("_correct_answer_raw"),
                            "solution": q.get("_solution"),
                            "time_spent_seconds": (r.time_spent_seconds or 0) if r else 0,
                            "attempted": attempted,
                            "submitted_at": sub_at,
                        }
                    )

        entries: List[Dict[str, Any]] = []
        repeated_count = 0
        unresolved_count = 0
        resolved_count = 0
        unattempted_count = 0

        for qid, hist in history_by_qid.items():
            latest = hist[-1]
            if subject_filter and latest["subject_name"].lower() != subject_filter.lower():
                continue
            if chapter_filter and latest["chapter_title"].lower() != chapter_filter.lower():
                continue

            incorrect_cnt = sum(1 for h in hist if h["attempted"])
            same_item_corrected = bool(latest_correct_by_qid.get(qid, False))
            tp_id = latest.get("topic_id")
            independent_correct = bool(
                tp_id and any(other_q != qid for other_q in correct_qids_by_topic.get(tp_id, set()))
            )
            is_resolved = same_item_corrected or independent_correct
            if resolved_filter is not None and is_resolved != resolved_filter:
                continue

            if incorrect_cnt == 0:
                classification = "UNATTEMPTED"
                unattempted_count += 1
            elif incorrect_cnt >= 2:
                classification = "REPEATED_INCORRECT"
                repeated_count += 1
            else:
                classification = "OBSERVED_INCORRECT"

            if is_resolved:
                resolved_count += 1
            else:
                unresolved_count += 1

            if independent_correct:
                res_type = "RESOLVED_BY_INDEPENDENT_CONCEPT_PRACTICE"
                res_ev = "Demonstrated subsequent correct response on an independent question in this concept."
            elif same_item_corrected:
                res_type = "RESOLVED_BY_SAME_ITEM_CORRECTION"
                res_ev = "Corrected the previously missed item (does not alone establish concept mastery)."
            else:
                res_type = "UNRESOLVED"
                res_ev = "Pending subsequent correct attempt."

            entries.append(
                {
                    **latest,
                    "mistake_count": len(hist),
                    "incorrect_count": incorrect_cnt,
                    "classification": classification,
                    "resolved": is_resolved,
                    "resolution_type": res_type,
                    "resolution_evidence": res_ev,
                }
            )

        entries.sort(key=lambda e: (e["resolved"], -e["incorrect_count"], e["submitted_at"] or ""))
        return {
            "summary": {
                "total_entries": len(entries),
                "unresolved_count": unresolved_count,
                "resolved_count": resolved_count,
                "repeated_count": repeated_count,
                "unattempted_count": unattempted_count,
            },
            "entries": entries,
            "governance_note": (
                "Derived from submitted examination responses only. "
                "Entries are never marked resolved merely by viewing explanations, "
                "and no psychological misconception is inferred from an incorrect MCQ alone."
            ),
        }

    def get_recommended_actions(
        self,
        *,
        student_id: str,
        allowed_grade_numbers: Sequence[int],
    ) -> Dict[str, Any]:
        """Deterministic, explainable learning-action engine using observed evidence only."""
        nb = self.get_mistake_notebook(student_id=student_id)
        cmap = self.get_concept_performance_map(
            student_id=student_id, allowed_grade_numbers=allowed_grade_numbers
        )

        actions: List[Dict[str, Any]] = []
        unresolved = [e for e in nb["entries"] if not e["resolved"]]
        if unresolved:
            top = unresolved[0]
            actions.append(
                {
                    "action_type": "REVIEW_MISTAKE",
                    "target_title": f"{top['topic_title']} ({top['chapter_title']})",
                    "reason": (
                        f"{top['incorrect_count']} observed incorrect attempt(s) on this question "
                        f"remain unresolved."
                        if top["incorrect_count"] > 0
                        else "Unattempted examination item requires review."
                    ),
                    "evidence_basis": top["classification"],
                    "route": "student/mistakes",
                }
            )

        weak = [c for c in cmap["concepts"] if c["evidence_status"] == "NEEDS_PRACTICE"]
        for c in weak[:2]:
            actions.append(
                {
                    "action_type": "CONCEPT_LAB_EXPLORATION",
                    "target_title": f"{c['concept_title']} ({c['subject_name']})",
                    "reason": f"Observed {c['correct_count']}/{c['attempt_count']} correct across assessments.",
                    "evidence_basis": "NEEDS_PRACTICE",
                    "route": f"student/concept-lab?topic={c['topic_id']}",
                }
            )

        actions.append(
            {
                "action_type": "CHAPTER_EXAM_PRACTICE",
                "target_title": "Chapter & Combined-Chapter CBT",
                "reason": "Build a fresh unseen timed test to gather observed concept evidence.",
                "evidence_basis": "DIAGNOSTIC_EVIDENCE_COLLECTION",
                "route": "student/exams",
            }
        )
        actions.append(
            {
                "action_type": "PREVIOUS_YEAR_PAPERS",
                "target_title": "Verified Previous-Year Papers",
                "reason": "Practice verified NEET UG / JEE previous-year items under exam timing.",
                "evidence_basis": "EXAM_FAMILIARITY",
                "route": "student/pyqs",
            }
        )

        return {
            "primary_action": actions[0],
            "secondary_actions": actions[1:4],
            "governance_note": (
                "Deterministic evidence-based recommendations. Does not display ML forgetting "
                "probabilities or claim empirical optimality prior to longitudinal validation."
            ),
        }
