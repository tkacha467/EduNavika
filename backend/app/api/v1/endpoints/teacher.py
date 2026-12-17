"""Secure Teacher Intelligence API Endpoints (Sprint 7C)."""

from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_student, get_current_teacher
from backend.app.models.core_models import User
from backend.app.schemas.teacher import (
    SectionAnalyticsResponse,
    SectionStudentsPageResponse,
    StudentIntelligenceResponse,
    TeacherCohortItem,
    TeacherInterventionCreateRequest,
    TeacherInterventionCreateResponse,
    TeacherInterventionItem,
    TeacherInterventionListResponse,
)
from backend.app.services.teacher_intelligence_service import TeacherIntelligenceService
from backend.app.services.teacher_intervention_service import TeacherInterventionService

router = APIRouter(prefix="/teacher", tags=["Teacher Intelligence"])
student_router = APIRouter(prefix="/student", tags=["Student Interventions"])


@router.get("/my-cohorts", response_model=List[TeacherCohortItem])
def get_my_cohorts(
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherIntelligenceService(db).list_my_cohorts(current_user)


@router.get("/cohorts/{section_id}/analytics", response_model=SectionAnalyticsResponse)
def get_cohort_analytics(
    section_id: str,
    institution_id: str = Query(...),
    subject_id: str = Query(...),
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherIntelligenceService(db).get_section_analytics(
        user=current_user,
        institution_id=institution_id,
        section_id=section_id,
        subject_id=subject_id,
    )


@router.get("/cohorts/{section_id}/students", response_model=SectionStudentsPageResponse)
def get_cohort_students(
    section_id: str,
    institution_id: str = Query(...),
    subject_id: str = Query(...),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherIntelligenceService(db).list_section_students(
        user=current_user,
        institution_id=institution_id,
        section_id=section_id,
        subject_id=subject_id,
        limit=limit,
        offset=offset,
    )


@router.get("/cohorts/{section_id}/students/{student_id}/intelligence", response_model=StudentIntelligenceResponse)
def get_cohort_student_intelligence(
    section_id: str,
    student_id: str,
    institution_id: str = Query(...),
    subject_id: str = Query(...),
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherIntelligenceService(db).get_student_intelligence(
        user=current_user,
        institution_id=institution_id,
        section_id=section_id,
        subject_id=subject_id,
        student_id=student_id,
    )


@router.post("/interventions", response_model=TeacherInterventionCreateResponse, status_code=201)
def create_teacher_intervention(
    payload: TeacherInterventionCreateRequest,
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherInterventionService(db).create_intervention(
        user=current_user,
        institution_id=payload.institution_id,
        section_id=payload.section_id,
        subject_id=payload.subject_id,
        intervention_kind=payload.intervention_kind,
        assignment_scope=payload.assignment_scope,
        student_id=payload.student_id,
        topic_id=payload.topic_id,
        chapter_id=payload.chapter_id,
        reason=payload.reason,
        due_at=payload.due_at,
        supporting_evidence=payload.supporting_evidence,
        note=payload.note,
    )


@router.get("/cohorts/{section_id}/interventions", response_model=TeacherInterventionListResponse)
def list_cohort_interventions(
    section_id: str,
    institution_id: str = Query(...),
    subject_id: str = Query(...),
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherInterventionService(db).list_cohort_interventions(
        user=current_user,
        institution_id=institution_id,
        section_id=section_id,
        subject_id=subject_id,
    )


@router.post("/interventions/{action_id}/cancel", response_model=TeacherInterventionItem)
def cancel_teacher_intervention(
    action_id: str,
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db),
):
    return TeacherInterventionService(db).cancel_intervention(user=current_user, action_id=action_id)


@student_router.get("/interventions", response_model=List[TeacherInterventionItem])
def list_my_teacher_interventions(
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return TeacherInterventionService(db).list_student_interventions(user=current_user)


@student_router.post("/interventions/{action_id}/open", response_model=TeacherInterventionItem)
def open_my_teacher_intervention(
    action_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return TeacherInterventionService(db).open_student_intervention(user=current_user, action_id=action_id)


@student_router.post("/interventions/{action_id}/complete", response_model=TeacherInterventionItem)
def complete_my_teacher_intervention(
    action_id: str,
    current_user: User = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return TeacherInterventionService(db).complete_student_intervention(user=current_user, action_id=action_id)
