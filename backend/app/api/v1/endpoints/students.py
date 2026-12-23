"""
EI-5B / EI-6B / EI-6C — Student Self-Service Learning Profile & Adaptive MCQ Endpoints.

Strictly scoped to the authenticated student (no arbitrary student_id parameter).
Never trusts client-supplied difficulty, exploration status, or correctness.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_student
from backend.app.models.core_models import User
from backend.app.services.adaptive_mcq_selector_service import AdaptiveMCQSelectorService
from backend.app.services.student_learning_profile_service import StudentLearningProfileService
from backend.app.services.topic_resolver import get_or_create_student_profile

router = APIRouter(prefix="/students", tags=["Student Learning Profile"])


class AdaptiveMCQNextRequest(BaseModel):
    topic_id: Optional[str] = Field(default=None)
    subject_id: Optional[str] = Field(default=None)
    exam_code: Optional[str] = Field(default=None)
    exclude_question_ids: list[str] = Field(default_factory=list, max_length=100)


class AdaptiveMCQSubmitRequest(BaseModel):
    selection_token: str = Field(..., min_length=16)
    selected_option: str = Field(..., min_length=1, max_length=1)
    response_time_ms: Optional[int] = Field(default=None, ge=0, le=3_600_000)
    hint_used: Optional[bool] = Field(default=None)


@router.get("/me/learning-profile", summary="Get unified read-only Student Learning Profile")
def get_my_learning_profile(
    subject_id: Optional[str] = Query(None, description="Optional subject ID or code filter"),
    topic_id: Optional[str] = Query(None, description="Optional topic ID filter"),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student = get_or_create_student_profile(db, current_user.id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    try:
        return StudentLearningProfileService(db).build_profile(
            student=student,
            subject_id=subject_id,
            topic_id=topic_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/me/adaptive-mcq/next", summary="Select next explainable adaptive MCQ without leaking answers")
def select_next_adaptive_mcq(
    payload: AdaptiveMCQNextRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student = get_or_create_student_profile(db, current_user.id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    try:
        return AdaptiveMCQSelectorService(db).select_next_mcq(
            student=student,
            topic_id=payload.topic_id,
            subject_id=payload.subject_id,
            exam_code=payload.exam_code,
            exclude_question_ids=set(payload.exclude_question_ids),
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("/me/adaptive-mcq/submit", summary="Submit answer using signed selection token (idempotent & server-scored)")
def submit_adaptive_mcq(
    payload: AdaptiveMCQSubmitRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student = get_or_create_student_profile(db, current_user.id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    try:
        return AdaptiveMCQSelectorService(db).submit_adaptive_mcq(
            student=student,
            selection_token=payload.selection_token,
            selected_option=payload.selected_option,
            response_time_ms=payload.response_time_ms,
            hint_used=payload.hint_used,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
