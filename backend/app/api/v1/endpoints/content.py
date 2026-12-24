from typing import List, Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.security import (
    get_current_student,
    get_current_teacher,
    resolve_authorized_student_id,
    verify_curriculum_standard_access,
)
from backend.app.domain.product_scope import get_active_supported_topic
from backend.app.models import User
from backend.app.models import LearningContent
from backend.app.models import StudentProfile
from backend.app.models import EventType
from backend.app.schemas.content import LearningContentCreate, LearningContentResponse
from backend.app.schemas.learning_event import LearningEventResponse
from backend.app.services.event_recorder import EventRecorderService

router = APIRouter()


class TopicStudyRequest(BaseModel):
    student_id: str
    session_id: Optional[str] = None
    content_id: Optional[str] = None
    dwell_time_seconds: Optional[int] = Field(None, ge=0)
    idempotency_key: Optional[str] = None


@router.get("/topics/{id}/content", response_model=List[LearningContentResponse], summary="Get learning content for a topic")
def get_topic_content(id: str, db: Session = Depends(get_db)):
    topic = get_active_supported_topic(db, id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    rows = db.query(LearningContent).filter(LearningContent.topic_id == id).all()
    visible = []
    for row in rows:
        meta = row.content_metadata if isinstance(row.content_metadata, dict) else {}
        rev = meta.get("academic_review") if isinstance(meta.get("academic_review"), dict) else None
        if rev is not None:
            elig = rev.get("purpose_eligibility") or {}
            if rev.get("status") != "HUMAN_APPROVED" or not elig.get("student_learning", False):
                continue
        if str(meta.get("status", "")).upper() in ("DRAFT", "PENDING_REVIEW", "REJECTED", "QUARANTINED"):
            continue
        visible.append(row)
    return visible


@router.post("/content", response_model=LearningContentResponse, status_code=status.HTTP_201_CREATED, summary="Create learning content item")
def create_content(
    payload: LearningContentCreate,
    current_author: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    topic = get_active_supported_topic(db, payload.topic_id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced topic does not exist or is outside active Standard 11-12 scope")
    verify_curriculum_standard_access(current_author, db, chapter_id=topic.chapter_id)
    content = LearningContent(**payload.model_dump())
    db.add(content)
    db.commit()
    db.refresh(content)
    return content


@router.post("/topics/{id}/study", response_model=LearningEventResponse, status_code=status.HTTP_201_CREATED, summary="Record a student content study/reading session (LEARN event)")
def record_topic_study(
    id: str,
    payload: TopicStudyRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    authorized_student_id = resolve_authorized_student_id(current_user, payload.student_id, db)

    topic = get_active_supported_topic(db, id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    verify_curriculum_standard_access(current_user, db, chapter_id=topic.chapter_id)

    student = db.query(StudentProfile).filter(StudentProfile.id == authorized_student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    if payload.content_id:
        content = db.query(LearningContent).filter(LearningContent.id == payload.content_id).first()
        if not content:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning content not found")

    dwell_ms = (payload.dwell_time_seconds * 1000) if payload.dwell_time_seconds is not None else None
    event = EventRecorderService.record_event(
        db=db,
        student_id=authorized_student_id,
        topic_id=id,
        event_type=EventType.LEARN,
        session_id=payload.session_id,
        response_time_ms=dwell_ms,
        event_metadata={
            "content_id": payload.content_id,
            "dwell_time_seconds": payload.dwell_time_seconds,
        },
        idempotency_key=payload.idempotency_key,
        auto_commit=True,
    )
    return event

