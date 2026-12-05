"""Pure domain contracts and state machine for longitudinal 5-round assessments."""

from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    CycleLifecycleState,
    GuardianAuthorizationStatus,
    InterventionType,
    ObservationValidity,
    RoundLifecycleState,
    RoundType,
    build_question_snapshot,
    can_start_round,
    classify_round_validity,
    compute_protocol_digest,
    compute_r4_r5_windows,
    ensure_utc,
    evaluate_r2_completion,
    strip_answer_key,
    validate_protocol_config,
)

__all__ = [
    "ConsentStatus",
    "CycleLifecycleState",
    "GuardianAuthorizationStatus",
    "InterventionType",
    "ObservationValidity",
    "RoundLifecycleState",
    "RoundType",
    "build_question_snapshot",
    "can_start_round",
    "classify_round_validity",
    "compute_protocol_digest",
    "compute_r4_r5_windows",
    "ensure_utc",
    "evaluate_r2_completion",
    "strip_answer_key",
    "validate_protocol_config",
]
