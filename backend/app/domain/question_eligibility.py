"""
Stage 1.7.20: Centralized Question Eligibility & Quarantine Policy.

Enforces explicit, explainable, fail-closed gates across five distinct purposes:
  - INTERNAL_RESEARCH
  - REVIEWER_INSPECTION
  - STUDENT_PRACTICE
  - SCORED_EXAM
  - PUBLIC_REDISTRIBUTION

Crucially, `PENDING_LEGAL_REVIEW` NEVER grants student/scored/public eligibility
even if a legacy row has `publish_permission='APPROVED'` or `verification_status='VERIFIED'`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, List, Mapping


class QuestionPurpose(str, Enum):
    INTERNAL_RESEARCH = "INTERNAL_RESEARCH"
    REVIEWER_INSPECTION = "REVIEWER_INSPECTION"
    STUDENT_PRACTICE = "STUDENT_PRACTICE"
    SCORED_EXAM = "SCORED_EXAM"
    PUBLIC_REDISTRIBUTION = "PUBLIC_REDISTRIBUTION"


SUPPORTED_QUESTION_TYPES = frozenset({"SCQ", "MCQ", "MULTIPLE_CORRECT", "NUMERICAL", "MATCHING"})
APPROVED_RIGHTS_STATUSES = frozenset({"RIGHTS_CLEARED", "PUBLIC_DOMAIN", "LICENSED_FOR_USE", "ORIGINAL_AUTHORED"})


@dataclass(frozen=True)
class EligibilityDecision:
    eligible: bool
    purpose: QuestionPurpose
    reason_codes: List[str] = field(default_factory=list)


def evaluate_question_eligibility(
    record: Mapping[str, Any],
    purpose: QuestionPurpose,
    *,
    reviewer_authorized: bool = False,
) -> EligibilityDecision:
    """Evaluate a question record against strict fail-closed purpose gates."""
    reasons: List[str] = []

    q_type = str(record.get("question_type") or "").upper()
    if q_type not in SUPPORTED_QUESTION_TYPES:
        reasons.append("UNSUPPORTED_QUESTION_TYPE")

    quarantine_status = str(record.get("quarantine_status") or "UNKNOWN").upper()
    is_quarantined = quarantine_status not in ("CLEAN", "NONE", "")
    ans_verified = str(record.get("answer_verification_status") or "").upper() == "VERIFIED"
    rights_status = str(record.get("rights_status") or "UNVERIFIED").upper()
    publish_perm = str(record.get("publish_permission") or "").upper()
    has_topic = bool(record.get("topic_id"))
    has_scoring_policy = bool(record.get("scoring_policy_version"))
    has_provenance = bool(record.get("exam_paper_id") or record.get("source_reference"))

    if purpose == QuestionPurpose.REVIEWER_INSPECTION:
        if not reviewer_authorized:
            return EligibilityDecision(False, purpose, ["REVIEWER_AUTH_REQUIRED"])
        return EligibilityDecision(True, purpose, ["AUTHORIZED_REVIEWER_ACCESS"])

    if purpose == QuestionPurpose.INTERNAL_RESEARCH:
        if not has_provenance:
            reasons.append("MISSING_SOURCE_PROVENANCE")
        return EligibilityDecision(len(reasons) == 0, purpose, reasons or ["ALLOWED_INTERNAL_RESEARCH"])

    # Student-facing / scored / public purposes MUST fail closed on quarantine, rights, and verification.
    if is_quarantined:
        reasons.append(f"QUARANTINED:{quarantine_status}")
    if not has_provenance:
        reasons.append("MISSING_SOURCE_PROVENANCE")
    if not ans_verified:
        reasons.append("UNVERIFIED_ANSWER_KEY")
    if not has_topic:
        reasons.append("MISSING_CURRICULUM_MAPPING")
    if rights_status not in APPROVED_RIGHTS_STATUSES:
        reasons.append(f"PENDING_RIGHTS_REVIEW:{rights_status}")

    if purpose == QuestionPurpose.SCORED_EXAM and not has_scoring_policy:
        reasons.append("MISSING_MARKING_POLICY")

    if purpose == QuestionPurpose.PUBLIC_REDISTRIBUTION and publish_perm != "APPROVED":
        reasons.append("PUBLISH_PERMISSION_NOT_APPROVED")

    return EligibilityDecision(len(reasons) == 0, purpose, reasons or [f"ELIGIBLE:{purpose.value}"])


def filter_eligible_questions(
    records: List[Mapping[str, Any]],
    purpose: QuestionPurpose,
    *,
    reviewer_authorized: bool = False,
) -> List[Mapping[str, Any]]:
    """Return only records satisfying `evaluate_question_eligibility(rec, purpose)`."""
    return [
        rec
        for rec in records
        if evaluate_question_eligibility(rec, purpose, reviewer_authorized=reviewer_authorized).eligible
    ]
