from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.security import (
    get_current_admin,
    get_current_student,
    get_current_teacher,
    resolve_authorized_student_id,
    verify_curriculum_standard_access,
)
from backend.app.models import Topic, User, UserRole
from backend.app.models import LearningContent
from backend.app.models import MCQQuestion, QuestionStatus, QuestionDifficulty
from backend.app.schemas.mcq import (
    MCQCreate,
    MCQUpdateStatus,
    MCQResponse,
    DuplicateCheckResult,
)
from backend.app.services.duplicate_detection import ExactDuplicateDetector

router = APIRouter()


@router.post("/mcqs/check-duplicate", response_model=DuplicateCheckResult, summary="Check if question text is an exact duplicate")
def check_duplicate(question_text: str = Query(..., min_length=5, max_length=2000), db: Session = Depends(get_db)):
    return ExactDuplicateDetector.check_duplicate(db, question_text)


ALLOWED_MCQ_STATUS_TRANSITIONS = {
    QuestionStatus.DRAFT: {QuestionStatus.PENDING_REVIEW, QuestionStatus.APPROVED, QuestionStatus.REJECTED, QuestionStatus.ARCHIVED},
    QuestionStatus.PENDING_REVIEW: {QuestionStatus.APPROVED, QuestionStatus.REJECTED, QuestionStatus.DRAFT, QuestionStatus.ARCHIVED},
    QuestionStatus.APPROVED: {QuestionStatus.PUBLISHED, QuestionStatus.REJECTED, QuestionStatus.ARCHIVED},
    QuestionStatus.REJECTED: {QuestionStatus.DRAFT, QuestionStatus.PENDING_REVIEW, QuestionStatus.ARCHIVED},
    QuestionStatus.PUBLISHED: {QuestionStatus.ARCHIVED},
    QuestionStatus.ARCHIVED: {QuestionStatus.DRAFT},
}


@router.post("/mcqs", response_model=MCQResponse, status_code=status.HTTP_201_CREATED, summary="Create a new MCQ with provenance and duplicate check")
def create_mcq(
    payload: MCQCreate,
    force: bool = Query(False, description="Bypass duplicate check if true"),
    current_author: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    role_val = current_author.role.value if hasattr(current_author.role, "value") else str(current_author.role)
    if role_val.upper() != "ADMIN" and payload.status in (
        QuestionStatus.APPROVED,
        QuestionStatus.PUBLISHED,
        QuestionStatus.ARCHIVED,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators may create MCQs directly in APPROVED, PUBLISHED, or ARCHIVED status.",
        )

    # 1. Validate topic existence & curriculum scope
    topic = db.query(Topic).filter(Topic.id == payload.topic_id).first()
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced topic does not exist")
    verify_curriculum_standard_access(current_author, db, chapter_id=topic.chapter_id)

    # Validate non-empty text and options
    if not payload.question_text.strip() or not all(
        o.strip() for o in (payload.option_a, payload.option_b, payload.option_c, payload.option_d)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question text and all four options must be non-empty.",
        )

    # 2. Validate source content if provided
    if payload.source_content_id:
        content = db.query(LearningContent).filter(LearningContent.id == payload.source_content_id).first()
        if not content:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced source content does not exist")

    # 3. Duplicate check
    dup_result = ExactDuplicateDetector.check_duplicate(db, payload.question_text)
    if dup_result.is_exact_duplicate and not force:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Exact duplicate question already exists in repository history.",
                "existing_question_id": dup_result.existing_question_id,
                "text_hash": dup_result.text_hash,
            }
        )

    # 4. Create question
    mcq = MCQQuestion(**payload.model_dump())
    db.add(mcq)
    db.flush()  # populate mcq.id

    # 5. Record question history
    ExactDuplicateDetector.record_history(db, mcq)

    db.commit()
    db.refresh(mcq)
    return mcq


@router.get("/mcqs/{id}", response_model=MCQResponse, summary="Get MCQ by ID")
def get_mcq(id: str, db: Session = Depends(get_db)):
    mcq = db.query(MCQQuestion).filter(MCQQuestion.id == id).first()
    if not mcq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MCQ not found")
    return mcq


