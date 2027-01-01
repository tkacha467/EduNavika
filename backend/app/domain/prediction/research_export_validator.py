"""Narrowly scoped longitudinal research-readiness validators and pseudonymized export bridge."""

from __future__ import annotations

import hmac
import hashlib
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from backend.app.domain.prediction.horizon_research_contract import PredictionContractType
from backend.app.domain.prediction.prospective_validation import (
    EligibilitySummary,
    FeatureIntegrityResult,
    audit_prospective_feature_integrity,
    evaluate_dataset_eligibility,
)

PII_FORBIDDEN_EXPORT_KEYS = frozenset(
    {
        "student_id",
        "user_id",
        "email",
        "full_name",
        "name",
        "phone",
        "address",
        "dob",
        "guardian_name",
    }
)

EXPORT_ALLOWLIST_KEYS = frozenset(
    {
        "learner_research_id",
        "topic_id",
        "split",
        "prediction_timestamp",
        "assessment_timestamp",
        "feature_timestamps",
        "prior_skill_attempts",
        "prior_skill_correct",
        "prior_skill_accuracy",
        "prior_mean_response_time_ms",
        "prior_rt_is_missing",
        "elapsed_hours_since_last_skill",
        "log1p_elapsed_hours_since_last_skill",
        "consented",
        "is_synthetic",
        "has_baseline_mastery",
        "horizon_hours",
        "censoring_status",
        "intervening_practice_count",
        "y_true",
    }
)

