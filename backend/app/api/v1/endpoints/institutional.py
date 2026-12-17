"""Scoped Institutional & Cohort Management API Endpoints (Sprint 7B)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import (
    get_current_admin,
    get_current_user,
    verify_institution_admin,
    verify_institution_membership,
)
from backend.app.models.core_models import TeacherProfile, User
from backend.app.models.institutional_models import TeacherAssignment
from backend.app.schemas.institutional import (
    AcademicYearCreate,
    AcademicYearResponse,
    ClassSectionCreate,
    ClassSectionResponse,
    InstitutionCreate,
    InstitutionResponse,
    MembershipCreate,
    MembershipResponse,
    RosterEntryResponse,
    StudentEnrollmentCreate,
    StudentEnrollmentResponse,
    TeacherAssignmentCreate,
    TeacherAssignmentResponse,
)
from backend.app.services.institutional_service import InstitutionalService

router = APIRouter(prefix="/institutional", tags=["Institutional Management"])


@router.post("/institutions", response_model=InstitutionResponse, status_code=status.HTTP_201_CREATED)
def create_institution(
    payload: InstitutionCreate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionalService(db).create_institution(payload)


@router.get("/institutions", response_model=List[InstitutionResponse])
def list_my_institutions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return InstitutionalService(db).list_user_institutions(current_user)


@router.post("/institutions/{institution_id}/memberships", response_model=MembershipResponse, status_code=status.HTTP_201_CREATED)
def upsert_institution_membership(
    institution_id: str,
    payload: MembershipCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_institution_admin(current_user, db, institution_id)
    return InstitutionalService(db).upsert_membership(institution_id, payload, actor=current_user)


@router.post("/institutions/{institution_id}/academic-years", response_model=AcademicYearResponse, status_code=status.HTTP_201_CREATED)
def create_academic_year(
    institution_id: str,
    payload: AcademicYearCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_institution_admin(current_user, db, institution_id)
    return InstitutionalService(db).create_academic_year(institution_id, payload)


@router.post("/institutions/{institution_id}/sections", response_model=ClassSectionResponse, status_code=status.HTTP_201_CREATED)
def create_class_section(
    institution_id: str,
    payload: ClassSectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_institution_admin(current_user, db, institution_id)
    return InstitutionalService(db).create_section(institution_id, payload)


@router.post("/institutions/{institution_id}/assignments", response_model=TeacherAssignmentResponse, status_code=status.HTTP_201_CREATED)
def assign_teacher_to_section(
    institution_id: str,
    payload: TeacherAssignmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_institution_admin(current_user, db, institution_id)
    return InstitutionalService(db).assign_teacher(institution_id, payload)


@router.post("/institutions/{institution_id}/enrollments", response_model=StudentEnrollmentResponse, status_code=status.HTTP_201_CREATED)
def enroll_student_in_section(
    institution_id: str,
    payload: StudentEnrollmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_institution_admin(current_user, db, institution_id)
    return InstitutionalService(db).enroll_student(institution_id, payload)


@router.get("/institutions/{institution_id}/sections/{section_id}/roster", response_model=List[RosterEntryResponse])
def get_section_roster(
    institution_id: str,
    section_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mem = verify_institution_membership(
        current_user,
        db,
        institution_id=institution_id,
        allowed_roles=("INSTITUTION_ADMIN", "TEACHER"),
    )
    if mem is not None and mem.institutional_role == "TEACHER":
        teacher = db.query(TeacherProfile).filter(TeacherProfile.user_id == current_user.id).first()
        assigned = (
            db.query(TeacherAssignment)
            .filter(
                TeacherAssignment.institution_id == institution_id,
                TeacherAssignment.teacher_id == (teacher.id if teacher else ""),
                TeacherAssignment.section_id == section_id,
                TeacherAssignment.is_active == True,
            )
            .first()
        )
        if not assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Teacher is not assigned to this section.",
            )

    rows = InstitutionalService(db).get_section_roster(institution_id, section_id)
    return [
        RosterEntryResponse(
            enrollment_id=r.id,
            student_id=r.student_id,
            roll_number=r.roll_number,
            status=r.status,
            enrolled_at=r.enrolled_at,
        )
        for r in rows
    ]
