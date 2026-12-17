"""Pydantic schemas for Sprint 7B Institutional & Cohort Management APIs."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class InstitutionCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=255)
    board: str = Field(default="GSEB", min_length=2, max_length=60)


class InstitutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    board: str
    is_active: bool


class MembershipCreate(BaseModel):
    user_id: str
    institutional_role: Literal["INSTITUTION_ADMIN", "TEACHER", "REVIEWER"]
    is_active: bool = True


class MembershipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    institution_id: str
    user_id: str
    institutional_role: str
    is_active: bool


class AcademicYearCreate(BaseModel):
    label: str = Field(..., min_length=4, max_length=32)
    starts_on: date
    ends_on: date
    is_current: bool = True


class AcademicYearResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    institution_id: str
    label: str
    starts_on: date
    ends_on: date
    is_current: bool
    is_active: bool


class ClassSectionCreate(BaseModel):
    academic_year_id: str
    standard_id: str
    name: str = Field(..., min_length=1, max_length=64)
    stream: Optional[str] = Field(default=None, max_length=40)


class ClassSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    institution_id: str
    academic_year_id: str
    standard_id: str
    name: str
    stream: Optional[str] = None
    is_active: bool


class TeacherAssignmentCreate(BaseModel):
    teacher_id: str
    section_id: str
    subject_id: str
    assignment_role: Literal["PRIMARY", "CO_TEACHER"] = "PRIMARY"


class TeacherAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    institution_id: str
    teacher_id: str
    section_id: str
    subject_id: str
    assignment_role: str
    is_active: bool


class StudentEnrollmentCreate(BaseModel):
    student_id: str
    section_id: str
    roll_number: Optional[str] = Field(default=None, max_length=40)
    transfer_from_section_id: Optional[str] = None


class StudentEnrollmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    institution_id: str
    student_id: str
    section_id: str
    roll_number: Optional[str] = None
    status: str
    enrolled_at: datetime
    ended_at: Optional[datetime] = None


class RosterEntryResponse(BaseModel):
    enrollment_id: str
    student_id: str
    roll_number: Optional[str] = None
    status: str
    enrolled_at: datetime
