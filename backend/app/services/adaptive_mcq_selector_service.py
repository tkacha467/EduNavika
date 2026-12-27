"""
EI-6B — Explainable Adaptive MCQ Selection Engine (`ei6b-adaptive-v1.0`).

Read-only, deterministic, policy-versioned MCQ selection composing:
- StudentLearningProfileService (observed behaviour, provisional evidence tier, hint telemetry, mistakes)
- RecommendationEngineService (curriculum authorization & active-exam topic eligibility)
- LongitudinalQuestionSelector (approved pool, prior exposures, reserved R1-R5 formal-item exclusion)

Hard guarantees:
- Zero answer leakage before submission (never returns correct_option, explanation, or solution metadata).
- Regression strictly takes precedence over progression and exploration.
- Exploration never exceeds 1 in 5 completed practice selections using reliable history (disabled if < 5).
- Repeated requests without new evaluative evidence never escalate difficulty.
- Never serves DRAFT/REJECTED items, out-of-standard topics, or reserved R1-R5 formal items.
- Stateless: never writes to the database or relies on in-memory `_ACTIVE_QUESTIONS`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.domain.enums import EventType, QuestionStatus
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.models.core_models import StudentProfile
from backend.app.models.curriculum_models import Chapter, Subject, Topic
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    LongitudinalCycle,
    LongitudinalRoundRecord,
)
from backend.app.services.academic_review_service import AcademicReviewService
from backend.app.services.event_recorder import EventRecorderService
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector
from backend.app.services.recommendation_engine import RecommendationEngineService
from backend.app.services.student_learning_profile_service import StudentLearningProfileService

ADAPTIVE_POLICY_VERSION = "ei6b-adaptive-v1.0"
SELECTION_TOKEN_TTL_SECONDS = 1800


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(txt: str) -> bytes:
    pad = "=" * (-len(txt) % 4)
    return base64.urlsafe_b64decode(txt + pad)


_SUBMIT_LOCKS_GUARD = threading.Lock()
_SUBMIT_LOCKS: Dict[str, threading.Lock] = {}


def _get_submit_lock(idem_key: str) -> threading.Lock:
    """In-process keyed lock preventing same-process concurrent duplicate inserts."""
    with _SUBMIT_LOCKS_GUARD:
        lock = _SUBMIT_LOCKS.get(idem_key)
        if lock is None:
            lock = threading.Lock()
            _SUBMIT_LOCKS[idem_key] = lock
        return lock


def _require_signing_key() -> bytes:
    secret = (settings.SECRET_KEY or "").strip()
    if not secret:
        raise RuntimeError("SECRET_KEY_REQUIRED_FOR_SELECTION_TOKEN")
    return secret.encode("utf-8")


def sign_selection_token(payload: Dict[str, Any]) -> str:
    """Create a multi-worker & restart-safe HMAC-SHA256 signed adaptive selection token."""
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    key = _require_signing_key()
    sig = _b64url_encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_selection_token(token: str) -> Dict[str, Any]:
    """Verify HMAC signature and expiry of a signed selection token."""
    if not token or "." not in token:
        raise ValueError("INVALID_SELECTION_TOKEN")
    body, sig = token.split(".", 1)
    key = _require_signing_key()
    expected = _b64url_encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise ValueError("INVALID_SELECTION_TOKEN_SIGNATURE")
    try:
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
    except Exception as exc:
        raise ValueError("MALFORMED_SELECTION_TOKEN") from exc
    if not isinstance(payload, dict):
        raise ValueError("MALFORMED_SELECTION_TOKEN")
    if int(payload.get("exp") or 0) < int(time.time()):
        raise ValueError("EXPIRED_SELECTION_TOKEN")
    return payload

_TIER_ORDER = ("EASY", "MEDIUM", "HARD")
_TIER_TO_LABEL = {
    "EASY": "FOUNDATIONAL",
    "MEDIUM": "APPLICATION",
    "HARD": "CHALLENGE",
}


def _normalize_difficulty(raw: Any) -> Optional[str]:
    if raw is None:
        return None
    val = (raw.value if hasattr(raw, "value") else str(raw)).strip().upper()
    if val in ("EASY", "FOUNDATIONAL"):
        return "EASY"
    if val in ("MEDIUM", "GUIDED", "APPLICATION", "DEVELOPING"):
        return "MEDIUM"
    if val in ("HARD", "CHALLENGE", "PROFICIENT", "ADVANCED"):
        return "HARD"
    return None


def _det_rank(seed: str, qid: str) -> str:
    return hashlib.sha256(f"{seed}:{qid}".encode("utf-8")).hexdigest()


def _serialize_question_safe(q: MCQQuestion, prior_exposure: int) -> Dict[str, Any]:
    """Safe pre-submission representation — NEVER exposes correct_option, explanation, or solution."""
    diff_val = q.difficulty.value if hasattr(q.difficulty, "value") else str(q.difficulty)
    return {
        "id": q.id,
        "topic_id": q.topic_id,
        "question_text": q.question_text,
        "options": {
            "A": q.option_a,
            "B": q.option_b,
            "C": q.option_c,
            "D": q.option_d,
        },
        "intended_difficulty": diff_val,
        "calibrated_difficulty": None,
        "is_empirically_calibrated": False,
        "language": q.language,
        "learning_objective": q.learning_objective,
        "prior_exposure_count": prior_exposure,
    }


class AdaptiveMCQSelectorService:
    """Stateless, explainable adaptive MCQ selector enforcing academic & research isolation."""

    POLICY_VERSION = ADAPTIVE_POLICY_VERSION

    def __init__(self, db: Session):
        self.db = db

    def select_next_mcq(
        self,
        *,
        student: StudentProfile,
        topic_id: Optional[str] = None,
        subject_id: Optional[str] = None,
        exam_code: Optional[str] = None,
        exclude_question_ids: Optional[Set[str]] = None,
    ) -> Dict[str, Any]:
        topic = self._resolve_authorized_topic(student, topic_id=topic_id, subject_id=subject_id, exam_code=exam_code)

        # Gate 1: Block adaptive practice while student has an IN_PROGRESS formal longitudinal OR CBT/competitive exam
        active_block = self._check_active_formal_exam(student.id, topic.id)
        if active_block is not None:
            return self._empty_response(
                topic=topic,
                target_tier="EASY",
                mode="BLOCKED_ACTIVE_FORMAL_ASSESSMENT",
                reason_codes=[active_block[0]],
                reason=active_block[1],
                is_exploration=False,
                reserved_excluded_count=0,
            )

        # Gate 2: Gather point-in-time profile (read-only EI-5B service)
        prof_resp = StudentLearningProfileService(self.db).build_profile(student=student, topic_id=topic.id)
        tp = prof_resp["topics"][0]
        obs = tp["observed_behaviour"]
        ev = tp["evidence_status"]
        est = tp["estimated_mastery"]

        eval_events = (
            self.db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == student.id,
                LearningEvent.topic_id == topic.id,
                LearningEvent.correctness.isnot(None),
            )
            .order_by(LearningEvent.timestamp.asc(), LearningEvent.id.asc())
            .all()
        )

        # Determine last verified practice difficulty from reliable history (never blindly escalates)
        last_verified_tier: Optional[str] = None
        for e in reversed(eval_events):
            meta = e.event_metadata if isinstance(e.event_metadata, dict) else {}
            d = _normalize_difficulty(meta.get("difficulty") or meta.get("intended_difficulty"))
            if d:
                last_verified_tier = d
                break

        target_tier, is_exploration, reason_codes, reason_text = self._decide_difficulty_tier(
            obs=obs,
            ev=ev,
            est=est,
            eval_events=eval_events,
            last_verified_tier=last_verified_tier,
        )

        # Gate 3: Exclude reserved R1-R5 formal longitudinal items for any active cycle
        reserved_ids: Set[str] = set()
        active_cycles = (
            self.db.query(LongitudinalCycle)
            .filter(
                LongitudinalCycle.student_id == student.id,
                LongitudinalCycle.topic_id == topic.id,
                LongitudinalCycle.lifecycle_state.in_(["NOT_STARTED", "IN_PROGRESS", "ACTIVE"]),
            )
            .all()
        )
        for cyc in active_cycles:
            proto = self.db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cyc.protocol_id).first()
            if proto:
                reserved_ids.update(
                    LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(
                        self.db, student_id=student.id, topic_id=topic.id, protocol=proto
                    )
                )
        if reserved_ids:
            reason_codes.append("RESERVED_FORMAL_ITEMS_EXCLUDED")

        # Gate 4: Approved/Published MCQQuestion pool only (or isolated dev-demo fixture when explicitly enabled)
        from sqlalchemy import or_, and_
        from backend.app.core.config import settings as _app_settings

        status_cond = MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED])
        if _app_settings.ALLOW_DEV_DEMO_FIXTURES:
            status_cond = or_(
                status_cond,
                and_(
                    MCQQuestion.status == QuestionStatus.DRAFT,
                    MCQQuestion.generation_version == "dev-demo-fixture-v1",
                ),
            )
        pool = (
            self.db.query(MCQQuestion)
            .filter(
                MCQQuestion.topic_id == topic.id,
                status_cond,
            )
            .order_by(MCQQuestion.id.asc())
            .all()
        )
        excluded = set(exclude_question_ids or set()) | reserved_ids
        eligible_pool = [q for q in pool if q.id not in excluded]

        if not eligible_pool:
            reason_codes.append("INSUFFICIENT_QUESTION_BANK")
            return self._empty_response(
                topic=topic,
                target_tier=target_tier,
                mode="INSUFFICIENT_QUESTION_BANK",
                reason_codes=reason_codes,
                reason=f"{reason_text} No eligible approved practice questions are available for this topic.",
                is_exploration=False,
                reserved_excluded_count=len(reserved_ids),
            )

        prior_counts = LongitudinalQuestionSelector.get_student_prior_exposure_counts(self.db, student.id, topic.id)
        eval_count = int(ev.get("evaluative_events_count") or 0)
        seed = f"{self.POLICY_VERSION}:{student.id}:{topic.id}:{eval_count}"

        selected_q, mode = self._pick_question(
            eligible_pool=eligible_pool,
            target_tier=target_tier,
            prior_counts=prior_counts,
            seed=seed,
            is_exploration=is_exploration,
        )
        if mode not in ("PRIMARY_MATCH", "EXPLORATION_STRETCH"):
            reason_codes.append(mode)

        qver = AcademicReviewService.mcq_content_fingerprint(selected_q)
        # Deterministic jti prevents issuing multiple distinct tokens for the same state without new evidence
        det_jti = hashlib.sha256(
            f"{self.POLICY_VERSION}:{student.id}:{topic.id}:{selected_q.id}:{eval_count}:{qver}".encode("utf-8")
        ).hexdigest()[:32]
        token_payload = {
            "sid": student.id,
            "tid": topic.id,
            "qid": selected_q.id,
            "qver": qver,
            "diff": _normalize_difficulty(selected_q.difficulty) or target_tier,
            "mode": mode,
            "exp_flag": mode == "EXPLORATION_STRETCH",
            "pol": self.POLICY_VERSION,
            "jti": det_jti,
            "exp": int(time.time()) + SELECTION_TOKEN_TTL_SECONDS,
        }
        return {
            "policy_version": self.POLICY_VERSION,
            "topic_id": topic.id,
            "topic_title": topic.title,
            "target_difficulty": _TIER_TO_LABEL[target_tier],
            "mapped_item_difficulty": target_tier,
            "is_empirically_calibrated": False,
            "is_exploration_stretch": mode == "EXPLORATION_STRETCH",
            "selection_mode": mode,
            "reason_codes": reason_codes,
            "human_readable_reason": reason_text,
            "reserved_formal_items_excluded": len(reserved_ids),
            "formal_research_eligible": False,
            "source": "ADAPTIVE_PRACTICE",
            "selection_token": sign_selection_token(token_payload),
            "selected_question": _serialize_question_safe(selected_q, prior_counts.get(selected_q.id, 0)),
        }

    def submit_adaptive_mcq(
        self,
        *,
        student: StudentProfile,
        selection_token: str,
        selected_option: str,
        response_time_ms: Optional[int] = None,
        hint_used: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Verify signed selection token, score server-side, prevent duplicate LearningEvents,
        and record verified difficulty/mode/policy metadata via EventRecorderService.
        Never trusts client-supplied difficulty, exploration status, or correctness.
        """
        tok = verify_selection_token(selection_token)
        if tok.get("sid") != student.id:
            raise PermissionError("SELECTION_TOKEN_STUDENT_MISMATCH")

        topic_id = str(tok["tid"])
        question_id = str(tok["qid"])
        expected_qver = str(tok["qver"])
        jti = str(tok["jti"])
        idem_key = f"adaptive_mcq:{jti}"

        active_block = self._check_active_formal_exam(student.id, topic_id)
        if active_block is not None:
            raise PermissionError(active_block[1])

        q = self.db.query(MCQQuestion).filter(MCQQuestion.id == question_id).first()
        if not q:
            raise LookupError(f"MCQQuestion '{question_id}' not found.")
        from backend.app.core.config import settings as _app_settings
        is_demo_ok = (
            _app_settings.ALLOW_DEV_DEMO_FIXTURES
            and q.status == QuestionStatus.DRAFT
            and q.generation_version == "dev-demo-fixture-v1"
        )
        if q.status not in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED) and not is_demo_ok:
            raise PermissionError("QUESTION_NO_LONGER_APPROVED")
        if q.topic_id != topic_id:
            raise PermissionError("QUESTION_TOPIC_MISMATCH")

        topic_obj = self.db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic_obj or not RecommendationEngineService.is_eligible_curriculum_topic(self.db, student, topic_obj):
            raise PermissionError("TOPIC_NOT_AUTHORIZED_FOR_CURRICULUM")

        # Re-check reserved longitudinal formal items at submission time
        active_cycles = (
            self.db.query(LongitudinalCycle)
            .filter(
                LongitudinalCycle.student_id == student.id,
                LongitudinalCycle.topic_id == topic_id,
                LongitudinalCycle.lifecycle_state.in_(["NOT_STARTED", "IN_PROGRESS", "ACTIVE"]),
            )
            .all()
        )
        for cyc in active_cycles:
            proto = self.db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cyc.protocol_id).first()
            if proto:
                reserved_now = LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(
                    self.db, student_id=student.id, topic_id=topic_id, protocol=proto
                )
                if q.id in reserved_now:
                    raise PermissionError("QUESTION_RESERVED_FOR_FORMAL_ASSESSMENT")

        actual_qver = AcademicReviewService.mcq_content_fingerprint(q)
        if actual_qver != expected_qver:
            raise RuntimeError("STALE_QUESTION_VERSION_CONTENT_CHANGED")

        corr_val = (q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)).upper()
        sel_clean = (selected_option or "").strip().upper()
        if sel_clean not in ("A", "B", "C", "D"):
            raise ValueError("selected_option must be A, B, C, or D.")

        is_correct = sel_clean == corr_val
        verified_diff = str(tok["diff"])
        verified_mode = str(tok["mode"])
        verified_explore = bool(tok["exp_flag"])
        verified_policy = str(tok["pol"])

        # Serialize same-process concurrent submissions; DB unique idempotency_key enforces cross-process atomicity
        with _get_submit_lock(idem_key):
            matched_ev = (
                self.db.query(LearningEvent)
                .filter(LearningEvent.idempotency_key == idem_key)
                .first()
            )
            if matched_ev is None:
                legacy_evs = (
                    self.db.query(LearningEvent)
                    .filter(
                        LearningEvent.student_id == student.id,
                        LearningEvent.topic_id == topic_id,
                        LearningEvent.event_type == EventType.PRACTICE,
                        LearningEvent.idempotency_key.is_(None),
                    )
                    .all()
                )
                matched_ev = next(
                    (e for e in legacy_evs if (e.event_metadata or {}).get("idempotency_key") == idem_key),
                    None,
                )
            if matched_ev is not None:
                return {
                    "event_id": matched_ev.id,
                    "duplicate_submission": True,
                    "question_id": q.id,
                    "topic_id": topic_id,
                    "is_correct": bool(matched_ev.correctness),
                    "correct_option": corr_val,
                    "explanation": q.explanation,
                    "verified_difficulty": (matched_ev.event_metadata or {}).get("difficulty", verified_diff),
                    "selection_mode": (matched_ev.event_metadata or {}).get("selection_mode", verified_mode),
                    "is_exploration_stretch": bool(
                        (matched_ev.event_metadata or {}).get("is_exploration_stretch", verified_explore)
                    ),
                    "policy_version": (matched_ev.event_metadata or {}).get("policy_version", verified_policy),
                    "formal_research_eligible": False,
                }

            ev = EventRecorderService.record_event(
                db=self.db,
                student_id=student.id,
                topic_id=topic_id,
                event_type=EventType.PRACTICE,
                score=100.0 if is_correct else 0.0,
                correctness=is_correct,
                response_time_ms=max(0, int(response_time_ms)) if response_time_ms is not None else None,
                hint_used=hint_used,
                idempotency_key=idem_key,
                event_metadata={
                    "source": "ADAPTIVE_PRACTICE",
                    "question_id": q.id,
                    "question_fingerprint": actual_qver,
                    "difficulty": verified_diff,
                    "selection_mode": verified_mode,
                    "is_exploration_stretch": verified_explore,
                    "policy_version": verified_policy,
                    "selected_option": sel_clean,
                    "formal_research_eligible": False,
                },
                auto_commit=True,
            )
            return {
                "event_id": ev.id,
                "duplicate_submission": False,
                "question_id": q.id,
                "topic_id": topic_id,
                "is_correct": is_correct,
                "correct_option": corr_val,
                "explanation": q.explanation,
                "verified_difficulty": verified_diff,
                "selection_mode": verified_mode,
                "is_exploration_stretch": verified_explore,
                "policy_version": verified_policy,
                "formal_research_eligible": False,
            }

    def _check_active_formal_exam(self, student_id: str, topic_id: str) -> Optional[Tuple[str, str]]:
        """Block adaptive practice during any active formal longitudinal round OR live CBT/competitive exam."""
        active_round = (
            self.db.query(LongitudinalRoundRecord)
            .join(LongitudinalCycle, LongitudinalRoundRecord.cycle_id == LongitudinalCycle.id)
            .filter(
                LongitudinalCycle.student_id == student_id,
                LongitudinalCycle.topic_id == topic_id,
                LongitudinalRoundRecord.round_number.in_([1, 3, 4, 5]),
                LongitudinalRoundRecord.lifecycle_state == "IN_PROGRESS",
            )
            .first()
        )
        if active_round:
            return (
                "ACTIVE_FORMAL_ROUND_IN_PROGRESS",
                f"Adaptive practice is paused while formal longitudinal round R{active_round.round_number} is in progress.",
            )
        active_cbt = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.student_id == student_id,
                CompetitiveAssessmentSession.status == "IN_PROGRESS",
            )
            .first()
        )
        if active_cbt:
            return (
                "ACTIVE_CBT_EXAM_IN_PROGRESS",
                "Adaptive practice is paused while an active chapter or competitive assessment is in progress.",
            )
        return None

    def _decide_difficulty_tier(
        self,
        *,
        obs: Dict[str, Any],
        ev: Dict[str, Any],
        est: Dict[str, Any],
        eval_events: List[LearningEvent],
        last_verified_tier: Optional[str],
    ) -> Tuple[str, bool, List[str], str]:
        tier_str = ev.get("skill_evidence_tier", "NO_EVIDENCE")
        n_eval = int(ev.get("evaluative_events_count") or 0)
        recent_acc = obs.get("recent_accuracy_percent")
        trend = est.get("trend_label", "INSUFFICIENT_DATA")
        risk = est.get("retention_risk", "UNASSESSED")
        repeated_err = int(obs.get("repeated_mistake_count") or 0)
        hint_avail = bool(obs.get("hint_telemetry_available"))
        hint_rate = obs.get("hint_rate")

        codes: List[str] = []

        # 1. Cold-start (NO_EVIDENCE / LOW -> always EASY, never escalate without evidence)
        if tier_str in ("NO_EVIDENCE", "LOW") or n_eval < 3:
            codes.append("COLD_START_LOW_EVIDENCE")
            return (
                "EASY",
                False,
                codes,
                "Limited observed evidence on this topic — starting with foundational questions.",
            )

        base_tier = last_verified_tier or "EASY"
        base_idx = _TIER_ORDER.index(base_tier)

        # 2. Regression checks (STRICT PRECEDENCE over progression & exploration)
        reg_reasons: List[str] = []
        if trend == "DECLINING":
            codes.append("REGRESSION_DECLINING_TREND")
            reg_reasons.append("declining recent trend")
        if recent_acc is not None and recent_acc < 50.0:
            codes.append("REGRESSION_LOW_RECENT_ACCURACY")
            reg_reasons.append(f"recent accuracy {recent_acc:.1f}% < 50%")
        if risk == "HIGH":
            codes.append("REGRESSION_HIGH_RETENTION_RISK")
            reg_reasons.append("high retention risk")
        if repeated_err >= 2:
            codes.append("REGRESSION_REPEATED_MISTAKES")
            reg_reasons.append(f"{repeated_err} repeated mistakes")
        if hint_avail and hint_rate is not None and hint_rate >= 0.50:
            codes.append("REGRESSION_HIGH_HINT_DEPENDENCE")
            reg_reasons.append(f"high hint rate ({hint_rate * 100:.0f}%)")

        if reg_reasons:
            new_idx = max(0, base_idx - 1)
            new_tier = _TIER_ORDER[new_idx]
            return (
                new_tier,
                False,
                codes,
                f"Stepping to {_TIER_TO_LABEL[new_tier]} due to {', '.join(reg_reasons)}.",
            )

        # 3. Evidence-aware progression (+1 step max from last_verified_tier)
        if base_tier == "EASY" and recent_acc is not None:
            hint_ok = (hint_rate is not None and hint_rate <= 0.25) if hint_avail else (recent_acc >= 75.0)
            if recent_acc >= 70.0 and hint_ok:
                codes.append("PROGRESSION_READY_MEDIUM")
                return (
                    "MEDIUM",
                    False,
                    codes,
                    f"Sustained accuracy ({recent_acc:.1f}%) supports advancing to application-level questions.",
                )

        if base_tier == "MEDIUM" and tier_str == "SUFFICIENT" and recent_acc is not None:
            hint_ok = (hint_rate is not None and hint_rate <= 0.15) if hint_avail else (recent_acc >= 90.0)
            if recent_acc >= 85.0 and repeated_err == 0 and hint_ok:
                codes.append("PROGRESSION_READY_HARD")
                return (
                    "HARD",
                    False,
                    codes,
                    f"Strong performance ({recent_acc:.1f}% across {n_eval} events) supports challenge-level practice.",
                )

        # 4. Controlled exploration (<= 1 in 5 completed practice selections, SUFFICIENT history only)
        if tier_str == "SUFFICIENT" and base_idx < 2 and len(eval_events) >= 5:
            recent_4 = eval_events[-4:]
            had_recent_explore = any(
                bool((e.event_metadata or {}).get("is_exploration_stretch")) for e in recent_4
            )
            if not had_recent_explore and (len(eval_events) % 5 == 4):
                stretch_tier = _TIER_ORDER[base_idx + 1]
                codes.append("EXPLORATION_STRETCH_1_IN_5")
                return (
                    stretch_tier,
                    True,
                    codes,
                    f"Bounded exploration probe (<=1 in 5) to test readiness at {_TIER_TO_LABEL[stretch_tier]}.",
                )

        codes.append("HOLD_CURRENT_LEVEL")
        return (
            base_tier,
            False,
            codes,
            f"Maintaining {_TIER_TO_LABEL[base_tier]} level pending additional evidence.",
        )

    @staticmethod
    def _pick_question(
        *,
        eligible_pool: List[MCQQuestion],
        target_tier: str,
        prior_counts: Dict[str, int],
        seed: str,
        is_exploration: bool,
    ) -> Tuple[MCQQuestion, str]:
        target_idx = _TIER_ORDER.index(target_tier)
        unseen = [q for q in eligible_pool if prior_counts.get(q.id, 0) == 0]

        # Priority 1: unseen matching target difficulty
        exact_unseen = [q for q in unseen if _normalize_difficulty(q.difficulty) == target_tier]
        if exact_unseen:
            picked = sorted(exact_unseen, key=lambda q: _det_rank(seed, q.id))[0]
            return picked, ("EXPLORATION_STRETCH" if is_exploration else "PRIMARY_MATCH")

        # Priority 2: unseen adjacent difficulty (+-1 tier)
        adj_tiers = {
            _TIER_ORDER[i]
            for i in (target_idx - 1, target_idx + 1)
            if 0 <= i < len(_TIER_ORDER)
        }
        adj_unseen = [q for q in unseen if _normalize_difficulty(q.difficulty) in adj_tiers]
        if adj_unseen:
            picked = sorted(adj_unseen, key=lambda q: _det_rank(seed, q.id))[0]
            return picked, "DIFFICULTY_FALLBACK_ADJACENT"

        # Priority 3: any unseen
        if unseen:
            picked = sorted(unseen, key=lambda q: _det_rank(seed, q.id))[0]
            return picked, "DIFFICULTY_FALLBACK_ADJACENT"

        # Priority 4: least-exposed repeated item fallback
        picked = sorted(
            eligible_pool,
            key=lambda q: (prior_counts.get(q.id, 0), _det_rank(seed, q.id)),
        )[0]
        return picked, "REPEATED_ITEM_FALLBACK"

    def _resolve_authorized_topic(
        self,
        student: StudentProfile,
        *,
        topic_id: Optional[str],
        subject_id: Optional[str],
        exam_code: Optional[str],
    ) -> Topic:
        if topic_id:
            topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
            if not topic:
                raise LookupError(f"Topic '{topic_id}' not found.")
            if not RecommendationEngineService.is_eligible_curriculum_topic(self.db, student, topic, exam_code=exam_code):
                raise PermissionError(f"Topic '{topic_id}' is not authorized for this student's curriculum.")
            return topic

        qry = (
            self.db.query(Topic)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .filter(Topic.is_active.is_(True))
        )
        from backend.app.domain.product_scope import SUPPORTED_GRADES
        from backend.app.models.curriculum_models import Standard

        qry = qry.join(Standard, Standard.id == Subject.standard_id).filter(
            Standard.grade_number.in_(list(SUPPORTED_GRADES))
        )
        if subject_id:
            subj = (
                self.db.query(Subject)
                .filter((Subject.id == subject_id) | (Subject.code == subject_id))
                .first()
            )
            if not subj:
                raise LookupError(f"Subject '{subject_id}' not found.")
            if student.standard_id and subj.standard_id != student.standard_id:
                raise PermissionError(f"Subject '{subject_id}' is not authorized for this student's standard.")
            subj_std = self.db.query(Standard).filter(Standard.id == subj.standard_id).first()
            if not subj_std or subj_std.grade_number not in SUPPORTED_GRADES:
                raise PermissionError(f"Subject '{subject_id}' is outside supported Standard 11-12 Science scope.")
            qry = qry.filter(Subject.id == subj.id)
        elif student.standard_id:
            qry = qry.filter(Subject.standard_id == student.standard_id)

        candidates = qry.order_by(Chapter.chapter_number.asc(), Topic.topic_order.asc()).all()
        for t in candidates:
            if RecommendationEngineService.is_eligible_curriculum_topic(self.db, student, t, exam_code=exam_code):
                return t
        raise LookupError("No authorized curriculum topic found for this student.")

    def _empty_response(
        self,
        *,
        topic: Topic,
        target_tier: str,
        mode: str,
        reason_codes: List[str],
        reason: str,
        is_exploration: bool,
        reserved_excluded_count: int,
    ) -> Dict[str, Any]:
        return {
            "policy_version": self.POLICY_VERSION,
            "topic_id": topic.id,
            "topic_title": topic.title,
            "target_difficulty": _TIER_TO_LABEL[target_tier],
            "mapped_item_difficulty": target_tier,
            "is_empirically_calibrated": False,
            "is_exploration_stretch": is_exploration,
            "selection_mode": mode,
            "reason_codes": reason_codes,
            "human_readable_reason": reason,
            "reserved_formal_items_excluded": reserved_excluded_count,
            "formal_research_eligible": False,
            "source": "ADAPTIVE_PRACTICE",
            "selected_question": None,
        }
