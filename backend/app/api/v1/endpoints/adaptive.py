from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.security import (
    get_current_student,
    verify_student_ownership,
    resolve_authorized_student_id,
)
from backend.app.models import StudentProfile, User
from backend.app.domain.decay_engine import (
    AdaptiveLearningService,
    DecayDetectionResponse,
    AdaptiveScheduleResponse,
)
from backend.app.schemas.knowledge_profile import StudentKnowledgeProfileResponse
from backend.app.schemas.recommendation import RecommendationResponse
from backend.app.schemas.explanation import ExplanationRequest, ExplanationResponse

router = APIRouter(prefix="/adaptive")
adaptive_service = AdaptiveLearningService()


from backend.app.models import EventType
from backend.app.services.event_recorder import EventRecorderService


class RevisionOutcomeRequest(BaseModel):
    student_id: str
    topic_id: str
    score: float = Field(..., ge=0.0, le=100.0)
    correctness: bool
    response_time_ms: Optional[int] = Field(None, ge=0)
    session_id: Optional[str] = None
    idempotency_key: Optional[str] = None
    question_id: Optional[str] = None
    selected_answer: Optional[str] = None



from backend.app.services.topic_resolver import get_or_create_student_profile


@router.post(
    "/detect-decay/{student_id}",
    response_model=DecayDetectionResponse,
    summary="Trigger longitudinal decay analysis and idempotent revision scheduling"
)
def detect_decay_for_student(
    student_id: str,
    topic_id: Optional[str] = Query(None, description="Optional topic filter"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_ownership(current_user, student_id, db)
    student = get_or_create_student_profile(db, student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {student_id} not found"
        )

    return adaptive_service.detect_and_schedule_for_student(
        db=db,
        student_id=student.id,
        topic_id=topic_id
    )


@router.get(
    "/schedule/{student_id}",
    response_model=AdaptiveScheduleResponse,
    summary="Get prioritized adaptive revision queue for a student"
)
def get_adaptive_schedule(
    student_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_ownership(current_user, student_id, db)
    student = get_or_create_student_profile(db, student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {student_id} not found"
        )

    return adaptive_service.get_student_schedule(db=db, student_id=student.id)


@router.get(
    "/knowledge-profile/{student_id}",
    response_model=StudentKnowledgeProfileResponse,
    summary="Get reliable adaptive knowledge profiles per topic for a student"
)
def get_student_knowledge_profile(
    student_id: str,
    topic_id: Optional[str] = Query(None, description="Optional topic filter"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    from backend.app.api.v1.endpoints.attempts import _get_or_create_student_profile
    from backend.app.services.knowledge_model import KnowledgeModelService

    verify_student_ownership(current_user, student_id, db)
    student = _get_or_create_student_profile(db, student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {student_id} not found"
        )

    return KnowledgeModelService.get_student_knowledge_profiles(
        db=db,
        student_id=student.id,
        topic_id=topic_id,
    )


@router.get(
    "/recommendations/{student_id}",
    response_model=RecommendationResponse,
    summary="Get explainable next-step recommendations prioritized by urgency"
)
def get_student_recommendations(
    student_id: str,
    limit: int = Query(10, ge=1, le=50, description="Max recommendations to return"),
    language: Optional[str] = Query(None, description="Language code (en, hi, gu)"),
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    from backend.app.api.v1.endpoints.attempts import _get_or_create_student_profile
    from backend.app.services.recommendation_engine import RecommendationEngineService

    verify_student_ownership(current_user, student_id, db)
    student = _get_or_create_student_profile(db, student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {student_id} not found"
        )

    target_lang = language or student.preferred_language or "en"

    return RecommendationEngineService.generate_recommendations(
        db=db,
        student_id=student.id,
        limit=limit,
        language=target_lang,
        exam_code=exam_code,
    )


@router.post(
    "/explanation",
    response_model=ExplanationResponse,
    summary="Generate personalized, curriculum-grounded explanation locally"
)
def get_personalized_explanation(
    payload: ExplanationRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    from backend.app.api.v1.endpoints.attempts import _get_or_create_student_profile
    from backend.app.services.personalized_explanation import personalized_explanation_service

    verify_student_ownership(current_user, payload.student_id, db)
    student = _get_or_create_student_profile(db, payload.student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {payload.student_id} not found"
        )

    try:
        return personalized_explanation_service.generate_explanation(db=db, request=payload)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


def _evaluate_revision_research_eligibility(
    db: Session,
    *,
    student_id: str,
    topic_id: str,
    question: Any,
    session_id: Optional[str],
    response_time_ms: Optional[int],
    idempotency_key: Optional[str],
) -> tuple[bool, Optional[str]]:
    """
    Server-verified correctness alone never authorizes research inclusion.
    Requires STRICT_RESEARCH protocol, assigned round+item, academic approval,
    active consent + ResearchApprovalRecord, valid timing, and idempotency key.
    """
    from datetime import datetime, timezone
    from backend.app.domain.enums import QuestionStatus
    from backend.app.models.longitudinal_models import (
        AssessmentProtocol,
        LongitudinalCycle,
        LongitudinalRoundRecord,
        ResearchPseudonym,
        RoundItemAssignment,
    )
    from backend.app.services.longitudinal_service import LongitudinalAssessmentService

    if not idempotency_key or not idempotency_key.strip():
        return False, "MISSING_IDEMPOTENCY_KEY"
    if response_time_ms is None or response_time_ms <= 0:
        return False, "MISSING_OR_INVALID_TIMING"
    if not session_id:
        return False, "NO_STRICT_RESEARCH_SESSION"
    if not getattr(question, "formal_assessment_eligible", False) or not getattr(question, "reviewer_id", None) or not getattr(question, "reviewed_at", None):
        return False, "ITEM_NOT_ACADEMICALLY_APPROVED"
    q_status = question.status.value if hasattr(question.status, "value") else str(question.status)
    if q_status not in (QuestionStatus.APPROVED.value, QuestionStatus.PUBLISHED.value):
        return False, "ITEM_STATUS_NOT_ELIGIBLE"

    round_rec = db.query(LongitudinalRoundRecord).filter(LongitudinalRoundRecord.id == session_id).first()
    if not round_rec:
        return False, "ASSIGNED_ROUND_NOT_FOUND"
    cycle = db.query(LongitudinalCycle).filter(
        LongitudinalCycle.id == round_rec.cycle_id,
        LongitudinalCycle.student_id == student_id,
        LongitudinalCycle.topic_id == topic_id,
    ).first()
    if not cycle:
        return False, "CYCLE_TOPIC_OR_STUDENT_MISMATCH"
    proto = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
    if not proto or proto.question_selection_policy != "STRICT_RESEARCH":
        return False, "PROTOCOL_NOT_STRICT_RESEARCH"

    assignment = db.query(RoundItemAssignment).filter(
        RoundItemAssignment.round_record_id == round_rec.id,
        RoundItemAssignment.question_id == question.id,
    ).first()
    if not assignment:
        return False, "ITEM_NOT_ASSIGNED_TO_ROUND"

    pseudo = db.query(ResearchPseudonym).filter(ResearchPseudonym.student_id == student_id).first()
    now = datetime.now(timezone.utc)
    if not pseudo or pseudo.consent_status != "CONSENTED" or pseudo.withdrawn_at is not None:
        return False, "CONSENT_NOT_ACTIVE"
    if pseudo.consent_expires_at and pseudo.consent_expires_at <= now:
        return False, "CONSENT_EXPIRED"
    if not pseudo.institutional_approval_ref:
        return False, "MISSING_INSTITUTIONAL_APPROVAL_REF"
    try:
        LongitudinalAssessmentService.verify_institutional_approval_record(
            db, pseudo.institutional_approval_ref, protocol_version=proto.version
        )
    except Exception:
        return False, "INVALID_OR_EXPIRED_APPROVAL_RECORD"

    return True, None


@router.post(
    "/revision-outcome",
    summary="Process a completed revision attempt and drive signal lifecycle"
)
def process_revision_outcome(
    payload: RevisionOutcomeRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_ownership(current_user, payload.student_id, db)
    student = db.query(StudentProfile).filter(StudentProfile.id == payload.student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {payload.student_id} not found"
        )

    # Server-authoritative scoring when question_id + selected_answer are provided;
    # server-verified correctness alone NEVER authorizes research inclusion.
    effective_score = payload.score
    effective_correctness = payload.correctness
    telemetry_trust = "CLIENT_REPORTED_UNVERIFIED"
    research_eligible = False
    research_exclusion_reason: Optional[str] = "CLIENT_REPORTED_UNVERIFIED"

    if payload.question_id is not None:
        from backend.app.models import MCQQuestion
        q = db.query(MCQQuestion).filter(MCQQuestion.id == payload.question_id).first()
        if not q:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")
        if q.topic_id != payload.topic_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question topic_id does not match payload.topic_id")
        if payload.selected_answer is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="selected_answer required when question_id is provided")
        effective_correctness = (payload.selected_answer.strip().upper() == str(q.correct_option).strip().upper())
        effective_score = 100.0 if effective_correctness else 0.0
        telemetry_trust = "SERVER_VERIFIED"
        research_eligible, research_exclusion_reason = _evaluate_revision_research_eligibility(
            db,
            student_id=payload.student_id,
            topic_id=payload.topic_id,
            question=q,
            session_id=payload.session_id,
            response_time_ms=payload.response_time_ms,
            idempotency_key=payload.idempotency_key,
        )

    # Record longitudinal REVISION learning event
    event = EventRecorderService.record_event(
        db=db,
        student_id=payload.student_id,
        topic_id=payload.topic_id,
        event_type=EventType.REVISION,
        score=effective_score,
        correctness=effective_correctness,
        response_time_ms=payload.response_time_ms,
        session_id=payload.session_id,
        idempotency_key=payload.idempotency_key,
        event_metadata={
            "revision_flow": True,
            "telemetry_trust": telemetry_trust,
            "research_eligible": research_eligible,
            "research_exclusion_reason": research_exclusion_reason,
        },
        auto_commit=False,
    )

    result = adaptive_service.handle_revision_attempt(
        db=db,
        student_id=payload.student_id,
        topic_id=payload.topic_id,
        score=effective_score,
        correctness=effective_correctness,
        response_time_ms=payload.response_time_ms
    )
    return {
        "status": "SUCCESS",
        "lifecycle_update": result,
        "event_id": event.id,
        "telemetry_trust": telemetry_trust,
        "research_eligible": research_eligible,
        "research_exclusion_reason": research_exclusion_reason,
    }


class CompleteAssessmentRequest(BaseModel):
    student_id: str
    topic_id: str
    score: float = Field(..., ge=0.0, le=100.0)
    total_questions: int = Field(5, ge=1)
    correct_answers: int = Field(..., ge=0)


@router.post(
    "/complete-assessment",
    summary="Evaluate completed assessment performance and trigger formative revision if needed"
)
def complete_assessment(
    payload: CompleteAssessmentRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    from backend.app.api.v1.endpoints.attempts import _get_or_create_student_profile, _resolve_topic

    verify_student_ownership(current_user, payload.student_id, db)
    student = _get_or_create_student_profile(db, payload.student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student profile {payload.student_id} not found"
        )

    topic = _resolve_topic(db, payload.topic_id)
    if not topic:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Topic '{payload.topic_id}' could not be resolved"
        )

    if payload.correct_answers > payload.total_questions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="correct_answers cannot exceed total_questions",
        )
    server_score = round((payload.correct_answers / payload.total_questions) * 100.0, 2)

    revision_plan = adaptive_service.evaluate_assessment_performance(
        db=db,
        student_id=student.id,
        topic_id=topic.id,
        score=server_score,
        total_questions=payload.total_questions,
        correct_answers=payload.correct_answers,
    )

    return {
        "status": "SUCCESS",
        "student_id": student.id,
        "topic_id": topic.id,
        "score": server_score,
        "telemetry_trust": "CLIENT_REPORTED_FORMATIVE_ONLY",
        "research_eligible": False,
        "revision_required": revision_plan is not None,
        "revision_plan_id": revision_plan.id if revision_plan else None,
        "priority": revision_plan.priority.value if revision_plan else None,
        "reason": revision_plan.reason if revision_plan else None,
    }


# ==================================================
# Phase 7: Adaptive Practice & Personalized Feedback
# ==================================================
from backend.app.schemas.practice import (
    AdaptivePracticeResponse,
    PracticeSubmissionRequest,
    PracticeSubmissionResponse,
    PracticeRecommendation,
)
from backend.app.services.adaptive_practice import adaptive_practice_service


@router.get(
    "/next-practice/{student_id}",
    response_model=PracticeRecommendation,
    summary="Get next practice recommendation and difficulty adapted to student knowledge model"
)
def get_next_practice_recommendation(
    student_id: str,
    topic_id: Optional[str] = Query(None, description="Optional target topic ID or title"),
    language: Optional[str] = Query(None, description="Language code (en, hi, gu)"),
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, student_id, db)
    try:
        return adaptive_practice_service.recommend_next_practice(
            db=db,
            student_id=authorized_student_id,
            topic_id=topic_id,
            language=language,
            exam_code=exam_code,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Practice recommendation failed: {str(e)}"
        )


@router.get(
    "/practice/{student_id}",
    response_model=AdaptivePracticeResponse,
    summary="Retrieve personalized, curriculum-grounded practice questions adapted to student mastery"
)
def get_adaptive_practice_questions(
    student_id: str,
    topic_id: Optional[str] = Query(None, description="Target curriculum topic ID or title"),
    count: int = Query(3, ge=1, le=10, description="Number of questions to generate"),
    language: Optional[str] = Query(None, description="Language code (en, hi, gu)"),
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, student_id, db)
    try:
        if not topic_id:
            rec = adaptive_practice_service.recommend_next_practice(
                db=db,
                student_id=authorized_student_id,
                topic_id=None,
                language=language,
                exam_code=exam_code,
            )
            topic_id = rec.topic_id

        return adaptive_practice_service.generate_practice_questions(
            db=db,
            student_id=authorized_student_id,
            topic_id=topic_id,
            count=count,
            language=language,
            exam_code=exam_code,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Adaptive practice generation failed: {str(e)}"
        )


@router.post(
    "/practice/submit",
    response_model=PracticeSubmissionResponse,
    summary="Submit answer to practice question, record learning event, and receive personalized feedback"
)
def submit_practice_answer(
    payload: PracticeSubmissionRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, payload.student_id, db)
    payload = payload.model_copy(update={"student_id": authorized_student_id})
    try:
        return adaptive_practice_service.submit_practice_answer(
            db=db,
            submission=payload,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Practice submission failed: {str(e)}"
        )


# ==================================================
# Phase 14: Student Progress Tracking & Learning Journey
# ==================================================
from backend.app.schemas.progress import StudentProgressResponse
from backend.app.services.progress_service import student_progress_service


@router.get(
    "/progress/{student_id}",
    response_model=StudentProgressResponse,
    summary="Get complete empirical progress, mastery distribution, strengths/weaknesses, and learning journey for a student"
)
def get_student_progress(
    student_id: str,
    subject_id: Optional[str] = Query(None, description="Optional subject id, code, name, or 'all' to scope curriculum progress"),
    language: Optional[str] = Query(None, description="Language code (en, hi, gu)"),
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, student_id, db)
    try:
        return student_progress_service.get_student_progress(
            db=db,
            student_id=authorized_student_id,
            subject_id=subject_id,
            language=language,
            exam_code=exam_code,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Progress tracking failed: {str(e)}"
        )


# ==================================================
# Phase 16: Automated Personalized Revision Planning
# ==================================================
from backend.app.schemas.revision_plan import RevisionPlanResponse
from backend.app.services.revision_planner import revision_planner_service


class RevisionPlanStatusRequest(BaseModel):
    topic_id: str = Field(..., min_length=1, max_length=64)
    completed: bool


@router.get(
    "/revision-plan/{student_id}",
    response_model=RevisionPlanResponse,
    summary="Get automated, personalized revision plan with spaced intervals, optional study budget, and explainable reasons"
)
def get_student_revision_plan(
    student_id: str,
    subject_id: Optional[str] = Query(None, description="Optional subject id, code, or 'all' to scope revision plan"),
    language: Optional[str] = Query(None, description="Language code for presentation: en, hi, gu"),
    exam_code: Optional[str] = Query(None, description="Optional competitive exam code (e.g. JEE_MAIN, JEE_ADVANCED, NEET_UG)"),
    daily_budget_minutes: Optional[int] = Query(None, ge=0, le=720, description="Optional daily study budget in minutes (0-720)"),
    horizon_days: int = Query(1, ge=1, le=30, description="Planning horizon in days (1-30)"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, student_id, db)
    try:
        if daily_budget_minutes is None and horizon_days == 1:
            return revision_planner_service.get_or_create_revision_plan(
                db=db,
                student_id=authorized_student_id,
                subject_id=subject_id,
                language=language,
                exam_code=exam_code,
            )
        return revision_planner_service.get_capacity_constrained_revision_plan(
            db=db,
            student_id=authorized_student_id,
            daily_budget_minutes=daily_budget_minutes,
            horizon_days=horizon_days,
            subject_id=subject_id,
            language=language,
            exam_code=exam_code,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Revision planning failed: {str(e)}"
        )


@router.post(
    "/revision-plan/{student_id}/status",
    summary="Idempotently record revision plan completion or missed-session rescheduling"
)
def update_revision_plan_status(
    student_id: str,
    payload: RevisionPlanStatusRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, student_id, db)
    plan = revision_planner_service.record_revision_outcome(
        db=db,
        student_id=authorized_student_id,
        topic_id=payload.topic_id,
        completed=payload.completed,
    )
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active revision plan for topic not found",
        )
    return {
        "status": "UPDATED",
        "plan_id": plan.id,
        "topic_id": plan.topic_id,
        "completion_state": plan.completion_state.value if hasattr(plan.completion_state, "value") else str(plan.completion_state),
        "priority": plan.priority.value if hasattr(plan.priority, "value") else str(plan.priority),
        "recommended_revision_at": plan.recommended_revision_at.isoformat(),
    }


# ==================================================
# Phase 17: Educational Gamification MVP
# ==================================================
from backend.app.schemas.gamification import GamificationResponse
from backend.app.services.gamification_service import gamification_service


@router.get(
    "/gamification/{student_id}",
    response_model=GamificationResponse,
    summary="Get personalized educational gamification profile: XP, level, streak, daily goal, and badges"
)
def get_student_gamification(
    student_id: str,
    language: Optional[str] = Query(None, description="Language code for presentation: en, hi, gu"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, student_id, db)
    try:
        return gamification_service.get_student_gamification(
            db=db,
            student_id=authorized_student_id,
            language=language,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Gamification retrieval failed: {str(e)}"
        )