PROSPECTIVE_EXPORT_FEATURE_NAMES: tuple[str, ...] = (
    "prior_skill_attempts",
    "prior_skill_correct",
    "prior_skill_accuracy",
    "prior_mean_response_time_ms",
    "prior_rt_is_missing",
    "elapsed_hours_since_last_skill",
    "log1p_elapsed_hours_since_last_skill",
)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def pseudonymize_student_id(student_id: str, hmac_secret: str) -> str:
    if not hmac_secret or len(hmac_secret) < 16 or hmac_secret == "edunavika_research_v1":
        raise ValueError("A non-default HMAC secret of at least 16 characters is required")
    digest = hmac.new(
        hmac_secret.encode("utf-8"),
        student_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest[:24]


def contains_nested_pii(payload: Any) -> bool:
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            if str(key).lower() in PII_FORBIDDEN_EXPORT_KEYS:
                return True
            if contains_nested_pii(value):
                return True
    elif isinstance(payload, (list, tuple)):
        for item in payload:
            if contains_nested_pii(item):
                return True
    elif isinstance(payload, str):
        lowered = payload.lower()
        if "@" in lowered and "." in lowered:
            return True
    return False


def validate_export_row_allowlist(row: Mapping[str, Any]) -> None:
    unexpected = set(row.keys()) - EXPORT_ALLOWLIST_KEYS
    if unexpected:
        raise ValueError(f"Unexpected export keys outside allowlist: {sorted(unexpected)}")
    if contains_nested_pii(row):
        raise ValueError("Nested PII detected in research export row")


@dataclass(frozen=True)
class ConsentEvaluation:
    eligible: bool
    reason_codes: tuple[str, ...]


def validate_consent_and_minor_safeguards(
    governance: Mapping[str, Any],
    reference_time_utc: datetime,
) -> ConsentEvaluation:
    ref_utc = _to_utc(reference_time_utc)
    reasons: list[str] = []

    if governance.get("is_synthetic", False):
        reasons.append("SYNTHETIC_RECORD_EXCLUDED")
    if governance.get("consent_status") != "CONSENTED":
        reasons.append("MISSING_OR_REVOKED_CONSENT")
    if governance.get("withdrawn_at") is not None:
        reasons.append("CONSENT_WITHDRAWN")
    if not governance.get("consent_version"):
        reasons.append("MISSING_CONSENT_VERSION")
    if not governance.get("institutional_approval_ref"):
        reasons.append("MISSING_INSTITUTIONAL_APPROVAL_REF")
    if not governance.get("institutional_approval_verified", False):
        reasons.append("INSTITUTIONAL_APPROVAL_UNVERIFIED")

    consent_exp = governance.get("consent_expires_at")
    if consent_exp is None:
        reasons.append("MISSING_CONSENT_EXPIRY")
    elif _to_utc(consent_exp) <= ref_utc:
        reasons.append("CONSENT_EXPIRED")

    approval_exp = governance.get("approval_expires_at")
    if approval_exp is None:
        reasons.append("MISSING_APPROVAL_EXPIRY")
    elif _to_utc(approval_exp) <= ref_utc:
        reasons.append("APPROVAL_EXPIRED")

    if governance.get("is_minor", True):
        if governance.get("guardian_authorization_status") != "AUTHORIZED":
            reasons.append("GUARDIAN_AUTHORIZATION_REQUIRED")
        if governance.get("minor_assent_status") != "ASSENTED":
            reasons.append("MINOR_ASSENT_REQUIRED")

    return ConsentEvaluation(eligible=len(reasons) == 0, reason_codes=tuple(reasons))


@dataclass(frozen=True)
class EventSequenceAudit:
    clean_events: tuple[dict[str, Any], ...]
    duplicate_count: int
    temporal_anomaly_count: int
    invalid_outcome_count: int


def validate_and_deduplicate_event_sequence(
    events: Sequence[Mapping[str, Any]],
    reference_time_utc: datetime,
) -> EventSequenceAudit:
    ref_utc = _to_utc(reference_time_utc)
    seen_keys: set[str] = set()
    clean: list[dict[str, Any]] = []
    duplicate_count = 0
    temporal_anomaly_count = 0
    invalid_outcome_count = 0

    for event in events:
        idem = event.get("idempotency_key")
        ts = event.get("timestamp")
        if ts is None:
            temporal_anomaly_count += 1
            continue
        ts_utc = _to_utc(ts)
        if ts_utc > ref_utc:
            temporal_anomaly_count += 1
            continue

        dedup_key = (
            f"idem:{idem}"
            if idem
            else (
                f"fallback:{event.get('student_id')}:{event.get('topic_id')}:"
                f"{event.get('event_type')}:{ts_utc.isoformat()}:{event.get('attempt_id')}"
            )
        )
        if dedup_key in seen_keys:
            duplicate_count += 1
            continue
        seen_keys.add(dedup_key)

        rt_ms = event.get("response_time_ms")
        if rt_ms is not None and float(rt_ms) < 0:
            invalid_outcome_count += 1
            continue

        correctness = event.get("correctness")
        if correctness is not None and not isinstance(correctness, bool):
            invalid_outcome_count += 1
            continue

        normalized = dict(event)
        normalized["timestamp"] = ts_utc
        clean.append(normalized)

    clean.sort(key=lambda item: (item["timestamp"], str(item.get("attempt_id", ""))))
    return EventSequenceAudit(
        clean_events=tuple(clean),
        duplicate_count=duplicate_count,
        temporal_anomaly_count=temporal_anomaly_count,
        invalid_outcome_count=invalid_outcome_count,
    )


@dataclass(frozen=True)
class ResearchExportBundle:
    exported_rows: tuple[dict[str, Any], ...]
    excluded_episodes: tuple[dict[str, Any], ...]
    event_audit: EventSequenceAudit
    feature_integrity: FeatureIntegrityResult
    eligibility_summary: EligibilitySummary


def export_pseudonymized_prospective_records(
    episodes: Sequence[Mapping[str, Any]],
    governance_by_student: Mapping[str, Mapping[str, Any]],
    events: Sequence[Mapping[str, Any]],
    reference_time_utc: datetime,
    hmac_secret: str | None = None,
    min_required_observations: int = 200,
) -> ResearchExportBundle:
    event_audit = validate_and_deduplicate_event_sequence(events, reference_time_utc)

    events_by_student_topic: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for ev in event_audit.clean_events:
        key = (str(ev.get("student_id", "")), str(ev.get("topic_id", "")))
        events_by_student_topic.setdefault(key, []).append(ev)

    exported: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []

    for ep in episodes:
        student_id = str(ep.get("student_id", ""))
        topic_id = str(ep.get("topic_id", ""))
        pred_ts_raw = ep.get("prediction_timestamp")
        assess_ts_raw = ep.get("assessment_timestamp")
        gov = governance_by_student.get(student_id, {})

        consent_eval = validate_consent_and_minor_safeguards(gov, reference_time_utc)
        if not consent_eval.eligible:
            excluded.append(
                {
                    "topic_id": topic_id,
                    "reason_codes": list(consent_eval.reason_codes),
                }
            )
            continue

        if pred_ts_raw is None:
            excluded.append({"topic_id": topic_id, "reason_codes": ["MISSING_PREDICTION_TIMESTAMP"]})
            continue
        pred_ts = _to_utc(pred_ts_raw)
        assess_ts = _to_utc(assess_ts_raw) if assess_ts_raw is not None else None

        if assess_ts is not None and pred_ts > assess_ts:
            excluded.append({"topic_id": topic_id, "reason_codes": ["TEMPORAL_CUTOFF_INVERSION"]})
            continue

        raw_pid = gov.get("pseudonym_id")
        if raw_pid:
            pseudonym_id = str(raw_pid)
        elif hmac_secret:
            pseudonym_id = pseudonymize_student_id(student_id, hmac_secret=hmac_secret)
        else:
            excluded.append({"topic_id": topic_id, "reason_codes": ["MISSING_PSEUDONYM_OR_HMAC_SECRET"]})
            continue

        history = [
            ev
            for ev in events_by_student_topic.get((student_id, topic_id), [])
            if ev["timestamp"] <= pred_ts and ev.get("correctness") is not None
        ]
        attempts = len(history)
        correct = sum(1 for ev in history if ev["correctness"] is True)
        rts = [float(ev["response_time_ms"]) for ev in history if ev.get("response_time_ms") is not None]

        intervening_count = 0
        if assess_ts is not None:
            intervening_count = sum(
                1
                for ev in events_by_student_topic.get((student_id, topic_id), [])
                if pred_ts < ev["timestamp"] < assess_ts
            )

        censoring = str(ep.get("censoring_status", "OBSERVED"))
        horizon_hours = float(ep.get("horizon_hours", 0.0))

        row = {
            "learner_research_id": pseudonym_id,
            "topic_id": topic_id,
            "split": str(ep.get("split", "test")),
            "prediction_timestamp": pred_ts,
            "assessment_timestamp": assess_ts,
            "feature_timestamps": (
                {"last_event": history[-1]["timestamp"]} if history else {}
            ),
            "prior_skill_attempts": attempts,
            "prior_skill_correct": correct,
            "prior_skill_accuracy": (correct / attempts) if attempts > 0 else 0.0,
            "prior_mean_response_time_ms": (sum(rts) / len(rts)) if rts else 0.0,
            "prior_rt_is_missing": len(rts) == 0,
            "elapsed_hours_since_last_skill": horizon_hours,
            "log1p_elapsed_hours_since_last_skill": 0.0 if horizon_hours <= 0 else math.log1p(horizon_hours),
            "consented": True,
            "is_synthetic": False,
            "has_baseline_mastery": bool(ep.get("has_baseline_mastery", False)),
            "horizon_hours": horizon_hours,
            "censoring_status": censoring,
            "intervening_practice_count": intervening_count,
            "y_true": ep.get("y_true"),
        }
        validate_export_row_allowlist(row)
        exported.append(row)

    integrity = audit_prospective_feature_integrity(
        feature_names=PROSPECTIVE_EXPORT_FEATURE_NAMES,
        records=exported,
        contract_type=PredictionContractType.PROSPECTIVE_HORIZON,
        enforce_temporal_split=True,
    )
    eligibility = evaluate_dataset_eligibility(
        exported,
        min_required_observations=min_required_observations,
    )

    return ResearchExportBundle(
        exported_rows=tuple(exported),
        excluded_episodes=tuple(excluded),
        event_audit=event_audit,
        feature_integrity=integrity,
        eligibility_summary=eligibility,
    )
