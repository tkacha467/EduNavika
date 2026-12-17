"""Pydantic response schemas for Sprint 7C Teacher Intelligence APIs."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TeacherCohortItem(BaseModel):
    institution_id: str
    institution_name: str
    academic_year_id: str
    academic_year_label: str
    section_id: str
    section_name: str
    grade_number: int
    subject_id: str
    subject_name: str
    assignment_role: str
    active_enrolled_students: int


class ConceptPerformanceSummary(BaseModel):
    topic_id: str
    topic_title: str
    chapter_id: str
    attempted_count: int
    correct_count: int
    observed_accuracy_pct: Optional[float]
    evidence_status: str


class MisconceptionSummary(BaseModel):
    question_id: str
    topic_id: str
    topic_title: str
    incorrect_count: int
    affected_students: int


class RevisionSummary(BaseModel):
    due_count: int
    completed_count: int


class EpistemicContract(BaseModel):
    observed_evidence_note: str
    deterministic_indicators_note: str
    scientific_ml_predictions: Dict[str, Any]


class SectionAnalyticsResponse(BaseModel):
    institution_id: str
    section_id: str
    subject_id: str
    reporting_period_start: date
    reporting_period_end: date
    total_active_enrolled: int
    assessed_students: int
    unassessed_students: int
    total_attempts: int
    observed_accuracy_pct: Optional[float]
    assessment_participation_pct: Optional[float]
    evidence_sufficiency: str
    unresolved_mistake_count: int
    concept_performance: List[ConceptPerformanceSummary]
    common_misconceptions: List[MisconceptionSummary]
    revision_summary: RevisionSummary
    intervention_recommendations: List[Dict[str, Any]]
    epistemic_contract: EpistemicContract


class SectionStudentSummary(BaseModel):
    student_id: str
    roll_number: Optional[str] = None
    assessed: bool
    attempt_count: int
    observed_accuracy_pct: Optional[float]
    unresolved_mistakes: int
    due_revisions: int
    evidence_sufficiency: str


class SectionStudentsPageResponse(BaseModel):
    institution_id: str
    section_id: str
    subject_id: str
    total_count: int
    limit: int
    offset: int
    students: List[SectionStudentSummary]


class StudentIntelligenceResponse(BaseModel):
    institution_id: str
    section_id: str
    subject_id: str
    student_id: str
    roll_number: Optional[str] = None
    enrolled_at: datetime
    reporting_period_start: date
    reporting_period_end: date
    observed_evidence: Dict[str, Any]
    deterministic_indicators: Dict[str, Any]
    scientific_ml_predictions: Dict[str, Any]


class TeacherInterventionCreateRequest(BaseModel):
    institution_id: str
    section_id: str
    subject_id: str
    intervention_kind: str = Field(..., description="TARGETED_PRACTICE | MISTAKE_REMEDIATION | REVISION_ASSIGNMENT | CHAPTER_ASSESSMENT")
    assignment_scope: str = Field("INDIVIDUAL", description="INDIVIDUAL | CLASSROOM")
    student_id: Optional[str] = None
    topic_id: Optional[str] = None
    chapter_id: Optional[str] = None
    reason: str = Field(..., min_length=3, max_length=1000)
    due_at: Optional[datetime] = None
    supporting_evidence: Optional[Dict[str, Any]] = None
    note: Optional[str] = None


class TeacherInterventionItem(BaseModel):
    id: str
    teacher_id: str
    student_id: str
    roll_number: Optional[str] = None
    institution_id: Optional[str] = None
    academic_year_id: Optional[str] = None
    section_id: Optional[str] = None
    subject_id: Optional[str] = None
    chapter_id: Optional[str] = None
    chapter_title: Optional[str] = None
    topic_id: str
    topic_title: Optional[str] = None
    assignment_scope: str
    classroom_batch_id: Optional[str] = None
    intervention_kind: str
    status: str
    stored_status: str
    reason: Optional[str] = None
    supporting_evidence: Optional[Dict[str, Any]] = None
    completion_evidence: Optional[Dict[str, Any]] = None
    revision_plan_id: Optional[str] = None
    due_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    cancelled_at: Optional[str] = None
    created_at: Optional[str] = None
    research_consent_required: bool = False
    source: Optional[str] = None


class TeacherInterventionCreateResponse(BaseModel):
    created_count: int
    skipped_duplicates: int
    classroom_batch_id: Optional[str] = None
    interventions: List[TeacherInterventionItem]


class TeacherInterventionListResponse(BaseModel):
    summary: Dict[str, int]
    interventions: List[TeacherInterventionItem]
