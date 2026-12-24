"""
Longitudinal Five-Round Assessment API Endpoints (Phase E.3).

All operations enforce authentication, student ownership, curriculum eligibility,
server-authoritative UTC timing, idempotency, and zero answer-key leakage.
"""

from __future__ import annotations

from datetime import timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_student, verify_student_ownership
from backend.app.domain.longitudinal.state_machine import RoundLifecycleState, TERMINAL_CYCLE_STATES, can_start_round
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.longitudinal_models import LongitudinalCycle, LongitudinalRoundRecord
from backend.app.schemas.longitudinal import (
    CompleteR2Request,
    CycleCreateRequest,
    CycleListResponse,
    CycleReadinessResponse,
    CycleResponse,
    CycleRoundStartRequest,
    LongitudinalTopicReadinessItem,
    LongitudinalTopicsResponse,
    RoundSaveItemRequest,
    RoundSaveResponse,
    RoundStartResponse,
    RoundSubmitRequest,
    RoundSummaryResponse,
    ScheduleItemResponse,
    StudentScheduleResponse,
    WithdrawCycleRequest,
)
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector
from backend.app.services.longitudinal_service import (
    LongitudinalAssessmentService,
    LongitudinalAuthorizationError,
    LongitudinalConflictError,
    LongitudinalNotFoundError,
    LongitudinalValidationError,
)

router = APIRouter(prefix="/longitudinal", tags=["Longitudinal Assessment"])


def get_longitudinal_service() -> LongitudinalAssessmentService:
    """Dependency factory for LongitudinalAssessmentService (overridable in tests)."""
    return LongitudinalAssessmentService()


def _map_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, LongitudinalNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, LongitudinalAuthorizationError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, LongitudinalConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, LongitudinalValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


def _resolve_student_id(db: Session, current_user: User, requested_student_id: Optional[str]) -> str:
    if requested_student_id:
        return requested_student_id
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="StudentProfile not found for authenticated user.",
        )
    return profile.id


def _to_round_summary(rec: LongitudinalRoundRecord) -> RoundSummaryResponse:
    return RoundSummaryResponse(
        round_record_id=rec.id,
        round_number=rec.round_number,
        round_type=rec.round_type,
        lifecycle_state=rec.lifecycle_state,
        observation_validity=rec.observation_validity,
        outcome_available=rec.outcome_available,
        eligibility_reason_code=rec.eligibility_reason_code,
        scheduled_delay_hours=rec.scheduled_delay_hours,
        actual_delay_hours=rec.actual_delay_hours,
        available_at=rec.available_at,
        expires_at=rec.expires_at,
        started_at=rec.started_at,
        submitted_at=rec.submitted_at,
        expected_item_count=rec.expected_item_count,
        observed_item_count=rec.observed_item_count,
        correct_count=rec.correct_count,
        normalized_score=rec.normalized_score,
        intervening_practice_count=rec.intervening_practice_count,
        intervening_revision_count=rec.intervening_revision_count,
        r4_retrieval_occurred=rec.r4_retrieval_occurred,
    )


def _to_cycle_response(db: Session, cycle: LongitudinalCycle) -> CycleResponse:
    rounds = (
        db.query(LongitudinalRoundRecord)
        .filter(LongitudinalRoundRecord.cycle_id == cycle.id)
        .order_by(LongitudinalRoundRecord.round_number.asc())
        .all()
    )
    return CycleResponse(
        cycle_id=cycle.id,
        student_id=cycle.student_id,
        topic_id=cycle.topic_id,
        protocol_id=cycle.protocol_id,
        lifecycle_state=cycle.lifecycle_state,
        current_round=cycle.current_round,
        started_at=cycle.started_at,
        r3_prediction_cutoff_at=cycle.r3_prediction_cutoff_at,
        completed_at=cycle.completed_at,
        withdrawn_at=cycle.withdrawn_at,
        research_eligible=cycle.research_eligible,
        research_eligibility_reason=cycle.research_eligibility_reason,
        rounds=[_to_round_summary(r) for r in rounds],
    )


