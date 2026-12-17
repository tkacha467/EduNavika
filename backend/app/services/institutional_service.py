"""
Transactional Institutional & Cohort Management Service (Sprint 7B).

Enforces strict tenant consistency across institutions, academic years,
class sections, teacher assignments, and student enrollments while preserving
transfer/enrollment history and isolating research consent.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Standard, Subject
from backend.app.models.institutional_models import (
    AcademicYear,
    ClassSection,
    Institution,
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)
from backend.app.schemas.institutional import (
    AcademicYearCreate,
    ClassSectionCreate,
    InstitutionCreate,
    MembershipCreate,
    StudentEnrollmentCreate,
    TeacherAssignmentCreate,
)


class InstitutionalService:
    def __init__(self, db: Session):
        self.db = db

    def create_institution(self, payload: InstitutionCreate) -> Institution:
        code = payload.code.strip().upper()
        existing = self.db.query(Institution).filter(Institution.code == code).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Institution code '{code}' already exists.",
            )
        inst = Institution(code=code, name=payload.name.strip(), board=payload.board.strip(), is_active=True)
        self.db.add(inst)
        self.db.commit()
        self.db.refresh(inst)
        return inst

    def list_user_institutions(self, user: User) -> List[Institution]:
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        if role_val.upper() == "ADMIN":
            return self.db.query(Institution).filter(Institution.is_active == True).order_by(Institution.name.asc()).all()
        return (
            self.db.query(Institution)
            .join(InstitutionMembership, InstitutionMembership.institution_id == Institution.id)
            .filter(
                InstitutionMembership.user_id == user.id,
                InstitutionMembership.is_active == True,
                Institution.is_active == True,
            )
            .order_by(Institution.name.asc())
            .all()
        )

    def upsert_membership(
        self,
        institution_id: str,
        payload: MembershipCreate,
        actor: Optional[User] = None,
    ) -> InstitutionMembership:
        inst = self.db.query(Institution).filter(Institution.id == institution_id, Institution.is_active == True).first()
        if not inst:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active institution not found.")
        user = self.db.query(User).filter(User.id == payload.user_id, User.is_active == True).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active user not found.")

        if actor is not None:
            actor_role = actor.role.value if hasattr(actor.role, "value") else str(actor.role)
            if actor_role.upper() != "ADMIN" and payload.institutional_role == "INSTITUTION_ADMIN":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only platform ADMIN may grant INSTITUTION_ADMIN privileges.",
                )

        existing = (
            self.db.query(InstitutionMembership)
            .filter(
                InstitutionMembership.institution_id == institution_id,
                InstitutionMembership.user_id == payload.user_id,
            )
            .first()
        )
        if existing:
            existing.institutional_role = payload.institutional_role
            existing.is_active = payload.is_active
            self.db.commit()
            self.db.refresh(existing)
            return existing

        mem = InstitutionMembership(
            institution_id=institution_id,
            user_id=payload.user_id,
            institutional_role=payload.institutional_role,
            is_active=payload.is_active,
        )
        self.db.add(mem)
        self.db.commit()
        self.db.refresh(mem)
        return mem

    def create_academic_year(self, institution_id: str, payload: AcademicYearCreate) -> AcademicYear:
        inst = self.db.query(Institution).filter(Institution.id == institution_id, Institution.is_active == True).first()
        if not inst:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active institution not found.")
        if payload.ends_on <= payload.starts_on:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ends_on must be after starts_on.")
        dup = (
            self.db.query(AcademicYear)
            .filter(AcademicYear.institution_id == institution_id, AcademicYear.label == payload.label.strip())
            .first()
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Academic year label already exists.")

        ay = AcademicYear(
            institution_id=institution_id,
            label=payload.label.strip(),
            starts_on=payload.starts_on,
            ends_on=payload.ends_on,
            is_current=payload.is_current,
            is_active=True,
        )
        self.db.add(ay)
        self.db.commit()
        self.db.refresh(ay)
        return ay

    def create_section(self, institution_id: str, payload: ClassSectionCreate) -> ClassSection:
        ay = self.db.query(AcademicYear).filter(AcademicYear.id == payload.academic_year_id).first()
        if not ay or ay.institution_id != institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Academic year does not belong to this institution.",
            )
        std = self.db.query(Standard).filter(Standard.id == payload.standard_id).first()
        if not std:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Standard not found.")
        dup = (
            self.db.query(ClassSection)
            .filter(
                ClassSection.academic_year_id == ay.id,
                ClassSection.standard_id == std.id,
                ClassSection.name == payload.name.strip(),
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Section already exists for this year/grade.")

        sec = ClassSection(
            institution_id=institution_id,
            academic_year_id=ay.id,
            standard_id=std.id,
            name=payload.name.strip(),
            stream=payload.stream.strip() if payload.stream else None,
            is_active=True,
        )
        self.db.add(sec)
        self.db.commit()
        self.db.refresh(sec)
        return sec

    def assign_teacher(self, institution_id: str, payload: TeacherAssignmentCreate) -> TeacherAssignment:
        sec = self.db.query(ClassSection).filter(ClassSection.id == payload.section_id, ClassSection.is_active == True).first()
        if not sec or sec.institution_id != institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Section does not belong to this institution.",
            )
        teacher = self.db.query(TeacherProfile).filter(TeacherProfile.id == payload.teacher_id).first()
        if not teacher:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher profile not found.")
        mem = (
            self.db.query(InstitutionMembership)
            .filter(
                InstitutionMembership.institution_id == institution_id,
                InstitutionMembership.user_id == teacher.user_id,
                InstitutionMembership.is_active == True,
            )
            .first()
        )
        if not mem:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Teacher must hold an active membership in this institution before assignment.",
            )
        subj = self.db.query(Subject).filter(Subject.id == payload.subject_id).first()
        if not subj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

        existing = (
            self.db.query(TeacherAssignment)
            .filter(
                TeacherAssignment.teacher_id == teacher.id,
                TeacherAssignment.section_id == sec.id,
                TeacherAssignment.subject_id == subj.id,
            )
            .first()
        )
        if existing:
            if existing.is_active:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Teacher already assigned to this section/subject.")
            existing.is_active = True
            existing.assignment_role = payload.assignment_role
            self.db.commit()
            self.db.refresh(existing)
            return existing

        assign = TeacherAssignment(
            institution_id=institution_id,
            teacher_id=teacher.id,
            section_id=sec.id,
            subject_id=subj.id,
            assignment_role=payload.assignment_role,
            is_active=True,
        )
        self.db.add(assign)
        self.db.commit()
        self.db.refresh(assign)
        return assign

    def enroll_student(self, institution_id: str, payload: StudentEnrollmentCreate) -> StudentEnrollment:
        sec = self.db.query(ClassSection).filter(ClassSection.id == payload.section_id, ClassSection.is_active == True).first()
        if not sec or sec.institution_id != institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Target section does not belong to this institution.",
            )
        student = self.db.query(StudentProfile).filter(StudentProfile.id == payload.student_id).first()
        if not student:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")

        # Prevent duplicate enrollment in same section
        same_sec = (
            self.db.query(StudentEnrollment)
            .filter(StudentEnrollment.student_id == student.id, StudentEnrollment.section_id == sec.id)
            .first()
        )
        if same_sec:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Student already has an enrollment record in this section.",
            )

        # Check active enrollment in the same academic year
        active_same_year = (
            self.db.query(StudentEnrollment)
            .join(ClassSection, ClassSection.id == StudentEnrollment.section_id)
            .filter(
                StudentEnrollment.student_id == student.id,
                StudentEnrollment.status == "ACTIVE",
                ClassSection.academic_year_id == sec.academic_year_id,
            )
            .first()
        )
        if active_same_year:
            if payload.transfer_from_section_id and active_same_year.section_id == payload.transfer_from_section_id:
                active_same_year.status = "TRANSFERRED"
                active_same_year.ended_at = datetime.now(timezone.utc)
            else:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Student already has an ACTIVE enrollment in this academic year; specify transfer_from_section_id to transfer.",
                )

        enr = StudentEnrollment(
            institution_id=institution_id,
            academic_year_id=sec.academic_year_id,
            student_id=student.id,
            section_id=sec.id,
            roll_number=payload.roll_number.strip() if payload.roll_number else None,
            status="ACTIVE",
            enrolled_at=datetime.now(timezone.utc),
        )
        self.db.add(enr)
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent duplicate active enrollment rejected.",
            ) from exc
        self.db.refresh(enr)
        return enr

    def get_section_roster(self, institution_id: str, section_id: str) -> List[StudentEnrollment]:
        sec = self.db.query(ClassSection).filter(ClassSection.id == section_id).first()
        if not sec or sec.institution_id != institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Section does not belong to this institution.",
            )
        return (
            self.db.query(StudentEnrollment)
            .filter(
                StudentEnrollment.institution_id == institution_id,
                StudentEnrollment.section_id == section_id,
                StudentEnrollment.status == "ACTIVE",
            )
            .order_by(StudentEnrollment.enrolled_at.asc())
            .all()
        )
