"""
EI-5B — Unified Read-Only Student Learning Profile Engine.

Composes existing services without duplicating logic or mutating the database:
- KnowledgeModelService (deterministic mastery & retention risk)
- RecommendationEngineService (curriculum eligibility & standard alignment)
- Longitudinal causal rules (backfill-guarded t <= as_of, latency winsorization)
- Answers / Attempts (repeated mistakes & resolution rate, deduplicated from LearningEvent)
- LongitudinalCycle / LongitudinalRoundRecord / InterventionExposure (R1-R5 state)

Preserves the frozen 39-feature research contract (`MODEL_FEATURE_COLUMNS`).
Never fabricates scores or forgetting probabilities (`status="NOT_READY"`, `probability=None`).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import statistics
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.domain.longitudinal.state_machine import ensure_utc
from backend.app.domain.prediction.longitudinal_contracts import FEATURE_SPEC_VERSION, MODEL_FEATURE_COLUMNS
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import Answer, Attempt
from backend.app.models.core_models import StudentProfile
from backend.app.models.curriculum_models import Chapter, Subject, Topic
from backend.app.models.longitudinal_models import (
    InterventionExposure,
    LongitudinalCycle,
    LongitudinalRoundRecord,
)
from backend.app.services.recommendation_engine import RecommendationEngineService

MAX_LATENCY_MS = 180_000


def _provisional_evidence_tier(eval_count: int) -> str:
    """Provisional sample-count tier (NOT a statistical confidence metric)."""
    if eval_count <= 0:
        return "NO_EVIDENCE"
    if eval_count <= 2:
        return "LOW"
    if eval_count <= 4:
        return "MODERATE"
    return "SUFFICIENT"


def _compute_ewma(values: List[float], alpha: float = 0.35) -> Optional[float]:
    if not values:
        return None
    ewma = values[0]
    for v in values[1:]:
        ewma = alpha * v + (1.0 - alpha) * ewma
    return round(ewma, 4)


class StudentLearningProfileService:
    """Read-only aggregator producing five strictly separated profile components per topic."""

    def __init__(self, db: Session):
        self.db = db

    def build_profile(
        self,
        *,
        student: StudentProfile,
        subject_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        as_of: Optional[datetime] = None,
        max_latency_ms: int = MAX_LATENCY_MS,
    ) -> Dict[str, Any]:
        cutoff = ensure_utc(as_of or datetime.now(timezone.utc))

        # 1. Resolve & authorize requested curriculum scope
        topics = self._resolve_authorized_topics(student, subject_id=subject_id, topic_id=topic_id)

        topic_profiles = [
            self._build_topic_profile(student=student, topic=t, cutoff=cutoff, max_latency_ms=max_latency_ms)
            for t in topics
        ]

        return {
            "student_id": student.id,
            "as_of_utc": cutoff.isoformat(),
            "research_contract_version": FEATURE_SPEC_VERSION,
            "research_feature_count": len(MODEL_FEATURE_COLUMNS),
            "filters": {"subject_id": subject_id, "topic_id": topic_id},
            "topic_count": len(topic_profiles),
            "forgetting_forecast_global": {
                "status": "NOT_READY",
                "probability": None,
                "reason": "NO_SCIENTIFICALLY_TRAINED_MODEL",
            },
            "topics": topic_profiles,
        }

    def _resolve_authorized_topics(
        self,
        student: StudentProfile,
        *,
        subject_id: Optional[str],
        topic_id: Optional[str],
    ) -> List[Topic]:
        if topic_id:
            topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
            if not topic:
                raise LookupError(f"Topic '{topic_id}' not found.")
            if not RecommendationEngineService.is_eligible_curriculum_topic(self.db, student, topic):
                raise PermissionError(f"Topic '{topic_id}' is not authorized for this student's curriculum.")
            if subject_id:
                ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first()
                subj = self.db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None
                if not subj or (subj.id != subject_id and subj.code != subject_id):
                    raise PermissionError(f"Topic '{topic_id}' does not belong to subject '{subject_id}'.")
            return [topic]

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
        return [t for t in candidates if RecommendationEngineService.is_eligible_curriculum_topic(self.db, student, t)]

    def _build_topic_profile(
        self,
        *,
        student: StudentProfile,
        topic: Topic,
        cutoff: datetime,
        max_latency_ms: int,
    ) -> Dict[str, Any]:
        ch = self.db.query(Chapter).filter(Chapter.id == topic.chapter_id).first()
        subj = self.db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None

        # --- Layer 1: Causal LearningEvents (timestamp <= cutoff AND created_at <= cutoff) ---
        all_topic_events = (
            self.db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == student.id,
                LearningEvent.topic_id == topic.id,
            )
            .order_by(LearningEvent.timestamp.asc(), LearningEvent.id.asc())
            .all()
        )
        causal_events: List[LearningEvent] = []
        future_excluded = 0
        for ev in all_topic_events:
            ts = ensure_utc(ev.timestamp)
            cr = ensure_utc(ev.created_at) if ev.created_at is not None else ts
            if ts <= cutoff and cr <= cutoff:
                causal_events.append(ev)
            else:
                future_excluded += 1

        # Deduplicate across sources: track attempt_ids already captured in LearningEvent
        event_attempt_ids = {e.attempt_id for e in causal_events if e.attempt_id}

        eval_events = [e for e in causal_events if e.correctness is not None]
        n_eval = len(eval_events)
        n_correct = sum(1 for e in eval_events if e.correctness is True)

        accuracy = round((n_correct / n_eval) * 100.0, 2) if n_eval > 0 else None
        recent_window = eval_events[-5:]
        recent_accuracy = (
            round((sum(1 for e in recent_window if e.correctness is True) / len(recent_window)) * 100.0, 2)
            if recent_window
            else None
        )
        ewma_acc = _compute_ewma([1.0 if e.correctness else 0.0 for e in eval_events]) if eval_events else None

        if n_eval >= 4:
            mid = n_eval // 2
            first_acc = sum(1 for e in eval_events[:mid] if e.correctness) / mid
            second_acc = sum(1 for e in eval_events[mid:] if e.correctness) / (n_eval - mid)
            acc_trend: Optional[float] = round(second_acc - first_acc, 4)
        else:
            acc_trend = None

        # Response latency with explicit winsorization
        raw_latencies = [
            float(e.response_time_ms)
            for e in eval_events
            if e.response_time_ms is not None and e.response_time_ms >= 0
        ]
        winsorized_count = sum(1 for lat in raw_latencies if lat > max_latency_ms)
        clipped_latencies = [min(lat, float(max_latency_ms)) for lat in raw_latencies]
        mean_lat = round(statistics.mean(clipped_latencies), 2) if clipped_latencies else None
        median_lat = round(statistics.median(clipped_latencies), 2) if clipped_latencies else None
        std_lat = round(statistics.pstdev(clipped_latencies), 2) if len(clipped_latencies) >= 2 else None

        # Practice gaps & consistency CV
        event_dts = [ensure_utc(e.timestamp) for e in causal_events]
        gaps_days = [
            (event_dts[i] - event_dts[i - 1]).total_seconds() / 86400.0
            for i in range(1, len(event_dts))
        ]
        mean_gap_days = round(statistics.mean(gaps_days), 4) if gaps_days else None
        if len(gaps_days) >= 2 and mean_gap_days and mean_gap_days > 0:
            consistency_cv: Optional[float] = round(statistics.pstdev(gaps_days) / mean_gap_days, 4)
        else:
            consistency_cv = None

        # Distinguish MISSING hint telemetry (SQL NULL or metadata flag) from EXPLICIT zero hints (False)
        hint_values = [
            e.hint_used
            for e in eval_events
            if e.hint_used is not None
            and not (isinstance(e.event_metadata, dict) and e.event_metadata.get("hint_telemetry_available") is False)
        ]
        if not eval_events or not hint_values:
            hint_telemetry_available = False
            hint_count: Optional[int] = None
            hint_rate: Optional[float] = None
        else:
            hint_telemetry_available = True
            hint_count = sum(1 for h in hint_values if h is True)
            hint_rate = round(hint_count / len(hint_values), 4)

        # Repeated mistakes & resolution rate from Answer rows (strictly <= cutoff, never double-counted with LearningEvent)
        ans_rows = (
            self.db.query(Answer, Attempt)
            .join(Attempt, Attempt.id == Answer.attempt_id)
            .filter(
                Attempt.student_id == student.id,
                Answer.answered_at <= cutoff,
            )
            .order_by(Answer.answered_at.asc(), Answer.id.asc())
            .all()
        )
        # Filter to answers belonging to this topic's MCQs
        from backend.app.models.assessment_models import MCQQuestion

        topic_mcq_ids = {
            r[0] for r in self.db.query(MCQQuestion.id).filter(MCQQuestion.topic_id == topic.id).all()
        }
        q_outcomes: Dict[str, List[bool]] = defaultdict(list)
        unlinked_answer_count = 0
        for ans, att in ans_rows:
            if ans.question_id not in topic_mcq_ids:
                continue
            cr = ensure_utc(ans.created_at) if ans.created_at is not None else ensure_utc(ans.answered_at)
            if cr > cutoff:
                continue
            q_outcomes[ans.question_id].append(bool(ans.is_correct))
            if att.id not in event_attempt_ids:
                unlinked_answer_count += 1

        if q_outcomes:
            ever_wrong = [qid for qid, outs in q_outcomes.items() if any(o is False for o in outs)]
            repeated_mistake_count = sum(1 for qid, outs in q_outcomes.items() if sum(1 for o in outs if o is False) >= 2)
            resolved_wrong = sum(1 for qid in ever_wrong if q_outcomes[qid][-1] is True)
            mistake_resolution_rate: Optional[float] = (
                round(resolved_wrong / len(ever_wrong), 4) if ever_wrong else None
            )
        else:
            repeated_mistake_count = 0 if n_eval > 0 else None
            mistake_resolution_rate = None

        # --- Layer 2: Point-in-time Estimated Mastery (exact KnowledgeModelService thresholds, NO future leak) ---
        if n_eval == 0:
            pit_mastery = "UNASSESSED"
            pit_risk = "UNASSESSED"
            pit_trend_label = "INSUFFICIENT_DATA"
        else:
            acc_pct = accuracy if accuracy is not None else 0.0
            if n_eval >= 5 and acc_pct >= 85.0:
                pit_mastery = "MASTERED"
            elif n_eval >= 3 and acc_pct >= 70.0:
                pit_mastery = "PROFICIENT"
            elif n_eval >= 3 and acc_pct >= 50.0:
                pit_mastery = "DEVELOPING"
            else:
                pit_mastery = "NOVICE"

            if acc_trend is None:
                pit_trend_label = "INSUFFICIENT_DATA"
            elif acc_trend >= 0.15:
                pit_trend_label = "IMPROVING"
            elif acc_trend <= -0.15:
                pit_trend_label = "DECLINING"
            else:
                pit_trend_label = "STABLE"

            if (recent_accuracy is not None and recent_accuracy <= 30.0) or acc_pct <= 30.0:
                pit_risk = "HIGH"
            elif acc_pct < 60.0:
                pit_risk = "MODERATE"
            else:
                pit_risk = "LOW"

        # --- Layer 3: Evidence Status ---
        tier = _provisional_evidence_tier(n_eval)
        missing_indicators = {
            "accuracy_is_missing": accuracy is None,
            "trend_is_missing": acc_trend is None,
            "latency_is_missing": mean_lat is None,
            "consistency_cv_is_missing": consistency_cv is None,
            "hint_telemetry_is_missing": not hint_telemetry_available,
            "mistake_resolution_is_missing": mistake_resolution_rate is None,
        }

        # --- Layer 4: Longitudinal State (R1-R5, strictly descriptive / never predictor input) ---
        long_state = self._build_longitudinal_state(student.id, topic.id, cutoff)

        return {
            "topic_id": topic.id,
            "topic_title": topic.title,
            "chapter_id": ch.id if ch else None,
            "chapter_title": ch.title if ch else None,
            "subject_id": subj.id if subj else None,
            "subject_name": subj.name if subj else None,
            "subject_code": subj.code if subj else None,
            "observed_behaviour": {
                "accuracy_percent": accuracy,
                "recent_accuracy_percent": recent_accuracy,
                "ewma_accuracy": ewma_acc,
                "accuracy_trend": acc_trend,
                "mean_response_time_ms": mean_lat,
                "median_response_time_ms": median_lat,
                "std_response_time_ms": std_lat,
                "latency_winsorized_count": winsorized_count,
                "latency_cap_ms": max_latency_ms,
                "mean_practice_gap_days": mean_gap_days,
                "practice_consistency_cv": consistency_cv,
                "hint_telemetry_available": hint_telemetry_available,
                "hint_count": hint_count,
                "hint_rate": hint_rate,
                "repeated_mistake_count": repeated_mistake_count,
                "mistake_resolution_rate": mistake_resolution_rate,
            },
            "evidence_status": {
                "skill_evidence_tier": tier,
                "tier_is_provisional_sample_count": True,
                "total_events_count": len(causal_events),
                "evaluative_events_count": n_eval,
                "unlinked_answer_rows_count": unlinked_answer_count,
                "future_events_excluded_count": future_excluded,
                "observation_window_start_utc": event_dts[0].isoformat() if event_dts else None,
                "observation_window_end_utc": event_dts[-1].isoformat() if event_dts else None,
                "cutoff_utc": cutoff.isoformat(),
                "missing_data_indicators": missing_indicators,
            },
            "estimated_mastery": {
                "mastery_level": pit_mastery,
                "retention_risk": pit_risk,
                "trend_label": pit_trend_label,
                "learning_pace": None,
                "current_difficulty": None,
                "concept_mastery_status": "NOT_INFERRED_FROM_TOPIC_LEVEL",
            },
            "longitudinal_state": long_state,
            "forgetting_forecast": {
                "status": "NOT_READY",
                "probability": None,
                "reason": "NO_SCIENTIFICALLY_TRAINED_MODEL",
            },
        }

    def _build_longitudinal_state(self, student_id: str, topic_id: str, cutoff: datetime) -> Dict[str, Any]:
        cycle = (
            self.db.query(LongitudinalCycle)
            .filter(
                LongitudinalCycle.student_id == student_id,
                LongitudinalCycle.topic_id == topic_id,
            )
            .order_by(LongitudinalCycle.created_at.desc())
            .first()
        )
        if not cycle:
            return {
                "has_cycle": False,
                "cycle_id": None,
                "protocol_version": None,
                "rounds_completed": [],
                "r3_to_r4_retention_delta_observed": None,
                "r3_to_r4_note": "DISPLAY_ONLY_NOT_A_PREDICTOR",
                "intervening_practice_count": 0,
                "intervening_revision_count": 0,
                "retention_classification": "NOT_OBSERVED",
            }

        rounds = (
            self.db.query(LongitudinalRoundRecord)
            .filter(LongitudinalRoundRecord.cycle_id == cycle.id)
            .order_by(LongitudinalRoundRecord.round_number.asc())
            .all()
        )
        completed_map: Dict[int, LongitudinalRoundRecord] = {}
        rounds_out = []
        for r in rounds:
            sub_at = ensure_utc(r.submitted_at) if r.submitted_at else None
            if r.lifecycle_state == "COMPLETED" and (sub_at is None or sub_at <= cutoff):
                completed_map[r.round_number] = r
                rounds_out.append(
                    {
                        "round_number": r.round_number,
                        "status": r.lifecycle_state,
                        "normalized_score": r.normalized_score,
                        "submitted_at": sub_at.isoformat() if sub_at else None,
                    }
                )

        r3 = completed_map.get(3)
        r4 = completed_map.get(4)
        r3_r4_delta: Optional[float] = None
        if r3 and r4 and r3.normalized_score is not None and r4.normalized_score is not None:
            r3_r4_delta = round(r4.normalized_score - r3.normalized_score, 4)

        exposures = (
            self.db.query(InterventionExposure)
            .filter(InterventionExposure.cycle_id == cycle.id)
            .all()
        )
        intervening_practice = 0
        intervening_revision = 0
        if r3 and r3.submitted_at:
            r3_dt = ensure_utc(r3.submitted_at)
            r4_dt = ensure_utc(r4.submitted_at) if (r4 and r4.submitted_at) else cutoff
            for ex in exposures:
                ex_dt = ensure_utc(ex.occurred_at)
                if r3_dt < ex_dt <= r4_dt:
                    itype = str(ex.intervention_type or "").upper()
                    if "REV" in itype:
                        intervening_revision += 1
                    else:
                        intervening_practice += 1

        if r4 is None:
            retention_cls = "NOT_OBSERVED"
        elif intervening_practice > 0 or intervening_revision > 0:
            retention_cls = "INTERVENTION_ASSISTED"
        else:
            retention_cls = "UNASSISTED"

        return {
            "has_cycle": True,
            "cycle_id": cycle.id,
            "protocol_version": cycle.protocol.version if cycle.protocol else None,
            "rounds_completed": sorted(completed_map.keys()),
            "round_summaries": rounds_out,
            "r3_to_r4_retention_delta_observed": r3_r4_delta,
            "r3_to_r4_note": "DISPLAY_ONLY_NOT_A_PREDICTOR",
            "intervening_practice_count": intervening_practice,
            "intervening_revision_count": intervening_revision,
            "retention_classification": retention_cls,
        }
