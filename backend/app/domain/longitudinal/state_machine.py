"""
Pure Domain State Machine & Scientific Validity Rules (Phase E.2).

Zero database or FastAPI dependencies: all eligibility, timing, and
observation-validity checks are deterministic and clock-injectable.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import json
from typing import Any, Dict, Optional, Tuple


class CycleLifecycleState(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    AWAITING_DELAYED_ASSESSMENT = "AWAITING_DELAYED_ASSESSMENT"
    COMPLETED = "COMPLETED"
    EXPIRED = "EXPIRED"
    WITHDRAWN = "WITHDRAWN"


class RoundType(str, Enum):
    R1_DIAGNOSTIC = "R1_DIAGNOSTIC"
    R2_PRACTICE = "R2_PRACTICE"
    R3_IMMEDIATE = "R3_IMMEDIATE"
    R4_DELAYED = "R4_DELAYED"
    R5_CONSOLIDATION = "R5_CONSOLIDATION"


ROUND_TYPE_BY_NUMBER: Dict[int, RoundType] = {
    1: RoundType.R1_DIAGNOSTIC,
    2: RoundType.R2_PRACTICE,
    3: RoundType.R3_IMMEDIATE,
    4: RoundType.R4_DELAYED,
    5: RoundType.R5_CONSOLIDATION,
}


class RoundLifecycleState(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    AVAILABLE = "AVAILABLE"
    IN_PROGRESS = "IN_PROGRESS"
    INTERRUPTED = "INTERRUPTED"
    COMPLETED = "COMPLETED"
    EXPIRED = "EXPIRED"


class ObservationValidity(str, Enum):
    PENDING = "PENDING"
    VALID = "VALID"
    INVALID_TIMING = "INVALID_TIMING"
    INVALID_CONTAMINATED = "INVALID_CONTAMINATED"
    INVALID_INCOMPLETE = "INVALID_INCOMPLETE"
    CENSORED_MISSING = "CENSORED_MISSING"
    TREATED_INTERVENTION = "TREATED_INTERVENTION"


class InterventionType(str, Enum):
    GUIDED_PRACTICE = "GUIDED_PRACTICE"
    INDEPENDENT_PRACTICE = "INDEPENDENT_PRACTICE"
    REVISION_ACTIVITY = "REVISION_ACTIVITY"
    ASSESSMENT_RETRIEVAL = "ASSESSMENT_RETRIEVAL"
    ASSESSMENT_FEEDBACK = "ASSESSMENT_FEEDBACK"
    EXPLANATION_EXPOSURE = "EXPLANATION_EXPOSURE"
    OTHER_TOPIC_ACTIVITY = "OTHER_TOPIC_ACTIVITY"


class ConsentStatus(str, Enum):
    NOT_ASKED = "NOT_ASKED"
    CONSENTED = "CONSENTED"
    DECLINED = "DECLINED"
    WITHDRAWN = "WITHDRAWN"


class GuardianAuthorizationStatus(str, Enum):
    NOT_REQUIRED_OR_PENDING = "NOT_REQUIRED_OR_PENDING"
    VERIFIED = "VERIFIED"
    NOT_VERIFIED = "NOT_VERIFIED"
    REVOKED = "REVOKED"


SUPPORTED_SELECTION_POLICIES = frozenset(
    {"STRICT_RESEARCH", "LEARNING_PRACTICE", "DISJOINT_UNSEEN_FIRST", "ALLOW_TRACKED_FALLBACK"}
)
SUPPORTED_SCORING_POLICIES = frozenset({"NORMALIZED_BINARY_NO_NEGATIVE"})

TERMINAL_CYCLE_STATES = frozenset(
    {
        CycleLifecycleState.COMPLETED.value,
        CycleLifecycleState.EXPIRED.value,
        CycleLifecycleState.WITHDRAWN.value,
    }
)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize a naive or offset-aware datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_protocol_digest(params: Dict[str, Any]) -> str:
    """Return a deterministic SHA-256 digest of immutable protocol parameters."""
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_protocol_config(
    *,
    r1_item_count: int,
    r3_item_count: int,
    r4_item_count: int,
    r5_item_count: int,
    r2_min_practice_attempts: int,
    r3_mastery_threshold: float,
    r4_min_delay_hours: int,
    r4_target_delay_hours: int,
    r4_max_delay_hours: int,
    r5_min_delay_hours: int,
    r5_target_delay_hours: int,
    r5_max_delay_hours: int,
    question_selection_policy: str,
    scoring_policy: str,
) -> None:
    """Validate protocol scientific and scheduling invariants."""
    for label, count in (
        ("r1_item_count", r1_item_count),
        ("r3_item_count", r3_item_count),
        ("r4_item_count", r4_item_count),
        ("r5_item_count", r5_item_count),
    ):
        if count <= 0:
            raise ValueError(f"{label} must be positive.")

    if r2_min_practice_attempts < 1:
        raise ValueError("r2_min_practice_attempts must be >= 1.")

    if not (0.0 <= r3_mastery_threshold <= 1.0):
        raise ValueError("r3_mastery_threshold must be between 0.0 and 1.0.")

    if not (0 < r4_min_delay_hours <= r4_target_delay_hours <= r4_max_delay_hours):
        raise ValueError("R4 delay hours must satisfy 0 < min <= target <= max.")

    if not (0 < r5_min_delay_hours <= r5_target_delay_hours <= r5_max_delay_hours):
        raise ValueError("R5 delay hours must satisfy 0 < min <= target <= max.")

    if r4_max_delay_hours > r5_min_delay_hours:
        raise ValueError("R4 maximum delay window must not overlap R5 minimum delay window.")

    if question_selection_policy not in SUPPORTED_SELECTION_POLICIES:
        raise ValueError(f"Unsupported question_selection_policy: {question_selection_policy}")

    if scoring_policy not in SUPPORTED_SCORING_POLICIES:
        raise ValueError(f"Unsupported scoring_policy: {scoring_policy}")


def build_question_snapshot(mcq: Any) -> Tuple[str, Dict[str, Any]]:
    """
    Create an immutable content snapshot and SHA-256 version digest for an MCQQuestion.

    Preserves stem, options, difficulty metadata, and correct_option so historical
    grading remains reproducible even if the live bank item is later edited.
    """
    correct_val = mcq.correct_option.value if hasattr(mcq.correct_option, "value") else str(mcq.correct_option)
    diff_val = mcq.difficulty.value if hasattr(mcq.difficulty, "value") else str(mcq.difficulty)
    snapshot = {
        "question_id": str(mcq.id),
        "topic_id": str(mcq.topic_id),
        "question_text": mcq.question_text,
        "option_a": mcq.option_a,
        "option_b": mcq.option_b,
        "option_c": mcq.option_c,
        "option_d": mcq.option_d,
        "correct_option": correct_val,
        "difficulty_metadata": diff_val,
        "source_content_id": str(mcq.source_content_id) if mcq.source_content_id else None,
        "generation_model": mcq.generation_model,
        "generation_version": mcq.generation_version,
    }
    version_digest = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return version_digest, snapshot


def strip_answer_key(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Return a learner-safe item representation without correct_option."""
    return {k: v for k, v in snapshot.items() if k != "correct_option"}