@router.get("/cycles", response_model=CycleListResponse)
def list_student_cycles(
    student_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    resolved_sid = _resolve_student_id(db, current_user, student_id)
    verify_student_ownership(current_user=current_user, target_student_id=resolved_sid, db=db)

    now = svc._now()
    cycles = (
        db.query(LongitudinalCycle)
        .filter(LongitudinalCycle.student_id == resolved_sid)
        .order_by(LongitudinalCycle.created_at.desc())
        .all()
    )
    # Read-only GET: do not mutate or commit research records during dashboard reads.
    return CycleListResponse(
        student_id=resolved_sid,
        server_utc=now if now.tzinfo else now.replace(tzinfo=timezone.utc),
        cycles=[_to_cycle_response(db, c) for c in cycles],
    )


@router.get("/topics", response_model=LongitudinalTopicsResponse)
def list_eligible_topics_readiness(
    student_id: Optional[str] = Query(default=None),
    protocol_version: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    resolved_sid = _resolve_student_id(db, current_user, student_id)
    verify_student_ownership(current_user=current_user, target_student_id=resolved_sid, db=db)

    student = db.query(StudentProfile).filter(StudentProfile.id == resolved_sid).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="StudentProfile not found.")

    from backend.app.domain.product_scope import SUPPORTED_GRADES
    from backend.app.models.longitudinal_models import AssessmentProtocol

    if protocol_version:
        proto = (
            db.query(AssessmentProtocol)
            .filter(AssessmentProtocol.version == protocol_version, AssessmentProtocol.is_active == True)
            .first()
        )
        if not proto:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Protocol not found.")
    else:
        # Read-only GET: never auto-create AssessmentProtocol rows during dashboard reads.
        proto = (
            db.query(AssessmentProtocol)
            .filter(AssessmentProtocol.is_active == True)
            .order_by(AssessmentProtocol.created_at.desc())
            .first()
        )
        if not proto:
            return LongitudinalTopicsResponse(
                student_id=resolved_sid,
                protocol_version="NOT_CONFIGURED",
                topics=[],
            )

    query = (
        db.query(Topic, Chapter, Subject, Standard)
        .join(Chapter, Topic.chapter_id == Chapter.id)
        .join(Subject, Chapter.subject_id == Subject.id)
        .join(Standard, Subject.standard_id == Standard.id)
        .filter(Standard.grade_number.in_(list(SUPPORTED_GRADES)))
    )

    active_cycles = (
        db.query(LongitudinalCycle)
        .filter(
            LongitudinalCycle.student_id == resolved_sid,
            LongitudinalCycle.lifecycle_state.notin_(list(TERMINAL_CYCLE_STATES)),
        )
        .all()
    )
    active_by_topic = {c.topic_id: c.id for c in active_cycles}

    items: list[LongitudinalTopicReadinessItem] = []
    for topic, chap, subj, std in query.order_by(Standard.grade_number.asc(), Subject.name.asc(), Chapter.chapter_number.asc(), Topic.topic_order.asc()).all():
        pool = LongitudinalQuestionSelector.get_eligible_topic_pool(db, topic.id)
        ok_strict, unseen_cnt, req_cnt = LongitudinalQuestionSelector.check_strict_capacity(
            db, student_id=resolved_sid, topic_id=topic.id, protocol=proto
        )
        items.append(
            LongitudinalTopicReadinessItem(
                topic_id=topic.id,
                topic_title=topic.title,
                chapter_title=chap.title,
                subject_name=subj.name,
                grade_number=std.grade_number,
                eligible_question_count=len(pool),
                unseen_question_count=unseen_cnt,
                required_strict_items=req_cnt,
                strict_research_eligible=ok_strict,
                strict_research_reason=(
                    "ELIGIBLE_DISJOINT_POOL"
                    if ok_strict
                    else f"Insufficient unseen approved questions ({unseen_cnt}/{req_cnt} required)"
                ),
                learning_practice_eligible=len(pool) >= max(1, proto.r1_item_count),
                active_cycle_id=active_by_topic.get(topic.id),
            )
        )

    return LongitudinalTopicsResponse(
        student_id=resolved_sid,
        protocol_version=proto.version,
        topics=items,
    )


@router.post("/cycles", response_model=CycleResponse)
def create_or_resume_cycle(
    payload: CycleCreateRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    student_id = _resolve_student_id(db, current_user, payload.student_id)
    try:
        svc.enforce_student_and_curriculum_access(
            db, student_id=student_id, topic_id=payload.topic_id, current_user=current_user
        )
        if payload.resume_if_exists:
            existing = (
                db.query(LongitudinalCycle)
                .filter(LongitudinalCycle.active_lock_key == f"{student_id}:{payload.topic_id}")
                .first()
            )
            if existing:
                svc.refresh_cycle_expirations(db, existing.id)
                db.commit()
                db.refresh(existing)
                return _to_cycle_response(db, existing)

        resolved_proto_ver = payload.protocol_version
        if not resolved_proto_ver and payload.selection_mode:
            mode_proto = svc.ensure_mode_protocol(db, payload.selection_mode)
            resolved_proto_ver = mode_proto.version

        cycle = svc.create_cycle(
            db,
            student_id=student_id,
            topic_id=payload.topic_id,
            protocol_version=resolved_proto_ver,
            current_user=current_user,
        )
        db.commit()
        db.refresh(cycle)
        return _to_cycle_response(db, cycle)
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.get("/cycles/{cycle_id}", response_model=CycleResponse)
def get_cycle_status(
    cycle_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    try:
        cycle, _ = svc._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        svc.refresh_cycle_expirations(db, cycle_id)
        db.commit()
        db.refresh(cycle)
        return _to_cycle_response(db, cycle)
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.get("/cycles/{cycle_id}/readiness", response_model=CycleReadinessResponse)
def get_cycle_readiness(
    cycle_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    try:
        svc._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        now = svc._now()
        cycle = svc.refresh_cycle_expirations(db, cycle_id, now_utc=now)
        db.commit()
        _, rounds_map = svc._get_cycle_and_rounds(db, cycle_id)
        ordered = [rounds_map[k] for k in sorted(rounds_map.keys())]

        available_rounds = []
        next_round = None
        next_available_at = None
        for r in ordered:
            prior = rounds_map.get(r.round_number - 1)
            ok, _ = can_start_round(
                round_number=r.round_number,
                round_state=r.lifecycle_state,
                prior_round_state=prior.lifecycle_state if prior else None,
                available_at=r.available_at,
                expires_at=r.expires_at,
                now_utc=now,
            )
            if ok:
                available_rounds.append(r.round_number)
            elif (
                next_round is None
                and r.lifecycle_state in (RoundLifecycleState.NOT_STARTED.value, RoundLifecycleState.AVAILABLE.value)
                and r.available_at is not None
            ):
                next_round = r.round_number
                next_available_at = r.available_at

        return CycleReadinessResponse(
            cycle_id=cycle.id,
            lifecycle_state=cycle.lifecycle_state,
            current_round=cycle.current_round,
            server_utc=now,
            available_rounds=available_rounds,
            next_round_number=next_round,
            next_available_at=next_available_at,
            rounds=[_to_round_summary(r) for r in ordered],
        )
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.post("/cycles/{cycle_id}/rounds/{round_number}/start", response_model=RoundStartResponse)
def start_round(
    cycle_id: str,
    round_number: int,
    payload: Optional[CycleRoundStartRequest] = None,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    if round_number < 1 or round_number > 5:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="round_number must be 1..5.")
    try:
        rec, items = svc.start_round(
            db,
            cycle_id=cycle_id,
            round_number=round_number,
            question_ids=payload.question_ids if payload else None,
            current_user=current_user,
        )
        db.commit()
        return RoundStartResponse(
            cycle_id=cycle_id,
            round_record_id=rec.id,
            round_number=rec.round_number,
            round_type=rec.round_type,
            lifecycle_state=rec.lifecycle_state,
            started_at=rec.started_at,
            expires_at=rec.expires_at,
            items=svc.to_learner_safe_items(items),
        )
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.post("/cycles/{cycle_id}/rounds/{round_number}/save", response_model=RoundSaveResponse)
def save_round_response(
    cycle_id: str,
    round_number: int,
    payload: RoundSaveItemRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    try:
        _, rounds = svc._get_cycle_and_rounds(db, cycle_id, current_user=current_user)
        rec = rounds.get(round_number)
        if not rec:
            raise LongitudinalNotFoundError(f"Round {round_number} not found.")
        item = svc.save_item_response(
            db,
            round_record_id=rec.id,
            question_id=payload.question_id,
            selected_option=payload.selected_option,
            response_time_ms=payload.response_time_ms,
        )
        db.commit()
        return RoundSaveResponse(
            round_record_id=rec.id,
            question_id=item.question_id,
            selected_option=item.selected_option or "",
            answered_at=item.answered_at,
            is_locked=item.is_locked,
        )
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.post("/cycles/{cycle_id}/rounds/{round_number}/complete-practice", response_model=RoundSummaryResponse)
def complete_r2_practice(
    cycle_id: str,
    round_number: int,
    payload: Optional[CompleteR2Request] = None,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    if round_number != 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="complete-practice is only valid for Round 2.",
        )
    try:
        rec = svc.complete_r2_practice(
            db,
            cycle_id=cycle_id,
            active_practice_duration_seconds=payload.active_practice_duration_seconds if payload else None,
            current_user=current_user,
        )
        db.commit()
        return _to_round_summary(rec)
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.post("/cycles/{cycle_id}/rounds/{round_number}/submit", response_model=RoundSummaryResponse)
def submit_round(
    cycle_id: str,
    round_number: int,
    payload: RoundSubmitRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    if round_number < 1 or round_number > 5:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="round_number must be 1..5.")
    try:
        rec = svc.submit_round(
            db,
            cycle_id=cycle_id,
            round_number=round_number,
            responses=[r.model_dump() for r in payload.responses],
            idempotency_key=payload.idempotency_key,
            current_user=current_user,
        )
        db.commit()
        return _to_round_summary(rec)
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc


@router.get("/schedule", response_model=StudentScheduleResponse)
def get_student_schedule(
    student_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    resolved_sid = _resolve_student_id(db, current_user, student_id)
    verify_student_ownership(current_user=current_user, target_student_id=resolved_sid, db=db)

    now = svc._now()
    cycles = (
        db.query(LongitudinalCycle)
        .filter(
            LongitudinalCycle.student_id == resolved_sid,
            LongitudinalCycle.lifecycle_state.notin_(list(TERMINAL_CYCLE_STATES)),
        )
        .all()
    )
    upcoming = []
    for c in cycles:
        svc.refresh_cycle_expirations(db, c.id, now_utc=now)
        rounds = (
            db.query(LongitudinalRoundRecord)
            .filter(
                LongitudinalRoundRecord.cycle_id == c.id,
                LongitudinalRoundRecord.lifecycle_state.in_(
                    [
                        RoundLifecycleState.AVAILABLE.value,
                        RoundLifecycleState.IN_PROGRESS.value,
                        RoundLifecycleState.INTERRUPTED.value,
                        RoundLifecycleState.NOT_STARTED.value,
                    ]
                ),
            )
            .order_by(LongitudinalRoundRecord.round_number.asc())
            .all()
        )
        for r in rounds:
            if r.round_number in (4, 5) or r.lifecycle_state != RoundLifecycleState.NOT_STARTED.value:
                upcoming.append(
                    ScheduleItemResponse(
                        cycle_id=c.id,
                        topic_id=c.topic_id,
                        round_number=r.round_number,
                        round_type=r.round_type,
                        lifecycle_state=r.lifecycle_state,
                        available_at=r.available_at,
                        expires_at=r.expires_at,
                        scheduled_delay_hours=r.scheduled_delay_hours,
                    )
                )
    db.commit()
    return StudentScheduleResponse(
        student_id=resolved_sid,
        server_utc=now if now.tzinfo else now.replace(tzinfo=timezone.utc),
        upcoming_rounds=upcoming,
    )


@router.post("/cycles/{cycle_id}/withdraw", response_model=CycleResponse)
def withdraw_cycle(
    cycle_id: str,
    payload: Optional[WithdrawCycleRequest] = None,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
    svc: LongitudinalAssessmentService = Depends(get_longitudinal_service),
):
    try:
        cycle = svc.withdraw_cycle(
            db,
            cycle_id=cycle_id,
            reason=payload.reason if payload else None,
            current_user=current_user,
        )
        db.commit()
        db.refresh(cycle)
        return _to_cycle_response(db, cycle)
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise _map_domain_error(exc) from exc
