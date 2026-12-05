"""Pydantic v2 request and response contracts for Longitudinal Assessment APIs (Phase E.3)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CycleCreateRequest(BaseModel):
    student_id: Optional[str] = Field(
        default=None,
        description="StudentProfile ID; defaults to the authenticated user's profile when omitted.",
    )
    topic_id: str = Field(..., min_length=1, max_length=64)
    protocol_version: Optional[str] = Field(default=None, max_length=50)
    selection_mode: Optional[str] = Field(
        default=None,
        pattern="^(STRICT_RESEARCH|LEARNING_PRACTICE)$",
        description="Explicitly choose STRICT_RESEARCH or LEARNING_PRACTICE when protocol_version is omitted.",
    )
    resume_if_exists: bool = Field(
        default=True,
        description="When True, returns an existing active cycle for (student_id, topic_id); when False, rejects duplicates with 409.",
    )


class CycleRoundStartRequest(BaseModel):
    question_ids: Optional[List[str]] = Field(
        default=None,
        description="Optional explicit question IDs (validated by server); when omitted, server selector chooses items.",
    )


class RoundSaveItemRequest(BaseModel):
    question_id: str = Field(..., min_length=1, max_length=64)
    selected_option: str = Field(..., pattern="^[A-Da-d]$")
    response_time_ms: Optional[int] = Field(default=None, ge=0, le=3600000)


class RoundSubmitItemPayload(BaseModel):
    question_id: str = Field(..., min_length=1, max_length=64)
    selected_option: str = Field(..., pattern="^[A-Da-d]$")
    response_time_ms: Optional[int] = Field(default=None, ge=0, le=3600000)


class RoundSubmitRequest(BaseModel):
    responses: List[RoundSubmitItemPayload] = Field(default_factory=list)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class CompleteR2Request(BaseModel):
    active_practice_duration_seconds: Optional[int] = Field(default=None, ge=0, le=86400)


class WithdrawCycleRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=255)


class RoundSummaryResponse(BaseModel):
    round_record_id: str
    round_number: int
    round_type: str
    lifecycle_state: str
    observation_validity: str
    outcome_available: bool
    eligibility_reason_code: Optional[str] = None
    scheduled_delay_hours: Optional[float] = None
    actual_delay_hours: Optional[float] = None
    available_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    expected_item_count: int
    observed_item_count: int
    correct_count: int
    normalized_score: Optional[float] = None
    intervening_practice_count: int
    intervening_revision_count: int
    r4_retrieval_occurred: Optional[bool] = None


class CycleResponse(BaseModel):
    cycle_id: str
    student_id: str
    topic_id: str
    protocol_id: str
    lifecycle_state: str
    current_round: int
    started_at: Optional[datetime] = None
    r3_prediction_cutoff_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    withdrawn_at: Optional[datetime] = None
    research_eligible: Optional[bool] = None
    research_eligibility_reason: Optional[str] = None
    rounds: List[RoundSummaryResponse] = Field(default_factory=list)


class CycleReadinessResponse(BaseModel):
    cycle_id: str
    lifecycle_state: str
    current_round: int
    server_utc: datetime
    available_rounds: List[int]
    next_round_number: Optional[int] = None
    next_available_at: Optional[datetime] = None
    rounds: List[RoundSummaryResponse]


class LearnerSafeItemResponse(BaseModel):
    assignment_id: str
    question_id: str
    item_order: int
    prior_exposure_count: int
    selected_option: Optional[str] = None
    is_locked: bool
    content: Dict[str, Any]


class RoundStartResponse(BaseModel):
    cycle_id: str
    round_record_id: str
    round_number: int
    round_type: str
    lifecycle_state: str
    started_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    items: List[LearnerSafeItemResponse] = Field(default_factory=list)


class RoundSaveResponse(BaseModel):
    round_record_id: str
    question_id: str
    selected_option: str
    answered_at: Optional[datetime] = None
    is_locked: bool


class ScheduleItemResponse(BaseModel):
    cycle_id: str
    topic_id: str
    round_number: int
    round_type: str
    lifecycle_state: str
    available_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    scheduled_delay_hours: Optional[float] = None


class StudentScheduleResponse(BaseModel):
    student_id: str
    server_utc: datetime
    upcoming_rounds: List[ScheduleItemResponse] = Field(default_factory=list)


class CycleListResponse(BaseModel):
    student_id: str
    server_utc: datetime
    cycles: List[CycleResponse] = Field(default_factory=list)


class LongitudinalTopicReadinessItem(BaseModel):
    topic_id: str
    topic_title: str
    chapter_title: str
    subject_name: str
    grade_number: int
    eligible_question_count: int
    unseen_question_count: int
    required_strict_items: int
    strict_research_eligible: bool
    strict_research_reason: str
    learning_practice_eligible: bool
    active_cycle_id: Optional[str] = None


class LongitudinalTopicsResponse(BaseModel):
    student_id: str
    protocol_version: str
    topics: List[LongitudinalTopicReadinessItem] = Field(default_factory=list)
