"""
Longitudinal Assessment Service (Phase E.2).

Coordinates SQLAlchemy persistence, transactional concurrency/idempotency guards,
server-authoritative UTC timing, LearningEvent integration, and security contracts
for the 5-round longitudinal assessment architecture.
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any, Callable, Dict, List, Optional, Sequence

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.security import verify_curriculum_standard_access, verify_student_ownership
from backend.app.domain.enums import EventType, RevisionCompletionState, UserRole
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    CycleLifecycleState,
    GuardianAuthorizationStatus,
    InterventionType,
    ObservationValidity,
    ROUND_TYPE_BY_NUMBER,
    RoundLifecycleState,
    TERMINAL_CYCLE_STATES,
    build_question_snapshot,
    can_start_round,
    classify_round_validity,
    compute_protocol_digest,
    compute_r4_r5_windows,
    ensure_utc,
    evaluate_r2_completion,
    strip_answer_key,
    validate_protocol_config,
)
from backend.app.models.adaptive_models import LearningEvent, RevisionPlan, TeacherAction
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    InterventionExposure,
    LongitudinalCycle,
    LongitudinalRoundRecord,
    ResearchApprovalRecord,
    ResearchPseudonym,
    RoundItemAssignment,
)
from backend.app.services.event_recorder import EventRecorderService
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector

ClockFn = Callable[[], datetime]


class LongitudinalError(Exception):
    """Base domain/service error for longitudinal assessments."""


class LongitudinalNotFoundError(LongitudinalError):
    pass


class LongitudinalValidationError(LongitudinalError):
    pass


class LongitudinalConflictError(LongitudinalError):
    pass


class LongitudinalAuthorizationError(LongitudinalError):
    pass


def _default_clock() -> datetime:
    return datetime.now(timezone.utc)


class LongitudinalAssessmentService:
    """Server-authoritative persistence & state-machine orchestrator."""

    def __init__(self, clock: Optional[ClockFn] = None) -> None:
        self._clock: ClockFn = clock or _default_clock

    def _now(self, override: Optional[datetime] = None) -> datetime:
        return ensure_utc(override) if override is not None else ensure_utc(self._clock())

    # ------------------------------------------------------------------
    # Protocol Management
    # ------------------------------------------------------------------

    def ensure_default_protocol(self, db: Session) -> AssessmentProtocol:
        """Idempotently seed the provisional v1.0 protocol without enrolling students."""
        existing = (
            db.query(AssessmentProtocol)
            .filter(AssessmentProtocol.version == "v1.0-provisional")
            .first()
        )
        if existing:
            return existing
        return self.create_protocol(
            db,
            version="v1.0-provisional",
            name="Provisional 5-Round Longitudinal Protocol (v1.0)",
            r1_item_count=5,
            r3_item_count=5,
            r4_item_count=5,
            r5_item_count=5,
            r2_min_practice_attempts=3,
            r2_require_completed_event=True,
            r3_mastery_threshold=0.60,
            r4_min_delay_hours=120,
            r4_target_delay_hours=168,
            r4_max_delay_hours=240,
            r5_min_delay_hours=432,
            r5_target_delay_hours=504,
            r5_max_delay_hours=672,
            is_active=True,
        )

    def ensure_mode_protocol(self, db: Session, selection_mode: str) -> AssessmentProtocol:
        """Idempotently seed/fetch a mode-specific v1.0 protocol."""
        if selection_mode == "STRICT_RESEARCH":
            ver = "v1.0-strict-research"
            name = "Provisional 5-Round Strict Research Protocol (v1.0)"
        elif selection_mode == "LEARNING_PRACTICE":
            ver = "v1.0-learning-practice"
            name = "Provisional 5-Round Learning Practice Protocol (v1.0)"
        else:
            return self.ensure_default_protocol(db)

        existing = db.query(AssessmentProtocol).filter(AssessmentProtocol.version == ver).first()
        if existing:
            return existing
        return self.create_protocol(
            db,
            version=ver,
            name=name,
            r1_item_count=5,
            r3_item_count=5,
            r4_item_count=5,
            r5_item_count=5,
            r2_min_practice_attempts=3,
            r2_require_completed_event=True,
            r3_mastery_threshold=0.60,
            r4_min_delay_hours=120,
            r4_target_delay_hours=168,
            r4_max_delay_hours=240,
            r5_min_delay_hours=432,
            r5_target_delay_hours=504,
            r5_max_delay_hours=672,
            question_selection_policy=selection_mode,
            is_active=True,
        )

    def create_protocol(
        self,
        db: Session,
        *,
        version: str,
        name: str,
        r1_item_count: int = 5,
        r3_item_count: int = 5,
        r4_item_count: int = 5,
        r5_item_count: int = 5,
        r2_min_practice_attempts: int = 3,
        r2_require_completed_event: bool = True,
        r3_mastery_threshold: float = 0.60,
        r4_min_delay_hours: int = 120,
        r4_target_delay_hours: int = 168,
        r4_max_delay_hours: int = 240,
        r5_min_delay_hours: int = 432,
        r5_target_delay_hours: int = 504,
        r5_max_delay_hours: int = 672,
        question_selection_policy: str = "DISJOINT_UNSEEN_FIRST",
        scoring_policy: str = "NORMALIZED_BINARY_NO_NEGATIVE",
        is_active: bool = True,
    ) -> AssessmentProtocol:
        try:
            validate_protocol_config(
                r1_item_count=r1_item_count,
                r3_item_count=r3_item_count,
                r4_item_count=r4_item_count,
                r5_item_count=r5_item_count,
                r2_min_practice_attempts=r2_min_practice_attempts,
                r3_mastery_threshold=r3_mastery_threshold,
                r4_min_delay_hours=r4_min_delay_hours,
                r4_target_delay_hours=r4_target_delay_hours,
                r4_max_delay_hours=r4_max_delay_hours,
                r5_min_delay_hours=r5_min_delay_hours,
                r5_target_delay_hours=r5_target_delay_hours,
                r5_max_delay_hours=r5_max_delay_hours,
                question_selection_policy=question_selection_policy,
                scoring_policy=scoring_policy,
            )
        except ValueError as exc:
            raise LongitudinalValidationError(str(exc)) from exc

        params = {
            "version": version,
            "r1_item_count": r1_item_count,
            "r3_item_count": r3_item_count,
            "r4_item_count": r4_item_count,
            "r5_item_count": r5_item_count,
            "r2_min_practice_attempts": r2_min_practice_attempts,
            "r2_require_completed_event": r2_require_completed_event,
            "r3_mastery_threshold": r3_mastery_threshold,
            "r4_min_delay_hours": r4_min_delay_hours,
            "r4_target_delay_hours": r4_target_delay_hours,
            "r4_max_delay_hours": r4_max_delay_hours,
            "r5_min_delay_hours": r5_min_delay_hours,
            "r5_target_delay_hours": r5_target_delay_hours,
            "r5_max_delay_hours": r5_max_delay_hours,
            "question_selection_policy": question_selection_policy,
            "scoring_policy": scoring_policy,
        }
        proto = AssessmentProtocol(
            version=version,
            name=name,
            is_active=is_active,
            is_immutable_locked=False,
            r1_item_count=r1_item_count,
            r3_item_count=r3_item_count,
            r4_item_count=r4_item_count,
            r5_item_count=r5_item_count,
            r2_min_practice_attempts=r2_min_practice_attempts,
            r2_require_completed_event=r2_require_completed_event,
            r3_mastery_threshold=r3_mastery_threshold,
            r4_min_delay_hours=r4_min_delay_hours,
            r4_target_delay_hours=r4_target_delay_hours,
            r4_max_delay_hours=r4_max_delay_hours,
            r5_min_delay_hours=r5_min_delay_hours,
            r5_target_delay_hours=r5_target_delay_hours,
            r5_max_delay_hours=r5_max_delay_hours,
            question_selection_policy=question_selection_policy,
            scoring_policy=scoring_policy,
            config_digest=compute_protocol_digest(params),
        )
        db.add(proto)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise LongitudinalConflictError(f"Protocol version '{version}' already exists.") from exc
        return proto

    def update_protocol_parameters(
        self, db: Session, protocol_id: str, **updates: Any
    ) -> AssessmentProtocol:
        """Rejects mutation once a protocol is locked by an active/historical cycle."""
        proto = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == protocol_id).first()
        if not proto:
            raise LongitudinalNotFoundError("AssessmentProtocol not found.")
        if proto.is_immutable_locked:
            raise LongitudinalConflictError(
                f"Protocol '{proto.version}' is locked by existing cycles; create a new version instead."
            )
        for key, val in updates.items():
            if hasattr(proto, key):
                setattr(proto, key, val)
        db.flush()
        return proto

    # ------------------------------------------------------------------
    # Security & Ownership Contracts
    # ------------------------------------------------------------------

    def enforce_student_and_curriculum_access(
        self,
        db: Session,
        *,
        student_id: str,
        topic_id: str,
        current_user: Optional[User] = None,
    ) -> tuple[StudentProfile, Topic]:
        student = db.query(StudentProfile).filter(StudentProfile.id == student_id).first()
        if not student:
            raise LongitudinalNotFoundError("StudentProfile not found.")

        topic_row = (
            db.query(Topic, Standard.id)
            .join(Chapter, Topic.chapter_id == Chapter.id)
            .join(Subject, Chapter.subject_id == Subject.id)
            .join(Standard, Subject.standard_id == Standard.id)
            .filter(Topic.id == topic_id)
            .first()
        )
        if not topic_row:
            raise LongitudinalNotFoundError("Topic not found.")
        topic, standard_id = topic_row

        if current_user is not None:
            try:
                verify_student_ownership(
                    current_user=current_user, target_student_id=student.id, db=db
                )
                verify_curriculum_standard_access(
                    current_user=current_user, db=db, standard_id=standard_id
                )
            except Exception as exc:
                raise LongitudinalAuthorizationError(getattr(exc, "detail", str(exc))) from exc

        from backend.app.services.recommendation_engine import RecommendationEngineService
        if not RecommendationEngineService.is_eligible_curriculum_topic(db, student, topic):
            raise LongitudinalAuthorizationError("Topic is outside active Standard 11-12 curriculum scope.")

        return student, topic

    # ------------------------------------------------------------------
    # Cycle & Round Lifecycle
    # ------------------------------------------------------------------

    def create_cycle(
        self,
        db: Session,
        *,
        student_id: str,
        topic_id: str,
        protocol_version: Optional[str] = None,
        current_user: Optional[User] = None,
        require_research_consent: bool = False,
        now_utc: Optional[datetime] = None,
    ) -> LongitudinalCycle:
        """Create a new active cycle, enforcing single-active-cycle DB uniqueness."""
        self.enforce_student_and_curriculum_access(
            db, student_id=student_id, topic_id=topic_id, current_user=current_user
        )
        now = self._now(now_utc)

        if protocol_version:
            proto = (
                db.query(AssessmentProtocol)
                .filter(AssessmentProtocol.version == protocol_version, AssessmentProtocol.is_active == True)
                .first()
            )
            if not proto:
                raise LongitudinalNotFoundError(f"Active protocol '{protocol_version}' not found.")
        else:
            proto = self.ensure_default_protocol(db)

        if require_research_consent or proto.question_selection_policy == "STRICT_RESEARCH":
            self.verify_research_authorization(db, student_id=student_id, protocol=proto, now_utc=now)
        if proto.question_selection_policy == "STRICT_RESEARCH":
            ok_cap, avail_cnt, req_cnt = LongitudinalQuestionSelector.check_strict_capacity(
                db, student_id=student_id, topic_id=topic_id, protocol=proto
            )
            if not ok_cap:
                raise LongitudinalValidationError(
                    f"Insufficient unseen approved items for STRICT_RESEARCH protocol '{proto.version}': "
                    f"need {req_cnt}, found {avail_cnt}."
                )

        proto.is_immutable_locked = True
        lock_key = f"{student_id}:{topic_id}"

        cycle = LongitudinalCycle(
            student_id=student_id,
            topic_id=topic_id,
            protocol_id=proto.id,
            lifecycle_state=CycleLifecycleState.NOT_STARTED.value,
            current_round=1,
            active_lock_key=lock_key,
            started_at=now,
        )
        db.add(cycle)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise LongitudinalConflictError(
                "An active longitudinal cycle already exists for this student and topic."
            ) from exc

        item_counts = {
            1: proto.r1_item_count,
            2: 0,
            3: proto.r3_item_count,
            4: proto.r4_item_count,
            5: proto.r5_item_count,
        }
        delays = {
            1: None,
            2: None,
            3: None,
            4: float(proto.r4_target_delay_hours),
            5: float(proto.r5_target_delay_hours),
        }

        for r_num in range(1, 6):
            r_state = (
                RoundLifecycleState.AVAILABLE.value
                if r_num == 1
                else RoundLifecycleState.NOT_STARTED.value
            )
            rec = LongitudinalRoundRecord(
                cycle_id=cycle.id,
                round_number=r_num,
                round_type=ROUND_TYPE_BY_NUMBER[r_num].value,
                lifecycle_state=r_state,
                observation_validity=ObservationValidity.PENDING.value,
                outcome_available=False,
                expected_item_count=item_counts[r_num],
                scheduled_delay_hours=delays[r_num],
                available_at=now if r_num == 1 else None,
            )
            db.add(rec)
        db.flush()
        return cycle

    def _get_cycle_and_rounds(
        self, db: Session, cycle_id: str, current_user: Optional[User] = None
    ) -> tuple[LongitudinalCycle, Dict[int, LongitudinalRoundRecord]]:
        cycle = db.query(LongitudinalCycle).filter(LongitudinalCycle.id == cycle_id).first()
        if not cycle:
            raise LongitudinalNotFoundError("LongitudinalCycle not found.")
        if current_user is not None:
            self.enforce_student_and_curriculum_access(
                db, student_id=cycle.student_id, topic_id=cycle.topic_id, current_user=current_user
            )
        rows = (
            db.query(LongitudinalRoundRecord)
            .filter(LongitudinalRoundRecord.cycle_id == cycle.id)
            .all()
        )
        return cycle, {r.round_number: r for r in rows}

    def refresh_cycle_expirations(
        self,
        db: Session,
        cycle_id: str,
        *,
        now_utc: Optional[datetime] = None,
    ) -> LongitudinalCycle:
        """
        Server-authoritative window expiration check.

        Missed R4 policy: if R4 expires, record CENSORED_MISSING without creating
        a forgetting label, record r4_retrieval_occurred=False on R5, and keep R5
        eligible for follow-up. Cycle expires only when R5 also expires.
        """
        now = self._now(now_utc)
        cycle, rounds = self._get_cycle_and_rounds(db, cycle_id)
        if cycle.lifecycle_state in TERMINAL_CYCLE_STATES:
            return cycle

        r4 = rounds.get(4)
        r5 = rounds.get(5)

        if r4 and r4.lifecycle_state in (
            RoundLifecycleState.NOT_STARTED.value,
            RoundLifecycleState.AVAILABLE.value,
            RoundLifecycleState.IN_PROGRESS.value,
            RoundLifecycleState.INTERRUPTED.value,
        ) and r4.expires_at is not None and now > ensure_utc(r4.expires_at):
            answered_count = (
                db.query(RoundItemAssignment)
                .filter(
                    RoundItemAssignment.round_record_id == r4.id,
                    RoundItemAssignment.answered_at.isnot(None),
                )
                .count()
            )
            had_partial_exposure = (
                answered_count > 0
                or r4.started_at is not None
                or r4.lifecycle_state
                in (RoundLifecycleState.IN_PROGRESS.value, RoundLifecycleState.INTERRUPTED.value)
            )
            r4.lifecycle_state = RoundLifecycleState.EXPIRED.value
            r4.observation_validity = ObservationValidity.CENSORED_MISSING.value
            r4.outcome_available = False
            if had_partial_exposure:
                confirmed_retrieval = answered_count > 0
                r4.eligibility_reason_code = (
                    "R4_EXPIRED_AFTER_PARTIAL_EXPOSURE"
                    if confirmed_retrieval
                    else "R4_EXPIRED_AFTER_POTENTIAL_EXPOSURE"
                )
                if r5:
                    r5.r4_retrieval_occurred = True
                self.record_intervention_exposure(
                    db,
                    cycle_id=cycle.id,
                    intervention_type=InterventionType.ASSESSMENT_RETRIEVAL.value,
                    occurred_at=r4.started_at or now,
                    source_system="longitudinal_r4_partial_expiry",
                    source_reference_id=r4.id,
                    details={
                        "partial_exposure": True,
                        "confirmed_retrieval": confirmed_retrieval,
                        "potential_exposure_only": not confirmed_retrieval,
                        "answered_count": answered_count,
                        "started": r4.started_at is not None,
                    },
                )
            else:
                r4.eligibility_reason_code = "R4_WINDOW_EXPIRED_MISSED"
                if r5:
                    r5.r4_retrieval_occurred = False
            if r5 and r5.lifecycle_state == RoundLifecycleState.NOT_STARTED.value:
                r5.lifecycle_state = RoundLifecycleState.AVAILABLE.value
            cycle.current_round = 5

        if r5 and r5.lifecycle_state in (
            RoundLifecycleState.NOT_STARTED.value,
            RoundLifecycleState.AVAILABLE.value,
            RoundLifecycleState.IN_PROGRESS.value,
            RoundLifecycleState.INTERRUPTED.value,
        ) and r5.expires_at is not None and now > ensure_utc(r5.expires_at):
            r5.lifecycle_state = RoundLifecycleState.EXPIRED.value
            r5.observation_validity = ObservationValidity.CENSORED_MISSING.value
            r5.outcome_available = False
            r5.eligibility_reason_code = "R5_WINDOW_EXPIRED_MISSED"
            cycle.lifecycle_state = CycleLifecycleState.EXPIRED.value
            cycle.active_lock_key = None
            cycle.completed_at = now

        db.flush()
        return cycle

    def start_round(
        self,
        db: Session,
        *,
        cycle_id: str,
        round_number: int,
        question_ids: Optional[Sequence[str]] = None,
        current_user: Optional[User] = None,
        now_utc: Optional[datetime] = None,
    ) -> tuple[LongitudinalRoundRecord, List[RoundItemAssignment]]:
        """
        Start or resume an eligible round and lock immutable item snapshots.
        """
        now = self._now(now_utc)
        self.refresh_cycle_expirations(db, cycle_id, now_utc=now)
        cycle, rounds = self._get_cycle_and_rounds(db, cycle_id, current_user=current_user)

        if cycle.lifecycle_state in TERMINAL_CYCLE_STATES:
            raise LongitudinalConflictError(f"Cycle is in terminal state '{cycle.lifecycle_state}'.")

        rec = rounds.get(round_number)
        if not rec:
            raise LongitudinalNotFoundError(f"Round {round_number} not found.")

        prior = rounds.get(round_number - 1)
        eligible, reason = can_start_round(
            round_number=round_number,
            round_state=rec.lifecycle_state,
            prior_round_state=prior.lifecycle_state if prior else None,
            available_at=rec.available_at,
            expires_at=rec.expires_at,
            now_utc=now,
        )
        if not eligible:
            raise LongitudinalConflictError(f"Cannot start round {round_number}: {reason}.")

        proto_check = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
        if proto_check and proto_check.question_selection_policy == "STRICT_RESEARCH":
            self.verify_research_authorization(db, student_id=cycle.student_id, protocol=proto_check, now_utc=now)

        # If resuming an IN_PROGRESS or INTERRUPTED round, never reassign items.
        existing_items = (
            db.query(RoundItemAssignment)
            .filter(RoundItemAssignment.round_record_id == rec.id)
            .order_by(RoundItemAssignment.item_order.asc())
            .all()
        )
        if existing_items:
            if rec.lifecycle_state == RoundLifecycleState.INTERRUPTED.value:
                rec.lifecycle_state = RoundLifecycleState.IN_PROGRESS.value
                db.flush()
            return rec, existing_items

        # Formal rounds R1/R3/R4/R5 lock immutable question snapshots on first start.
        created_items: List[RoundItemAssignment] = []
        if round_number != 2:
            proto = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
            if question_ids is None:
                try:
                    selected_specs = LongitudinalQuestionSelector.select_items_for_round(
                        db,
                        cycle=cycle,
                        protocol=proto,
                        round_number=round_number,
                        required_count=rec.expected_item_count,
                    )
                except ValueError as exc:
                    raise LongitudinalValidationError(str(exc)) from exc

                any_fallback = any(s.is_repeated_fallback for s in selected_specs)
                if any_fallback:
                    rec.eligibility_reason_code = "LEARNING_PRACTICE_REPEATED_FALLBACK"
                    cycle.research_eligible = False
                    cycle.research_eligibility_reason = "LEARNING_PRACTICE_REPEATED_FALLBACK"

                for idx, spec in enumerate(selected_specs, start=1):
                    mcq = spec.question
                    q_ver, snapshot = build_question_snapshot(mcq)
                    assignment = RoundItemAssignment(
                        round_record_id=rec.id,
                        question_id=mcq.id,
                        question_version=q_ver,
                        content_snapshot_json=snapshot,
                        scoring_version="v1_binary",
                        item_order=idx,
                        prior_exposure_count=spec.prior_exposure_count,
                        assigned_at=now,
                        hint_used=False,
                        exposure_metadata_json=spec.exposure_metadata,
                        is_locked=False,
                    )
                    db.add(assignment)
                    created_items.append(assignment)
            else:
                if len(question_ids) != rec.expected_item_count:
                    raise LongitudinalValidationError(
                        f"Round {round_number} requires exactly {rec.expected_item_count} question_ids."
                    )
                if len(set(question_ids)) != len(question_ids):
                    raise LongitudinalValidationError("Duplicate question_ids in single round assignment.")

                for idx, qid in enumerate(question_ids, start=1):
                    mcq = db.query(MCQQuestion).filter(MCQQuestion.id == qid).first()
                    if not mcq:
                        raise LongitudinalNotFoundError(f"MCQQuestion '{qid}' not found.")
                    q_ver, snapshot = build_question_snapshot(mcq)

                    prior_exp = (
                        db.query(func.count(RoundItemAssignment.id))
                        .join(
                            LongitudinalRoundRecord,
                            RoundItemAssignment.round_record_id == LongitudinalRoundRecord.id,
                        )
                        .join(LongitudinalCycle, LongitudinalRoundRecord.cycle_id == LongitudinalCycle.id)
                        .filter(
                            LongitudinalCycle.student_id == cycle.student_id,
                            RoundItemAssignment.question_id == qid,
                        )
                        .scalar()
                        or 0
                    )

                    assignment = RoundItemAssignment(
                        round_record_id=rec.id,
                        question_id=mcq.id,
                        question_version=q_ver,
                        content_snapshot_json=snapshot,
                        scoring_version="v1_binary",
                        item_order=idx,
                        prior_exposure_count=int(prior_exp),
                        assigned_at=now,
                        hint_used=False,
                        exposure_metadata_json={
                            "selection_policy": "EXPLICIT_CALLER_IDS",
                            "language_provenance": "UNVERIFIED_NO_ITEM_LANGUAGE_COLUMN",
                        },
                        is_locked=False,
                    )
                    db.add(assignment)
                    created_items.append(assignment)

        rec.lifecycle_state = RoundLifecycleState.IN_PROGRESS.value
        rec.started_at = rec.started_at or now
        if round_number in (4, 5) and cycle.r3_prediction_cutoff_at is not None:
            delta_h = (now - ensure_utc(cycle.r3_prediction_cutoff_at)).total_seconds() / 3600.0
            rec.actual_delay_hours = round(delta_h, 4)

        cycle.lifecycle_state = CycleLifecycleState.IN_PROGRESS.value
        cycle.current_round = round_number
        cycle.version += 1
        db.flush()
        return rec, created_items

    def interrupt_round(
        self, db: Session, *, cycle_id: str, round_number: int, current_user: Optional[User] = None
    ) -> LongitudinalRoundRecord:
        cycle, rounds = self._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        rec = rounds.get(round_number)
        if not rec or rec.lifecycle_state != RoundLifecycleState.IN_PROGRESS.value:
            raise LongitudinalConflictError("Only an IN_PROGRESS round can be marked INTERRUPTED.")
        rec.lifecycle_state = RoundLifecycleState.INTERRUPTED.value
        db.flush()
        return rec

    def save_item_response(
        self,
        db: Session,
        *,
        round_record_id: str,
        question_id: str,
        selected_option: str,
        response_time_ms: Optional[int] = None,
        now_utc: Optional[datetime] = None,
    ) -> RoundItemAssignment:
        """Save an in-progress response; rejects locked/submitted rounds."""
        now = self._now(now_utc)
        rec = db.query(LongitudinalRoundRecord).filter(LongitudinalRoundRecord.id == round_record_id).first()
        if not rec:
            raise LongitudinalNotFoundError("LongitudinalRoundRecord not found.")
        if rec.lifecycle_state not in (
            RoundLifecycleState.IN_PROGRESS.value,
            RoundLifecycleState.INTERRUPTED.value,
        ):
            raise LongitudinalConflictError(f"Cannot modify round in state '{rec.lifecycle_state}'.")

        item = (
            db.query(RoundItemAssignment)
            .filter(
                RoundItemAssignment.round_record_id == round_record_id,
                RoundItemAssignment.question_id == question_id,
            )
            .first()
        )
        if not item:
            raise LongitudinalNotFoundError("RoundItemAssignment not found.")
        if item.is_locked:
            raise LongitudinalConflictError("Item response is locked after final submission.")

        item.selected_option = selected_option.upper()
        item.response_time_ms = response_time_ms
        item.answered_at = now
        db.flush()
        return item

    def complete_r2_practice(
        self,
        db: Session,
        *,
        cycle_id: str,
        active_practice_duration_seconds: Optional[int] = None,
        current_user: Optional[User] = None,
        now_utc: Optional[datetime] = None,
    ) -> LongitudinalRoundRecord:
        """
        Server-authoritative R2 completion: verifies actual LearningEvent counts
        before unlocking R3. Rejects arbitrary client declarations.
        """
        now = self._now(now_utc)
        cycle, rounds = self._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        r2 = rounds.get(2)
        r3 = rounds.get(3)
        if not r2 or not r3:
            raise LongitudinalNotFoundError("Cycle rounds incomplete.")
        if r2.lifecycle_state == RoundLifecycleState.COMPLETED.value:
            return r2
        if rounds[1].lifecycle_state != RoundLifecycleState.COMPLETED.value:
            raise LongitudinalConflictError("Round 1 must be completed before completing Round 2.")

        proto = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
        anchor_start = ensure_utc(rounds[1].submitted_at or cycle.started_at or now)
        r2_events = (
            db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == cycle.student_id,
                LearningEvent.topic_id == cycle.topic_id,
                LearningEvent.timestamp >= anchor_start,
                LearningEvent.event_type.in_([EventType.PRACTICE, EventType.LEARN]),
            )
            .all()
        )
        practice_attempts = sum(1 for ev in r2_events if ev.event_type == EventType.PRACTICE)
        has_event = len(r2_events) > 0

        ok, reason = evaluate_r2_completion(
            practice_attempts=practice_attempts,
            min_practice_attempts=proto.r2_min_practice_attempts,
            has_completed_event=has_event,
            require_completed_event=proto.r2_require_completed_event,
        )
        if not ok:
            raise LongitudinalConflictError(f"R2 criteria not satisfied: {reason}.")

        r2.lifecycle_state = RoundLifecycleState.COMPLETED.value
        r2.observation_validity = ObservationValidity.VALID.value
        r2.outcome_available = True
        r2.started_at = r2.started_at or anchor_start
        r2.submitted_at = now
        r2.active_practice_duration_seconds = active_practice_duration_seconds
        r2.observed_item_count = practice_attempts

        r3.lifecycle_state = RoundLifecycleState.AVAILABLE.value
        r3.available_at = now
        cycle.current_round = 3
        db.flush()
        return r2

    def submit_round(
        self,
        db: Session,
        *,
        cycle_id: str,
        round_number: int,
        responses: Sequence[Dict[str, Any]],
        idempotency_key: Optional[str] = None,
        current_user: Optional[User] = None,
        now_utc: Optional[datetime] = None,
    ) -> LongitudinalRoundRecord:
        """
        Grade formal round (R1, R3, R4, R5) using immutable content snapshots,
        lock responses, record LearningEvent, and schedule downstream rounds.
        """
        if round_number == 2:
            raise LongitudinalValidationError("Use complete_r2_practice for Round 2.")

        now = self._now(now_utc)
        cycle, rounds = self._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        rec = rounds.get(round_number)
        if not rec:
            raise LongitudinalNotFoundError(f"Round {round_number} not found.")

        if rec.lifecycle_state == RoundLifecycleState.COMPLETED.value:
            if idempotency_key and rec.submission_idempotency_key == idempotency_key:
                return rec
            raise LongitudinalConflictError(f"Round {round_number} is already submitted and immutable.")

        if rec.lifecycle_state not in (
            RoundLifecycleState.IN_PROGRESS.value,
            RoundLifecycleState.INTERRUPTED.value,
        ):
            raise LongitudinalConflictError(f"Cannot submit round in state '{rec.lifecycle_state}'.")

        if rec.expires_at is not None and now > ensure_utc(rec.expires_at):
            self.refresh_cycle_expirations(db, cycle_id, now_utc=now)
            raise LongitudinalConflictError(f"Round {round_number} window expired before submission.")

        proto_check = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
        if proto_check and proto_check.question_selection_policy == "STRICT_RESEARCH":
            self.verify_research_authorization(db, student_id=cycle.student_id, protocol=proto_check, now_utc=now)

        assignments = (
            db.query(RoundItemAssignment)
            .filter(RoundItemAssignment.round_record_id == rec.id)
            .order_by(RoundItemAssignment.item_order.asc())
            .all()
        )
        by_qid = {a.question_id: a for a in assignments}
        resp_map = {r["question_id"]: r for r in responses}

        correct_count = 0
        observed_count = 0
        for qid, item in by_qid.items():
            if qid in resp_map:
                r_data = resp_map[qid]
                sel = str(r_data["selected_option"]).upper()
                correct_opt = str(item.content_snapshot_json["correct_option"]).upper()
                is_corr = sel == correct_opt
                item.selected_option = sel
                item.is_correct = is_corr
                item.score_awarded = 1.0 if is_corr else 0.0
                item.response_time_ms = r_data.get("response_time_ms")
                item.hint_used = False  # Formal rounds never permit hints
                item.answered_at = item.answered_at or now
                observed_count += 1
                if is_corr:
                    correct_count += 1
            item.is_locked = True

        norm_score = round(correct_count / rec.expected_item_count, 6) if rec.expected_item_count > 0 else 0.0

        # Count intervening exposures since R3 cutoff for R4/R5 validity classification.
        inter_practice = 0
        inter_revision = 0
        if round_number in (4, 5) and cycle.r3_prediction_cutoff_at is not None:
            self.sync_intervening_exposures(db, cycle=cycle, up_to_utc=now)
            cutoff = ensure_utc(cycle.r3_prediction_cutoff_at)
            exposures = (
                db.query(InterventionExposure)
                .filter(
                    InterventionExposure.cycle_id == cycle.id,
                    InterventionExposure.occurred_at > cutoff,
                    InterventionExposure.occurred_at <= now,
                )
                .all()
            )
            for exp in exposures:
                if exp.intervention_type in (
                    InterventionType.GUIDED_PRACTICE.value,
                    InterventionType.INDEPENDENT_PRACTICE.value,
                ):
                    inter_practice += 1
                elif exp.intervention_type == InterventionType.REVISION_ACTIVITY.value:
                    inter_revision += 1

        validity, reason_code = classify_round_validity(
            round_number=round_number,
            submitted_at=now,
            available_at=rec.available_at,
            expires_at=rec.expires_at,
            expected_item_count=rec.expected_item_count,
            observed_item_count=observed_count,
            intervening_practice_count=inter_practice,
            intervening_revision_count=inter_revision,
        )

        rec.lifecycle_state = RoundLifecycleState.COMPLETED.value
        rec.observation_validity = validity
        rec.outcome_available = True
        rec.eligibility_reason_code = reason_code
        rec.submitted_at = now
        if rec.started_at is not None:
            rec.assessment_duration_seconds = max(0, int((now - ensure_utc(rec.started_at)).total_seconds()))
        rec.observed_item_count = observed_count
        rec.correct_count = correct_count
        rec.normalized_score = norm_score
        rec.intervening_practice_count = inter_practice
        rec.intervening_revision_count = inter_revision
        rec.submission_idempotency_key = idempotency_key or f"submit-{rec.id}-{uuid.uuid4()}"
        rec.version += 1

        # Emit single authoritative LearningEvent via EventRecorderService.
        ev_type = EventType.MCQ_ATTEMPT if round_number in (1, 3) else EventType.REVISION
        EventRecorderService.record_event(
            db=db,
            student_id=cycle.student_id,
            topic_id=cycle.topic_id,
            event_type=ev_type,
            timestamp=now,
            session_id=cycle.id,
            score=norm_score * 100.0,
            correctness=(norm_score >= 0.60),
            hint_used=None,
            attempt_number=round_number,
            idempotency_key=f"longitudinal:{rec.id}:submit",
            event_metadata={
                "longitudinal_cycle_id": cycle.id,
                "round_record_id": rec.id,
                "round_number": round_number,
                "round_type": rec.round_type,
                "hint_telemetry_available": False,
            },
        )

        proto = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
        if round_number == 1:
            rounds[2].lifecycle_state = RoundLifecycleState.AVAILABLE.value
            rounds[2].available_at = now
            cycle.current_round = 2
        elif round_number == 3:
            cycle.r3_prediction_cutoff_at = now
            cycle.research_eligible = norm_score >= proto.r3_mastery_threshold
            cycle.research_eligibility_reason = (
                "R3_ACQUISITION_CRITERION_MET" if cycle.research_eligible else "R3_BELOW_ACQUISITION_THRESHOLD"
            )
            windows = compute_r4_r5_windows(
                now,
                r4_min_delay_hours=proto.r4_min_delay_hours,
                r4_max_delay_hours=proto.r4_max_delay_hours,
                r5_min_delay_hours=proto.r5_min_delay_hours,
                r5_max_delay_hours=proto.r5_max_delay_hours,
            )
            rounds[4].available_at = windows["r4_available_at"]
            rounds[4].expires_at = windows["r4_expires_at"]
            rounds[4].lifecycle_state = RoundLifecycleState.AVAILABLE.value
            rounds[5].available_at = windows["r5_available_at"]
            rounds[5].expires_at = windows["r5_expires_at"]
            cycle.lifecycle_state = CycleLifecycleState.AWAITING_DELAYED_ASSESSMENT.value
            cycle.current_round = 4
        elif round_number == 4:
            self.record_intervention_exposure(
                db,
                cycle_id=cycle.id,
                intervention_type=InterventionType.ASSESSMENT_RETRIEVAL.value,
                occurred_at=now,
                source_system="longitudinal_r4_submit",
                source_reference_id=rec.id,
                details={"round_number": 4, "normalized_score": norm_score},
            )
            rounds[5].r4_retrieval_occurred = True
            rounds[5].lifecycle_state = RoundLifecycleState.AVAILABLE.value
            cycle.lifecycle_state = CycleLifecycleState.AWAITING_DELAYED_ASSESSMENT.value
            cycle.current_round = 5
        elif round_number == 5:
            cycle.lifecycle_state = CycleLifecycleState.COMPLETED.value
            cycle.active_lock_key = None
            cycle.completed_at = now

        db.flush()
        return rec

    def withdraw_cycle(
        self,
        db: Session,
        *,
        cycle_id: str,
        reason: Optional[str] = None,
        current_user: Optional[User] = None,
        now_utc: Optional[datetime] = None,
    ) -> LongitudinalCycle:
        now = self._now(now_utc)
        cycle, _ = self._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        if cycle.lifecycle_state in TERMINAL_CYCLE_STATES:
            raise LongitudinalConflictError(f"Cycle already in terminal state '{cycle.lifecycle_state}'.")
        cycle.lifecycle_state = CycleLifecycleState.WITHDRAWN.value
        cycle.active_lock_key = None
        cycle.withdrawn_at = now
        cycle.withdrawal_reason = reason
        db.flush()
        return cycle

    # ------------------------------------------------------------------
    # Intervention Exposure & Pseudonym / Consent Contracts
    # ------------------------------------------------------------------

    def record_intervention_exposure(
        self,
        db: Session,
        *,
        cycle_id: str,
        intervention_type: str,
        occurred_at: datetime,
        source_system: str,
        learning_event_id: Optional[str] = None,
        source_reference_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> InterventionExposure:
        cycle = db.query(LongitudinalCycle).filter(LongitudinalCycle.id == cycle_id).first()
        if not cycle:
            raise LongitudinalNotFoundError("LongitudinalCycle not found.")

        ref_token = learning_event_id or source_reference_id or str(ensure_utc(occurred_at).isoformat())
        dedup_key = f"{cycle.id}:{intervention_type}:{source_system}:{ref_token}"[:160]

        existing = db.query(InterventionExposure).filter(InterventionExposure.dedup_key == dedup_key).first()
        if existing:
            return existing

        exposure = InterventionExposure(
            cycle_id=cycle.id,
            student_id=cycle.student_id,
            topic_id=cycle.topic_id,
            intervention_type=intervention_type,
            occurred_at=ensure_utc(occurred_at),
            learning_event_id=learning_event_id,
            source_system=source_system,
            source_reference_id=source_reference_id,
            dedup_key=dedup_key,
            exposure_details_json=details,
        )
        db.add(exposure)
        db.flush()
        return exposure

    def get_or_create_pseudonym(self, db: Session, student_id: str) -> ResearchPseudonym:
        existing = db.query(ResearchPseudonym).filter(ResearchPseudonym.student_id == student_id).first()
        if existing:
            return existing
        rec = ResearchPseudonym(
            student_id=student_id,
            pseudonym_id=str(uuid.uuid4()),
            consent_status=ConsentStatus.NOT_ASKED.value,
            guardian_authorization_status=GuardianAuthorizationStatus.NOT_REQUIRED_OR_PENDING.value,
        )
        db.add(rec)
        db.flush()
        return rec

    @staticmethod
    def verify_institutional_approval_record(
        db: Session,
        approval_ref: str,
        *,
        protocol_version: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> ResearchApprovalRecord:
        """
        Verify institutional_approval_ref corresponds to a genuine, version-bound,
        non-expired, verifier-attested ResearchApprovalRecord.
        An active Institution record or matching institution code alone is insufficient.
        """
        ref = (approval_ref or "").strip()
        if not ref:
            raise LongitudinalValidationError("Institutional research approval reference is required.")
        now = ensure_utc(now_utc) if now_utc is not None else datetime.now(timezone.utc)
        q = db.query(ResearchApprovalRecord).filter(ResearchApprovalRecord.approval_ref == ref)
        if protocol_version is not None:
            q = q.filter(ResearchApprovalRecord.protocol_version == protocol_version)
        records = q.all()
        if not records:
            raise LongitudinalValidationError(
                f"Research approval reference '{ref}' has no matching version-bound ResearchApprovalRecord."
            )
        for rec in records:
            if rec.verification_status != "VERIFIED" or not rec.verified_by_user_id or rec.verified_at is None:
                continue
            verifier = db.query(User).filter(User.id == rec.verified_by_user_id).first()
            if not verifier or not verifier.is_active or verifier.role not in (UserRole.ADMIN, UserRole.REVIEWER):
                continue
            vf = ensure_utc(rec.valid_from)
            vu = ensure_utc(rec.valid_until)
            if vf < vu and vf <= now <= vu:
                return rec
        raise LongitudinalValidationError(
            f"Research approval reference '{ref}' is not VERIFIED and active for protocol '{protocol_version or 'ANY'}'."
        )

    def sync_intervening_exposures(
        self,
        db: Session,
        *,
        cycle: LongitudinalCycle,
        up_to_utc: datetime,
    ) -> int:
        """Capture TeacherAction, RevisionPlan, and LearningEvent exposures between R3 cutoff and delayed assessment."""
        if cycle.r3_prediction_cutoff_at is None:
            return 0
        cutoff = ensure_utc(cycle.r3_prediction_cutoff_at)
        end_utc = ensure_utc(up_to_utc)
        added = 0

        # 1. Teacher interventions / assignments in the topic after t0
        tas = (
            db.query(TeacherAction)
            .filter(TeacherAction.student_id == cycle.student_id, TeacherAction.topic_id == cycle.topic_id)
            .all()
        )
        for ta in tas:
            # Assigned/cancelled/unstarted teacher actions are NOT enacted treatments.
            status_val = str(getattr(ta, "status", "") or "").upper()
            if status_val == "COMPLETED":
                dt = ensure_utc(ta.completed_at or ta.updated_at)
            elif status_val == "IN_PROGRESS" and ta.started_at is not None:
                dt = ensure_utc(ta.started_at)
            else:
                continue
            if dt and cutoff < dt <= end_utc:
                self.record_intervention_exposure(
                    db,
                    cycle_id=cycle.id,
                    intervention_type=InterventionType.INDEPENDENT_PRACTICE.value,
                    occurred_at=dt,
                    source_system="teacher_intervention",
                    source_reference_id=ta.id,
                    details={
                        "intervention_kind": ta.intervention_kind,
                        "status": status_val,
                        "is_completed": status_val == "COMPLETED",
                    },
                )
                added += 1

        # 2. Revision plans completed after t0 (PENDING/DISMISSED/OVERDUE are assigned-only, not enacted)
        revs = (
            db.query(RevisionPlan)
            .filter(RevisionPlan.student_id == cycle.student_id, RevisionPlan.topic_id == cycle.topic_id)
            .all()
        )
        for rev in revs:
            if rev.completion_state != RevisionCompletionState.COMPLETED:
                continue
            dt = ensure_utc(rev.updated_at or rev.created_at)
            if dt and cutoff < dt <= end_utc:
                self.record_intervention_exposure(
                    db,
                    cycle_id=cycle.id,
                    intervention_type=InterventionType.REVISION_ACTIVITY.value,
                    occurred_at=dt,
                    source_system="revision_plan",
                    source_reference_id=rev.id,
                    details={"completion_state": str(rev.completion_state), "is_completed": True},
                )
                added += 1

        # 3. LearningEvents (practice/learn/revision) strictly after t0
        evs = (
            db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == cycle.student_id,
                LearningEvent.topic_id == cycle.topic_id,
                LearningEvent.timestamp > cutoff,
                LearningEvent.timestamp <= end_utc,
            )
            .all()
        )
        for ev in evs:
            meta = ev.event_metadata or {}
            if meta.get("longitudinal_cycle_id") == cycle.id and meta.get("round_number") in (4, 5):
                continue
            already_logged = (
                db.query(InterventionExposure.id)
                .filter(InterventionExposure.cycle_id == cycle.id, InterventionExposure.learning_event_id == ev.id)
                .first()
            )
            if already_logged:
                continue
            itype = InterventionType.REVISION_ACTIVITY.value if str(ev.event_type) == "EventType.REVISION" or getattr(ev.event_type, "value", "") == "REVISION" else InterventionType.INDEPENDENT_PRACTICE.value
            self.record_intervention_exposure(
                db,
                cycle_id=cycle.id,
                intervention_type=itype,
                occurred_at=ensure_utc(ev.timestamp),
                source_system="learning_event",
                learning_event_id=ev.id,
                details={"event_type": getattr(ev.event_type, "value", str(ev.event_type))},
            )
            added += 1

        return added

    def verify_research_authorization(
        self,
        db: Session,
        *,
        student_id: str,
        protocol: AssessmentProtocol,
        verify_institution_record: bool = False,
        now_utc: Optional[datetime] = None,
    ) -> ResearchPseudonym:
        """Enforce full informed consent, guardian authorization, minor assent, institutional approval, expiry & protocol match."""
        now = self._now(now_utc)
        rec = db.query(ResearchPseudonym).filter(ResearchPseudonym.student_id == student_id).first()
        if not rec or rec.consent_status != ConsentStatus.CONSENTED.value or rec.withdrawn_at is not None:
            raise LongitudinalValidationError("Participant informed research consent is missing or withdrawn.")
        if rec.guardian_authorization_status != GuardianAuthorizationStatus.VERIFIED.value:
            raise LongitudinalValidationError("Verified guardian authorization is required for research participation.")
        if rec.minor_assent_status and rec.minor_assent_status not in ("VERIFIED", "NOT_REQUIRED"):
            raise LongitudinalValidationError(f"Minor participant assent is not verified ({rec.minor_assent_status}).")
        if not rec.institutional_approval_ref or not str(rec.institutional_approval_ref).strip():
            raise LongitudinalValidationError("Institutional research approval reference is required.")
        if verify_institution_record or protocol.question_selection_policy == "STRICT_RESEARCH":
            self.verify_institutional_approval_record(
                db,
                rec.institutional_approval_ref,
                protocol_version=protocol.version,
                now_utc=now,
            )
        if rec.consent_expires_at is not None and ensure_utc(rec.consent_expires_at) <= now:
            raise LongitudinalValidationError("Participant research consent has expired.")
        if rec.approval_expires_at is not None and ensure_utc(rec.approval_expires_at) <= now:
            raise LongitudinalValidationError("Institutional research approval has expired.")
        if rec.authorized_protocol_version and rec.authorized_protocol_version != protocol.version:
            raise LongitudinalValidationError(
                f"Protocol version mismatch: authorized for '{rec.authorized_protocol_version}', requested '{protocol.version}'."
            )
        return rec

    def update_research_consent(
        self,
        db: Session,
        *,
        student_id: str,
        consent_status: str,
        consent_version: str,
        guardian_authorization_status: str,
        institutional_approval_ref: Optional[str] = None,
        minor_assent_status: Optional[str] = None,
        consent_expires_at: Optional[datetime] = None,
        approval_expires_at: Optional[datetime] = None,
        authorized_protocol_version: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> ResearchPseudonym:
        now = self._now(now_utc)
        rec = self.get_or_create_pseudonym(db, student_id)
        rec.consent_status = consent_status
        rec.consent_version = consent_version
        rec.guardian_authorization_status = guardian_authorization_status
        rec.institutional_approval_ref = institutional_approval_ref
        if minor_assent_status is not None:
            rec.minor_assent_status = minor_assent_status
        if consent_expires_at is not None:
            rec.consent_expires_at = ensure_utc(consent_expires_at)
        if approval_expires_at is not None:
            rec.approval_expires_at = ensure_utc(approval_expires_at)
        if authorized_protocol_version is not None:
            rec.authorized_protocol_version = authorized_protocol_version
        if consent_status == ConsentStatus.CONSENTED.value:
            rec.consented_at = now
            rec.withdrawn_at = None
        elif consent_status == ConsentStatus.WITHDRAWN.value:
            rec.withdrawn_at = now
        db.flush()
        return rec

    @staticmethod
    def to_learner_safe_items(assignments: Sequence[RoundItemAssignment]) -> List[Dict[str, Any]]:
        """Serialize assigned items without exposing correct_option."""
        return [
            {
                "assignment_id": a.id,
                "question_id": a.question_id,
                "item_order": a.item_order,
                "prior_exposure_count": a.prior_exposure_count,
                "selected_option": a.selected_option,
                "is_locked": a.is_locked,
                "content": strip_answer_key(a.content_snapshot_json),
            }
            for a in assignments
        ]
