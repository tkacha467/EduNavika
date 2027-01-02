"""
Student Chapter & Combined-Chapter Examination API Router (Sprint 1).
"""

from __future__ import annotations

from typing import List, Optional
from urllib.parse import unquote
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import (
    get_current_student,
    get_current_user,
    verify_curriculum_standard_access,
    verify_student_ownership,
)
from backend.app.domain.pyq_identity import sqlalchemy_publication_eligible_filters
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject
from backend.app.models.competitive_models import CompetitiveAssessmentSession, Question, QuestionOption
from backend.app.services.chapter_exam_service import ChapterExamService, InsufficientQuestionCapacityError
from backend.app.services.learning_copilot_service import ActiveExamBlockedError, LearningCopilotService
from backend.app.services.pyq_concept_intelligence_service import PYQConceptIntelligenceService
from backend.app.services.pyq_processing_engine import DEFAULT_PYQ_ASSETS_ROOT


router = APIRouter(prefix="/exams", tags=["Student Chapter Examinations"])

_ALLOWED_ASSET_EXTS = {".png", ".svg", ".jpg", ".jpeg"}


@router.get("/assets/{asset_path:path}", summary="Serve controlled visual diagram asset for authenticated users")
def get_pyq_visual_asset(
    asset_path: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve cropped PYQ diagram assets strictly inside DEFAULT_PYQ_ASSETS_ROOT with quarantine enforcement."""
    decoded = unquote(asset_path or "")
    if (
        not asset_path
        or "\x00" in decoded
        or "\\" in asset_path
        or "\\" in decoded
        or asset_path.startswith("/")
        or decoded.startswith("/")
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid asset path.")

    # Reject explicit or encoded traversal segments
    for candidate in (asset_path, decoded):
        if ".." in candidate.split("/"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Asset path traversal forbidden.")

    root = DEFAULT_PYQ_ASSETS_ROOT.resolve()
    target = (root / asset_path).resolve()
    try:
        rel_path = target.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Asset path traversal forbidden.") from exc

    if target.suffix.lower() not in _ALLOWED_ASSET_EXTS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported asset media type.")
    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visual asset not found.")

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() not in ("REVIEWER", "TEACHER", "ADMIN"):
        asset_url = f"/api/v1/exams/assets/{rel_path.as_posix()}"
        approved_q = (
            db.query(Question.id)
            .filter(
                Question.diagram_asset_url == asset_url,
                *sqlalchemy_publication_eligible_filters(Question),
            )
            .first()
        )
        approved_opt = (
            db.query(QuestionOption.id)
            .join(Question, QuestionOption.question_id == Question.id)
            .filter(
                QuestionOption.diagram_asset_url == asset_url,
                *sqlalchemy_publication_eligible_filters(Question),
            )
            .first()
        )
        if not approved_q and not approved_opt:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Visual asset is quarantined, rights-pending, or not approved for student access.",
            )

    media_type = "image/svg+xml" if target.suffix.lower() == ".svg" else f"image/{target.suffix.lower().lstrip('.')}"
    return FileResponse(str(target), media_type=media_type)


def _resolve_student_profile_id(current_user: User, db: Session) -> str:
    prof = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    return prof.id


class StartChapterExamRequest(BaseModel):
    exam_code: str = Field(default="NCERT_CHAPTER")
    mode: str = Field(default="SINGLE_CHAPTER")
    chapter_ids: List[str] = Field(default_factory=list)
    question_count: int = Field(default=10, ge=1, le=100)
    duration_minutes: int = Field(default=30, ge=1, le=240)
    allow_repeat: bool = Field(default=False)


class SaveExamAnswerRequest(BaseModel):
    question_id: str
    selected_options: Optional[List[str]] = None
    numerical_value: Optional[float] = None
    status: str = Field(default="ANSWERED")
    time_spent_seconds: int = Field(default=0, ge=0)


class CopilotAskRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=500)
    topic_id: Optional[str] = Field(default=None)
    chapter_id: Optional[str] = Field(default=None)
    session_id: Optional[str] = Field(default=None)
    question_id: Optional[str] = Field(default=None)
    intent: str = Field(default="EXPLAIN_CONCEPT", max_length=64)


@router.post("/copilot/ask", summary="Ask the grounded EduNavika AI Learning Copilot")
def ask_learning_copilot(
    payload: CopilotAskRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    from backend.app.domain.product_scope import get_active_supported_chapter, get_active_supported_topic
    if payload.chapter_id:
        if not get_active_supported_chapter(db, payload.chapter_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found or outside active Standard 11-12 scope.")
        verify_curriculum_standard_access(current_user, db, chapter_id=payload.chapter_id)
    elif payload.topic_id:
        t = get_active_supported_topic(db, payload.topic_id)
        if not t:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found or outside active Standard 11-12 scope.")
        verify_curriculum_standard_access(current_user, db, chapter_id=t.chapter_id)

    try:
        from backend.app.core.config import settings
        if settings.ENABLE_GROUNDED_TUTOR_V2 or settings.ENABLE_NEURO_SYMBOLIC_MATH:
            from backend.app.services.grounded_copilot_adapter import handle_grounded_copilot_ask
            return handle_grounded_copilot_ask(
                prompt=payload.prompt,
                intent=payload.intent,
            )
        return LearningCopilotService(db).ask(
            student_id=student_id,
            prompt=payload.prompt,
            topic_id=payload.topic_id,
            chapter_id=payload.chapter_id,
            session_id=payload.session_id,
            question_id=payload.question_id,
            intent=payload.intent,
        )
    except ActiveExamBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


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
    from backend.app.domain.product_scope import get_active_supported_chapter
    for cid in payload.chapter_ids:
        ch = get_active_supported_chapter(db, cid)
        if not ch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Chapter {cid} not found or outside active Standard 11-12 scope.")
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


@router.get("/pyq-catalogue", summary="Unified filterable PYQ catalogue with role-based visibility (EI-7B.3)")
def get_unified_pyq_catalogue(
    exam_code: Optional[str] = Query(None),
    year: Optional[int] = Query(None, ge=2000, le=2035),
    exam_date: Optional[str] = Query(None),
    session: Optional[str] = Query(None),
    shift: Optional[str] = Query(None),
    paper: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    subject_id: Optional[str] = Query(None),
    chapter_id: Optional[str] = Query(None),
    topic_id: Optional[str] = Query(None),
    question_type: Optional[str] = Query(None),
    eligibility: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    is_privileged = role_val.upper() in ("REVIEWER", "TEACHER", "ADMIN")
    return ChapterExamService(db).get_unified_pyq_catalogue(
        is_privileged=is_privileged,
        exam_code=exam_code,
        year=year,
        exam_date=exam_date,
        session=session,
        shift=shift,
        paper=paper,
        language=language,
        subject_id=subject_id,
        chapter_id=chapter_id,
        topic_id=topic_id,
        question_type=question_type,
        eligibility=eligibility,
        page=page,
        page_size=page_size,
    )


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
    from backend.app.domain.product_scope import SUPPORTED_GRADES
    return ChapterExamService(db).get_concept_performance_map(
        student_id=student_id,
        allowed_grade_numbers=allowed_grades or list(SUPPORTED_GRADES),
    )


@router.get("/operational-status", summary="Honest operational content & question readiness counts")
def get_operational_content_status(
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    from backend.app.domain.enums import QuestionStatus
    from backend.app.models.assessment_models import MCQQuestion
    from backend.app.models.competitive_models import Question
    from backend.app.models.curriculum_models import LearningContent

    all_lc = db.query(LearningContent).all()
    reviewed_lc = sum(1 for lc in all_lc if (lc.content_metadata or {}).get("academic_review"))
    published_lc = sum(
        1
        for lc in all_lc
        if ((lc.content_metadata or {}).get("academic_review") or {}).get("status") == "HUMAN_APPROVED"
    )
    verified_comp_qs = (
        db.query(Question)
        .filter(*sqlalchemy_publication_eligible_filters(Question))
        .count()
    )
    verified_mcqs = (
        db.query(MCQQuestion)
        .filter(MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED]))
        .count()
    )
    draft_mcqs = db.query(MCQQuestion).filter(MCQQuestion.status == QuestionStatus.DRAFT).count()
    rejected_mcqs = db.query(MCQQuestion).filter(MCQQuestion.status == QuestionStatus.REJECTED).count()

    pyq_cat = ChapterExamService(db).get_pyq_papers_catalog()
    complete_papers = sum(1 for p in pyq_cat["papers"] if p["availability_status"] == "COMPLETE_VERIFIED")
    return {
        "staged_learning_contents": len(all_lc),
        "reviewed_learning_contents": reviewed_lc,
        "published_learning_contents": published_lc,
        "verified_questions": verified_comp_qs + verified_mcqs,
        "draft_questions": draft_mcqs,
        "rejected_questions": rejected_mcqs,
        "complete_verified_papers": complete_papers,
    }


@router.get("/concept-lab/{topic_id}", summary="Concept Lab payload with approved content only and observed evidence")
def get_concept_lab_topic(
    topic_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    from backend.app.domain.enums import QuestionStatus
    from backend.app.models.adaptive_models import LearningEvent
    from backend.app.models.assessment_models import MCQQuestion
    from backend.app.models.competitive_models import Question
    from backend.app.models.curriculum_models import LearningContent
    from backend.app.models.textbook_models import CurriculumConcept

    from backend.app.domain.product_scope import get_active_supported_topic
    topic = get_active_supported_topic(db, topic_id)
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")
    ch = db.query(Chapter).filter(Chapter.id == topic.chapter_id).first()
    subj = db.query(Subject).filter(Subject.id == ch.subject_id).first() if ch else None
    if subj:
        verify_curriculum_standard_access(current_user, db, standard_id=subj.standard_id)

    student_id = _resolve_student_profile_id(current_user, db)
    concept = db.query(CurriculumConcept).filter(CurriculumConcept.topic_id == topic_id).first()

    # Only HUMAN_APPROVED + student_learning=True content may be shown to students
    approved_contents = []
    for lc in db.query(LearningContent).filter(LearningContent.topic_id == topic_id).all():
        rev = (lc.content_metadata or {}).get("academic_review") or {}
        elig = rev.get("purpose_eligibility") or {}
        if rev.get("status") == "HUMAN_APPROVED" and elig.get("student_learning"):
            approved_contents.append(
                {
                    "content_id": lc.id,
                    "title": lc.title,
                    "content_text": lc.content_text,
                    "source_document": lc.source_document,
                    "source_page": lc.source_page,
                }
            )

    verified_pyqs = (
        db.query(Question)
        .filter(
            Question.topic_id == topic_id,
            *sqlalchemy_publication_eligible_filters(Question),
        )
        .limit(5)
        .all()
    )
    eligible_mcqs = (
        db.query(MCQQuestion)
        .filter(
            MCQQuestion.topic_id == topic_id,
            MCQQuestion.status.in_([QuestionStatus.APPROVED, QuestionStatus.PUBLISHED]),
        )
        .count()
    )
    evs = (
        db.query(LearningEvent)
        .filter(LearningEvent.student_id == student_id, LearningEvent.topic_id == topic_id)
        .all()
    )
    att = sum(1 for e in evs if e.correctness is not None)
    corr = sum(1 for e in evs if e.correctness is True)

    return {
        "topic_id": topic.id,
        "topic_title": topic.title,
        "chapter_id": ch.id if ch else None,
        "chapter_title": ch.title if ch else "Unknown",
        "subject_name": subj.name if subj else "Science",
        "learning_objective": concept.learning_objective if concept else topic.description,
        "formulas": concept.math_expressions_json if (concept and concept.math_expressions_json) else [],
        "content_status": "APPROVED_CONTENT_AVAILABLE" if approved_contents else "CONTENT_PENDING_REVIEW",
        "approved_explanations": approved_contents,
        "verified_pyq_count": len(verified_pyqs),
        "verified_pyqs_preview": [
            {"question_id": q.id, "question_text": q.question_text[:200]} for q in verified_pyqs
        ],
        "eligible_practice_count": eligible_mcqs + len(verified_pyqs),
        "observed_performance": {
            "attempt_count": att,
            "correct_count": corr,
            "observed_accuracy": round(corr / att, 4) if att > 0 else None,
            "evidence_status": (
                "UNASSESSED"
                if att == 0
                else ("INSUFFICIENT_EVIDENCE" if att < 3 else ("NEEDS_PRACTICE" if corr / att < 0.6 else "ADEQUATE_OBSERVED_PERFORMANCE"))
            ),
        },
        "recommended_next_action": (
            "Explore the interactive simulation and attempt chapter practice questions."
            if (eligible_mcqs + len(verified_pyqs)) > 0
            else "Review the interactive simulation; verified practice items are pending academic review."
        ),
    }


@router.get("/mistake-notebook", summary="Student Mistake Notebook derived from persistent exam responses")
def get_student_mistake_notebook(
    subject: Optional[str] = Query(None),
    chapter: Optional[str] = Query(None),
    resolved: Optional[bool] = Query(None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    return ChapterExamService(db).get_mistake_notebook(
        student_id=student_id,
        subject_filter=subject,
        chapter_filter=chapter,
        resolved_filter=resolved,
    )


def _resolve_allowed_grades(current_user: User, db: Session) -> List[int]:
    from backend.app.domain.product_scope import SUPPORTED_GRADES
    allowed_grades: List[int] = []
    for st in (
        db.query(Standard)
        .filter(Standard.is_active == True, Standard.grade_number.in_(SUPPORTED_GRADES))
        .all()
    ):
        try:
            verify_curriculum_standard_access(current_user, db, standard_id=st.id)
            allowed_grades.append(st.grade_number)
        except HTTPException:
            continue
    return allowed_grades or list(SUPPORTED_GRADES)


@router.get("/recommended-actions", summary="Deterministic, explainable next learning actions")
def get_student_recommended_actions(
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    student_id = _resolve_student_profile_id(current_user, db)
    return ChapterExamService(db).get_recommended_actions(
        student_id=student_id,
        allowed_grade_numbers=_resolve_allowed_grades(current_user, db),
    )


@router.get("/navigator", summary="Unified Learning Navigator decision contract")
def get_learning_navigator(
    topic_id: Optional[str] = Query(None),
    chapter_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    from backend.app.services.learning_navigator_service import LearningNavigatorService

    student_id = _resolve_student_profile_id(current_user, db)
    if chapter_id:
        from backend.app.domain.product_scope import get_active_supported_chapter
        if not get_active_supported_chapter(db, chapter_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chapter not found.")
        verify_curriculum_standard_access(current_user, db, chapter_id=chapter_id)
    elif topic_id:
        from backend.app.domain.product_scope import get_active_supported_topic
        t = get_active_supported_topic(db, topic_id)
        if not t:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")
        verify_curriculum_standard_access(current_user, db, chapter_id=t.chapter_id)

    return LearningNavigatorService(db).recommend_pathway(
        student_id=student_id,
        allowed_grade_numbers=_resolve_allowed_grades(current_user, db),
        topic_id=topic_id,
        chapter_id=chapter_id,
    )


class StudyPlanRescheduleRequest(BaseModel):
    revision_plan_id: str = Field(..., min_length=1)
    target_date: str = Field(..., min_length=8, max_length=16, description="YYYY-MM-DD")


@router.get("/study-planner", summary="Configurable daily and weekly personalized study planner")
def get_study_planner(
    daily_minutes: int = Query(60, ge=15, le=180),
    horizon_days: int = Query(7, ge=1, le=14),
    goal: str = Query("BALANCED_MASTERY", max_length=64),
    rest_days: Optional[str] = Query(None, max_length=120, description="Comma-separated weekday names or YYYY-MM-DD"),
    include_breaks: bool = Query(True),
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    from backend.app.services.learning_navigator_service import LearningNavigatorService

    student_id = _resolve_student_profile_id(current_user, db)
    parsed_rest = [x.strip() for x in (rest_days or "").split(",") if x.strip()]
    return LearningNavigatorService(db).build_study_plan(
        student_id=student_id,
        allowed_grade_numbers=_resolve_allowed_grades(current_user, db),
        daily_budget_minutes=daily_minutes,
        horizon_days=horizon_days,
        academic_goal=goal,
        rest_days=parsed_rest,
        include_breaks=include_breaks,
    )


@router.post("/study-planner/reschedule", summary="Reschedule a student-owned pending revision item")
def reschedule_study_plan_task(
    payload: StudyPlanRescheduleRequest,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    from backend.app.services.learning_navigator_service import LearningNavigatorService

    student_id = _resolve_student_profile_id(current_user, db)
    try:
        return LearningNavigatorService(db).reschedule_revision_task(
            student_id=student_id,
            revision_plan_id=payload.revision_plan_id,
            target_date_iso=payload.target_date,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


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
