"""
Student Chapter & Combined-Chapter Examination API Router (Sprint 1).
"""

from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_student, verify_curriculum_standard_access, verify_student_ownership
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject
from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.services.chapter_exam_service import ChapterExamService, InsufficientQuestionCapacityError
from backend.app.services.pyq_concept_intelligence_service import PYQConceptIntelligenceService


router = APIRouter(prefix="/exams", tags=["Student Chapter Examinations"])


def _resolve_student_profile_id(current_user: User, db: Session) -> str:
    prof = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    return prof.id


class StartChapterExamRequest(BaseModel):
    exam_code: str = Field(default="NCERT_CHAPTER")
    mode: str = Field(default="SINGLE_CHAPTER")
    chapter_ids: List[str] = Field(..., min_length=1)
    question_count: int = Field(default=10, ge=1, le=100)
    duration_minutes: int = Field(default=30, ge=1, le=240)
    allow_repeat: bool = Field(default=False)


class SaveExamAnswerRequest(BaseModel):
    question_id: str
    selected_options: Optional[List[str]] = None
    numerical_value: Optional[float] = None
    status: str = Field(default="ANSWERED")
    time_spent_seconds: int = Field(default=0, ge=0)


@router.get("/availability", summary="Check eligible and unseen question capacity for selected chapters")
def check_exam_availability(
    chapter_ids: List[str] = Query(...),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    for cid in chapter_ids:
        verify_curriculum_standard_access(current_user, db, chapter_id=cid)
    return ChapterExamService(db).check_availability(chapter_ids=chapter_ids, student_id=student_id)


@router.post("/start", summary="Start a single-chapter, combined-chapter, or full-subject CBT exam")
def start_chapter_exam(
    payload: StartChapterExamRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    for cid in payload.chapter_ids:
        ch = db.query(Chapter).filter(Chapter.id == cid).first()
        if not ch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Chapter {cid} not found.")
        subj = db.query(Subject).filter(Subject.id == ch.subject_id).first()
        if subj:
            verify_curriculum_standard_access(current_user, db, standard_id=subj.standard_id)

    svc = ChapterExamService(db)
    try:
        return svc.start_exam(
            student_id=student_id,
            exam_code=payload.exam_code,
            mode=payload.mode,
            chapter_ids=payload.chapter_ids,
            question_count=payload.question_count,
            duration_minutes=payload.duration_minutes,
            allow_repeat=payload.allow_repeat,
        )
    except InsufficientQuestionCapacityError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error": {
                    "code": "INSUFFICIENT_QUESTION_CAPACITY",
                    "message": str(exc),
                    "field": "question_count",
                    "diagnostics": exc.diagnostics,
                },
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/sessions", summary="List current student's exam sessions")
def list_my_exam_sessions(
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    sessions = (
        db.query(CompetitiveAssessmentSession)
        .filter(CompetitiveAssessmentSession.student_id == student_id)
        .order_by(CompetitiveAssessmentSession.started_at.desc())
        .limit(20)
        .all()
    )
    svc = ChapterExamService(db)
    for s in sessions:
        if s.status == "IN_PROGRESS":
            svc.finalize_if_expired(s)
    return [
        {
            "session_id": s.id,
            "exam_code": s.exam_code,
            "mode": s.mode,
            "status": s.status,
            "total_questions": len(s.question_snapshot or []),
            "total_score": (s.submission_payload or {}).get("total_score"),
            "max_possible_score": (s.submission_payload or {}).get("max_possible_score"),
            "started_at": s.started_at.isoformat() if s.started_at else None,
        }
        for s in sessions
    ]


class StartPYQPaperRequest(BaseModel):
    simulation: bool = Field(default=False)
    question_count: Optional[int] = Field(default=None, ge=1, le=200)
    duration_minutes: int = Field(default=60, ge=1, le=240)


@router.get("/pyq-papers", summary="List 2015-2026 PYQ papers with honest verification & availability status")
def list_pyq_papers(
    exam_family: Optional[str] = Query(None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return ChapterExamService(db).get_pyq_papers_catalog(exam_family=exam_family)


@router.post("/pyq-papers/{paper_identifier}/start", summary="Start verified PYQ practice or complete paper simulation")
def start_pyq_paper_session(
    paper_identifier: str,
    payload: StartPYQPaperRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    svc = ChapterExamService(db)
    try:
        return svc.start_pyq_paper_session(
            student_id=student_id,
            paper_identifier=paper_identifier,
            simulation=payload.simulation,
            question_count=payload.question_count,
            duration_minutes=payload.duration_minutes,
        )
    except InsufficientQuestionCapacityError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error": {
                    "code": "INSUFFICIENT_QUESTION_CAPACITY",
                    "message": str(exc),
                    "field": "simulation",
                    "diagnostics": exc.diagnostics,
                },
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/pyq-concept-stats", summary="Normalized historical PYQ concept statistics")
def get_pyq_concept_stats(
    exam_code: Optional[str] = Query(None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return PYQConceptIntelligenceService(db).compute_historical_concept_stats(exam_code=exam_code)


@router.get("/concept-performance-map", summary="Student evidence-based concept performance map")
def get_student_concept_performance_map(
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    allowed_grades = []
    for st in db.query(Standard).filter(Standard.is_active == True).all():
        try:
            verify_curriculum_standard_access(current_user, db, standard_id=st.id)
            allowed_grades.append(st.grade_number)
        except HTTPException:
            continue
    return ChapterExamService(db).get_concept_performance_map(
        student_id=student_id,
        allowed_grade_numbers=allowed_grades or [10],
    )


@router.get("/{session_id}", summary="Get active exam session (recovery-safe, no answer keys)")
def get_exam_session(
    session_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    svc = ChapterExamService(db)
    try:
        sess = svc.get_session_for_student(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    verify_student_ownership(current_user, sess.student_id, db)
    return svc.format_client_session(sess)


@router.post("/{session_id}/save", summary="Save an exam response")
def save_exam_response(
    session_id: str,
    payload: SaveExamAnswerRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    svc = ChapterExamService(db)
    try:
        sess = svc.get_session_for_student(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    verify_student_ownership(current_user, sess.student_id, db)
    try:
        return svc.save_response(
            session_id=session_id,
            question_id=payload.question_id,
            selected_options=payload.selected_options,
            numerical_value=payload.numerical_value,
            status=payload.status,
            time_spent_seconds=payload.time_spent_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/{session_id}/submit", summary="Submit exam idempotently for server scoring")
def submit_exam_session(
    session_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    svc = ChapterExamService(db)
    try:
        sess = svc.get_session_for_student(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    verify_student_ownership(current_user, sess.student_id, db)
    return svc.submit_exam(session_id)


@router.get("/{session_id}/results", summary="Get submitted exam results and concept performance")
def get_exam_results(
    session_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    svc = ChapterExamService(db)
    try:
        sess = svc.get_session_for_student(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    verify_student_ownership(current_user, sess.student_id, db)
    try:
        return svc.get_exam_results(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