def compute_r4_r5_windows(
    r3_submitted_at: datetime,
    *,
    r4_min_delay_hours: int,
    r4_max_delay_hours: int,
    r5_min_delay_hours: int,
    r5_max_delay_hours: int,
) -> Dict[str, datetime]:
    """Compute server-authoritative UTC availability and expiration windows from R3 cutoff."""
    anchor = ensure_utc(r3_submitted_at)
    return {
        "r4_available_at": anchor + timedelta(hours=r4_min_delay_hours),
        "r4_expires_at": anchor + timedelta(hours=r4_max_delay_hours),
        "r5_available_at": anchor + timedelta(hours=r5_min_delay_hours),
        "r5_expires_at": anchor + timedelta(hours=r5_max_delay_hours),
    }


def can_start_round(
    *,
    round_number: int,
    round_state: str,
    prior_round_state: Optional[str],
    available_at: Optional[datetime],
    expires_at: Optional[datetime],
    now_utc: datetime,
) -> Tuple[bool, str]:
    """
    Evaluate whether a round can transition to IN_PROGRESS at server UTC now_utc.

    Policy for missed R4: R5 remains eligible when R4 is either COMPLETED or EXPIRED.
    Time window is inclusive: available_at <= now_utc <= expires_at.
    """
    now = ensure_utc(now_utc)
    if round_state == RoundLifecycleState.COMPLETED.value:
        return False, "ROUND_ALREADY_COMPLETED"
    if round_state == RoundLifecycleState.EXPIRED.value:
        return False, "ROUND_EXPIRED"

    if round_number in (2, 3, 4) and prior_round_state != RoundLifecycleState.COMPLETED.value:
        return False, "PRIOR_ROUND_NOT_COMPLETED"
    if round_number == 5 and prior_round_state not in (
        RoundLifecycleState.COMPLETED.value,
        RoundLifecycleState.EXPIRED.value,
    ):
        return False, "PRIOR_ROUND_NOT_RESOLVED"

    if available_at is not None and now < ensure_utc(available_at):
        return False, "ROUND_WINDOW_NOT_OPEN"
    if expires_at is not None and now > ensure_utc(expires_at):
        return False, "ROUND_WINDOW_EXPIRED"

    if round_state not in (
        RoundLifecycleState.NOT_STARTED.value,
        RoundLifecycleState.AVAILABLE.value,
        RoundLifecycleState.IN_PROGRESS.value,
        RoundLifecycleState.INTERRUPTED.value,
    ):
        return False, f"INVALID_ROUND_STATE_{round_state}"

    return True, "ELIGIBLE"