@router.get("/topics/{id}/mcqs", response_model=List[MCQResponse], summary="List MCQs for a topic")
def get_topic_mcqs(
    id: str,
    status_filter: Optional[QuestionStatus] = Query(None, alias="status"),
    difficulty: Optional[QuestionDifficulty] = None,
    db: Session = Depends(get_db)
):
    topic = db.query(Topic).filter(Topic.id == id).first()
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    
    query = db.query(MCQQuestion).filter(MCQQuestion.topic_id == id)
    if status_filter:
        query = query.filter(MCQQuestion.status == status_filter)
    if difficulty:
        query = query.filter(MCQQuestion.difficulty == difficulty)

    return query.order_by(MCQQuestion.created_at.desc()).all()


@router.patch("/mcqs/{id}/status", response_model=MCQResponse, summary="Update MCQ approval/lifecycle status")
def update_mcq_status(
    id: str,
    payload: MCQUpdateStatus,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    mcq = db.query(MCQQuestion).filter(MCQQuestion.id == id).first()
    if not mcq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MCQ not found")
    allowed = ALLOWED_MCQ_STATUS_TRANSITIONS.get(mcq.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MCQ status transition from '{mcq.status.value}' to '{payload.status.value}'.",
        )
    mcq.status = payload.status
    db.commit()
    db.refresh(mcq)
    return mcq


from pydantic import BaseModel, Field
from backend.app.models import StudentProfile
from backend.app.models import EventType
from backend.app.domain.enums import OptionKey
from backend.app.services.event_recorder import EventRecorderService


class MCQPracticeSubmit(BaseModel):
    student_id: str
    selected_option: OptionKey
    response_time_ms: Optional[int] = Field(None, ge=0)
    hint_used: bool = False
    session_id: Optional[str] = None
    idempotency_key: Optional[str] = None


class MCQPracticeResponse(BaseModel):
    question_id: str
    selected_option: OptionKey
    is_correct: bool
    correct_option: OptionKey
    explanation: Optional[str] = None
    event_id: str


@router.post("/mcqs/{id}/practice", response_model=MCQPracticeResponse, summary="Submit a formative practice answer on an MCQ (PRACTICE event)")
def submit_practice_answer(
    id: str,
    payload: MCQPracticeSubmit,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, payload.student_id, db)

    mcq = db.query(MCQQuestion).filter(MCQQuestion.id == id).first()
    if not mcq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MCQ not found")

    topic = db.query(Topic).filter(Topic.id == mcq.topic_id).first()
    if topic and topic.chapter_id:
        verify_curriculum_standard_access(current_user, db, chapter_id=topic.chapter_id)

    student = db.query(StudentProfile).filter(StudentProfile.id == authorized_student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    from backend.app.services.recommendation_engine import RecommendationEngineService
    if not topic or not RecommendationEngineService.is_eligible_curriculum_topic(db, student, topic):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MCQ topic is outside active Standard 11-12 curriculum scope.",
        )

    is_correct = (payload.selected_option == mcq.correct_option)
    score_val = 100.0 if is_correct else 0.0

    event = EventRecorderService.record_event(
        db=db,
        student_id=authorized_student_id,
        topic_id=mcq.topic_id,
        event_type=EventType.PRACTICE,
        score=score_val,
        correctness=is_correct,
        response_time_ms=payload.response_time_ms,
        hint_used=payload.hint_used,
        session_id=payload.session_id,
        event_metadata={
            "question_id": mcq.id,
            "selected_option": payload.selected_option.value if hasattr(payload.selected_option, "value") else str(payload.selected_option),
            "difficulty": mcq.difficulty.value if hasattr(mcq.difficulty, "value") else str(mcq.difficulty),
        },
        idempotency_key=payload.idempotency_key,
        auto_commit=True,
    )

    return MCQPracticeResponse(
        question_id=mcq.id,
        selected_option=payload.selected_option,
        is_correct=is_correct,
        correct_option=mcq.correct_option,
        explanation=mcq.explanation,
        event_id=event.id,
    )

