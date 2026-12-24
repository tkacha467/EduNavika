from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.security import get_current_student, verify_student_ownership
from backend.app.models import StudentProfile, User
from backend.app.models import ForgettingSignal
from backend.app.domain.enums import ForgettingSignalStatus
from backend.app.schemas.forgetting import ForgettingSignalCreate, ForgettingSignalResponse

router = APIRouter()


@router.get("/students/{id}/forgetting-signals", response_model=List[ForgettingSignalResponse], summary="Get forgetting evidence signals for a student")
def get_student_forgetting_signals(
    id: str,
    status_filter: Optional[ForgettingSignalStatus] = None,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    verify_student_ownership(current_user, id, db)
    student = db.query(StudentProfile).filter(StudentProfile.id == id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    query = db.query(ForgettingSignal).filter(ForgettingSignal.student_id == id)
    if status_filter:
        query = query.filter(ForgettingSignal.status == status_filter)

    return query.order_by(ForgettingSignal.detected_at.desc()).all()


@router.post("/forgetting-signals", response_model=ForgettingSignalResponse, status_code=status.HTTP_201_CREATED, summary="Record a longitudinal forgetting signal")
def create_forgetting_signal(
    payload: ForgettingSignalCreate,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    verify_student_ownership(current_user, payload.student_id, db)
    student = db.query(StudentProfile).filter(StudentProfile.id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    from backend.app.domain.product_scope import get_active_supported_topic

    topic = get_active_supported_topic(db, payload.topic_id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found or outside active Standard 11-12 scope")

    data = payload.model_dump(exclude={"prior_performance_ref", "later_performance_ref", "confidence_metadata"})
    signal = ForgettingSignal(**data)
    db.add(signal)
    db.commit()
    db.refresh(signal)
    return signal
