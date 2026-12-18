"""
Academic Content Review & Promotion API Router (Sprint 2 — Batch 4).

Strictly requires REVIEWER or ADMIN role (never STUDENT or unauthorized TEACHER).
"""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.core_models import User
from backend.app.services.academic_review_service import AcademicReviewService


router = APIRouter(prefix="/academic-review", tags=["Academic Content Review"])


def get_current_academic_reviewer(current_user: User = Depends(get_current_user)) -> User:
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() not in ("REVIEWER", "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Academic reviewer or admin authorization required.",
        )
    return current_user


class ReviewDecisionRequest(BaseModel):
    decision: str = Field(..., description="APPROVE, REJECT, or REQUEST_CORRECTION")
    notes: str = Field(default="", max_length=2000)
    corrected_text: Optional[str] = Field(default=None)
    expected_version: Optional[int] = Field(default=None, ge=1)
    student_learning: bool = Field(default=False)
    operational_practice: bool = Field(default=False)
    question_generation: bool = Field(default=False)
    formal_research: bool = Field(default=False)


@router.get("/queue", summary="List staged LearningContent items for academic review")
def list_academic_review_queue(
    standard_id: Optional[str] = Query(None),
    subject_id: Optional[str] = Query(None),
    chapter_id: Optional[str] = Query(None),
    topic_id: Optional[str] = Query(None),
    review_status: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None, max_length=120),
    issue_type: Optional[str] = Query(None),
    prioritize_complete_chapters: bool = Query(True),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    return AcademicReviewService(db).list_review_queue(
        standard_id=standard_id,
        subject_id=subject_id,
        chapter_id=chapter_id,
        topic_id=topic_id,
        status=review_status,
        search=search,
        issue_type=issue_type,
        prioritize_complete_chapters=prioritize_complete_chapters,
        limit=limit,
        offset=offset,
    )


@router.post("/{content_id}/decision", summary="Approve, reject, or request correction on LearningContent")
def submit_academic_review_decision(
    content_id: str,
    payload: ReviewDecisionRequest,
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    try:
        return AcademicReviewService(db).submit_review_decision(
            content_id=content_id,
            reviewer_id=current_user.id,
            decision=payload.decision,
            notes=payload.notes,
            corrected_text=payload.corrected_text,
            expected_version=payload.expected_version,
            student_learning=payload.student_learning,
            operational_practice=payload.operational_practice,
            question_generation=payload.question_generation,
            formal_research=payload.formal_research,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


class PYQReviewDecisionRequest(BaseModel):
    decision: str = Field(..., description="APPROVE, REJECT, or REQUEST_CORRECTION")
    notes: str = Field(default="", max_length=2000)
    corrected_text: Optional[str] = Field(default=None)
    official_answer: Optional[str] = Field(default=None, max_length=64)


@router.get("/pyq-queue", summary="List multimodal/quarantined PYQ questions for academic review")
def list_pyq_review_queue(
    paper_identifier: Optional[str] = Query(None),
    quarantine_status: Optional[str] = Query(None),
    has_diagram: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    return AcademicReviewService(db).list_pyq_review_queue(
        paper_identifier=paper_identifier,
        quarantine_status=quarantine_status,
        has_diagram=has_diagram,
        limit=limit,
        offset=offset,
    )


@router.post("/pyq/{question_id}/decision", summary="Approve, reject, or request correction on a multimodal PYQ question")
def submit_pyq_review_decision(
    question_id: str,
    payload: PYQReviewDecisionRequest,
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    try:
        return AcademicReviewService(db).submit_pyq_review_decision(
            question_id=question_id,
            reviewer_id=current_user.id,
            decision=payload.decision,
            notes=payload.notes,
            corrected_text=payload.corrected_text,
            official_answer=payload.official_answer,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


class MCQReviewDecisionRequest(BaseModel):
    decision: str = Field(..., description="APPROVE, REJECT, or REQUEST_CORRECTION")
    expected_content_fingerprint: str = Field(..., min_length=8, max_length=64)
    formal_assessment_eligible: bool = Field(default=False)
    notes: str = Field(default="", max_length=2000)


@router.get("/mcq-queue", summary="List MCQ candidates with round-eligibility and answer-distribution checks")
def list_mcq_review_queue(
    topic_id: Optional[str] = Query(None),
    round_slot: Optional[str] = Query(None),
    status_filter: Optional[str] = Query("DRAFT", alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    return AcademicReviewService(db).list_mcq_review_queue(
        topic_id=topic_id,
        round_slot=round_slot,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )


@router.post("/mcq/{question_id}/decision", summary="Version-bound academic review decision on MCQ candidate")
def submit_mcq_review_decision(
    question_id: str,
    payload: MCQReviewDecisionRequest,
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    try:
        return AcademicReviewService(db).submit_mcq_review_decision(
            question_id=question_id,
            reviewer_id=current_user.id,
            decision=payload.decision,
            expected_content_fingerprint=payload.expected_content_fingerprint,
            formal_assessment_eligible=payload.formal_assessment_eligible,
            notes=payload.notes,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


class StagingPromotionRequest(BaseModel):
    expected_content_fingerprint: str = Field(..., min_length=8, max_length=64)
    usage_rights_cleared: bool = Field(default=False)
    notes: str = Field(default="", max_length=2000)


def _open_staging_session(request_obj: Any):
    from pathlib import Path
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    staging_path = getattr(getattr(request_obj, "app", None), "state", None)
    custom_url = getattr(staging_path, "staging_db_url", None) if staging_path else None
    if custom_url:
        url = custom_url
    else:
        p = Path("data/ce3b_staging.db").resolve()
        if not p.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staging database not found.")
        url = f"sqlite:///file:{p.as_posix()}?mode=ro&uri=true"
    eng = create_engine(url, connect_args={"check_same_thread": False})
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    return eng, Sess()


@router.get("/staging-queue", summary="Inspect CE3B staged learning records with provenance and quality metadata")
def list_staging_review_queue(
    request: Request,
    subject: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    eng, st_db = _open_staging_session(request)
    try:
        return AcademicReviewService(db).list_staging_review_queue(
            staging_db=st_db,
            subject_filter=subject,
            limit=limit,
            offset=offset,
        )
    finally:
        st_db.close()
        eng.dispose()


@router.post("/staging/{lc_id}/promote", summary="Controlled, version-bound promotion of one approved staged record")
def promote_staged_learning_content(
    lc_id: str,
    payload: StagingPromotionRequest,
    request: Request,
    current_user: User = Depends(get_current_academic_reviewer),
    db: Session = Depends(get_db),
):
    eng, st_db = _open_staging_session(request)
    try:
        return AcademicReviewService(db).promote_staged_learning_content(
            staging_db=st_db,
            learning_content_id=lc_id,
            reviewer_id=current_user.id,
            expected_content_fingerprint=payload.expected_content_fingerprint,
            usage_rights_cleared=payload.usage_rights_cleared,
            notes=payload.notes,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    finally:
        st_db.close()
        eng.dispose()