def evaluate_r2_completion(
    *,
    practice_attempts: int,
    min_practice_attempts: int,
    has_completed_event: bool,
    require_completed_event: bool,
) -> Tuple[bool, str]:
    """Verify server-side R2 guided learning criteria before unlocking R3."""
    if practice_attempts < min_practice_attempts:
        return False, f"INSUFFICIENT_R2_PRACTICE_ATTEMPTS ({practice_attempts}/{min_practice_attempts})"
    if require_completed_event and not has_completed_event:
        return False, "MISSING_R2_PRACTICE_OR_LEARN_EVENT"
    return True, "R2_CRITERIA_MET"


def classify_round_validity(
    *,
    round_number: int,
    submitted_at: datetime,
    available_at: Optional[datetime],
    expires_at: Optional[datetime],
    expected_item_count: int,
    observed_item_count: int,
    intervening_practice_count: int,
    intervening_revision_count: int,
) -> Tuple[str, str]:
    """
    Classify research observation validity independently from lifecycle state.
    """
    sub = ensure_utc(submitted_at)
    if expected_item_count > 0 and observed_item_count < expected_item_count:
        return ObservationValidity.INVALID_INCOMPLETE.value, "INCOMPLETE_ITEM_RESPONSES"

    if available_at is not None and sub < ensure_utc(available_at):
        return ObservationValidity.INVALID_TIMING.value, "SUBMITTED_BEFORE_WINDOW"
    if expires_at is not None and sub > ensure_utc(expires_at):
        return ObservationValidity.INVALID_TIMING.value, "SUBMITTED_AFTER_WINDOW"

    if round_number in (4, 5) and (intervening_practice_count > 0 or intervening_revision_count > 0):
        return ObservationValidity.TREATED_INTERVENTION.value, "INTERVENING_PRACTICE_OR_REVISION_EXPOSURE"

    return ObservationValidity.VALID.value, "VALID_OBSERVATION"
