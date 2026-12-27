"""Versioned Examination Marking Policy Registry (EI-7B.2).

Declarative, auditable marking policies for JEE Main, JEE Advanced, and NEET UG (2015-2026).
- Every verified policy carries an explicit official_source_reference.
- Unverified, pending, or unresolved policies MUST fail closed (raise UnresolvedMarkingPolicyError)
  rather than falling back to guessed defaults during official scoring.
- Supports SCQ, MCQ_MULTIPLE/MCQ_MULTI partial credit, NUMERICAL tolerance & negative marking,
  MATCHING, optional section attempt caps, BONUS, DROPPED_FULL_MARKS, and DROPPED_EXCLUDED.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


class UnresolvedMarkingPolicyError(ValueError):
    """Raised when official scoring is attempted with an unverified or unknown marking policy."""


@dataclass(frozen=True)
class MarkingPolicy:
    policy_id: str
    exam_code: str
    year_from: int
    year_to: int
    question_types: Tuple[str, ...]
    scq_correct: float = 4.0
    scq_incorrect: float = -1.0
    unattempted: float = 0.0
    mcq_multi_full: float = 4.0
    mcq_multi_incorrect: float = -2.0
    mcq_multi_partial_credit: bool = False
    numerical_correct: float = 4.0
    numerical_incorrect: float = 0.0
    matching_correct: float = 3.0
    matching_incorrect: float = -1.0
    optional_section_max_attempts: Dict[str, int] = field(default_factory=dict)
    verified: bool = False
    official_source_reference: Optional[str] = None
    notes: str = ""

    def max_marks_for_type(self, question_type: str) -> float:
        qt = (question_type or "SCQ").strip().upper()
        if qt in ("MCQ_MULTI", "MCQ_MULTIPLE"):
            return self.mcq_multi_full
        if qt == "NUMERICAL":
            return self.numerical_correct
        if qt in ("MATCHING", "MATCH"):
            return self.matching_correct
        return self.scq_correct

    def to_snapshot(self) -> Dict[str, Any]:
        """Immutable snapshot metadata persisted inside submission_payload."""
        return {
            "policy_id": self.policy_id,
            "exam_code": self.exam_code,
            "year_range": f"{self.year_from}-{self.year_to}",
            "verified": self.verified,
            "official_source_reference": self.official_source_reference,
            "scq": [self.scq_correct, self.scq_incorrect, self.unattempted],
            "numerical": [self.numerical_correct, self.numerical_incorrect, self.unattempted],
            "matching": [self.matching_correct, self.matching_incorrect, self.unattempted],
            "mcq_multi_partial_credit": self.mcq_multi_partial_credit,
            "optional_section_max_attempts": dict(self.optional_section_max_attempts),
        }


MARKING_POLICY_REGISTRY: Dict[str, MarkingPolicy] = {
    # --- NEET UG ---
    "NEET_UG_2015_2020_V1": MarkingPolicy(
        policy_id="NEET_UG_2015_2020_V1",
        exam_code="NEET_UG",
        year_from=2015,
        year_to=2020,
        question_types=("SCQ",),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        verified=True,
        official_source_reference="CBSE/NTA NEET UG Official Information Bulletin (2015-2020)",
        notes="180 mandatory SCQ questions, 720 max marks.",
    ),
    "NTA_NEET_2021_V1": MarkingPolicy(
        policy_id="NTA_NEET_2021_V1",
        exam_code="NEET_UG",
        year_from=2021,
        year_to=2021,
        question_types=("SCQ",),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        optional_section_max_attempts={"SEC_B": 10},
        verified=True,
        official_source_reference="NTA NEET (UG) 2021 Official Information Bulletin",
        notes="200 questions total; Section A (35 mandatory) + Section B (attempt any 10 of 15) per subject.",
    ),
    "NEET_UG_2021_2024_V1": MarkingPolicy(
        policy_id="NEET_UG_2021_2024_V1",
        exam_code="NEET_UG",
        year_from=2021,
        year_to=2024,
        question_types=("SCQ",),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        optional_section_max_attempts={"SEC_B": 10},
        verified=True,
        official_source_reference="NTA NEET (UG) Official Information Bulletin (2021-2024)",
        notes="200 questions total; Section B capped at first 10 attempted per subject.",
    ),
    "NEET_UG_2025_2026_PENDING": MarkingPolicy(
        policy_id="NEET_UG_2025_2026_PENDING",
        exam_code="NEET_UG",
        year_from=2025,
        year_to=2026,
        question_types=("SCQ",),
        verified=False,
        official_source_reference=None,
        notes="Awaiting verified official NTA NEET UG 2025/2026 Information Bulletin binding.",
    ),
    "NEET_UG_2025_V1": MarkingPolicy(
        policy_id="NEET_UG_2025_V1",
        exam_code="NEET_UG",
        year_from=2025,
        year_to=2026,
        question_types=("SCQ",),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        unattempted=0.0,
        verified=True,
        official_source_reference="NTA/NMC NEET (UG) 2025 Official Information Bulletin (180 compulsory SCQs, Pen-and-Paper OMR)",
        notes="180 mandatory SCQs (45 Physics + 45 Chemistry + 90 Biology), 720 max marks, 180 min, offline Pen-and-Paper OMR.",
    ),
    # --- JEE MAIN ---
    "JEE_MAIN_2015_2019_V1": MarkingPolicy(
        policy_id="JEE_MAIN_2015_2019_V1",
        exam_code="JEE_MAIN",
        year_from=2015,
        year_to=2019,
        question_types=("SCQ",),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        verified=True,
        official_source_reference="CBSE/NTA JEE (Main) Official Information Bulletin (2015-2019)",
        notes="90 mandatory SCQ questions, 360 max marks.",
    ),
    "JEE_MAIN_2020_V1": MarkingPolicy(
        policy_id="JEE_MAIN_2020_V1",
        exam_code="JEE_MAIN",
        year_from=2020,
        year_to=2020,
        question_types=("SCQ", "NUMERICAL"),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        numerical_correct=4.0,
        numerical_incorrect=0.0,
        verified=True,
        official_source_reference="NTA JEE (Main) 2020 Official Information Bulletin",
        notes="75 questions; no negative marking for numerical value questions.",
    ),
    "JEE_MAIN_2021_V1": MarkingPolicy(
        policy_id="JEE_MAIN_2021_V1",
        exam_code="JEE_MAIN",
        year_from=2021,
        year_to=2021,
        question_types=("SCQ", "NUMERICAL"),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        numerical_correct=4.0,
        numerical_incorrect=0.0,
        optional_section_max_attempts={"SEC_B": 5},
        verified=True,
        official_source_reference="NTA JEE (Main) 2021 Official Information Bulletin",
        notes="90 questions (attempt 75); Section B numerical optional 5 of 10, no negative marking.",
    ),
    "JEE_MAIN_2022_2024_V1": MarkingPolicy(
        policy_id="JEE_MAIN_2022_2024_V1",
        exam_code="JEE_MAIN",
        year_from=2022,
        year_to=2024,
        question_types=("SCQ", "NUMERICAL"),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        numerical_correct=4.0,
        numerical_incorrect=-1.0,
        optional_section_max_attempts={"SEC_B": 5},
        verified=True,
        official_source_reference="NTA JEE (Main) Official Information Bulletin (2022-2024)",
        notes="90 questions (attempt 75); Section B numerical optional 5 of 10, -1 negative marking.",
    ),
    "JEE_MAIN_2025_V1": MarkingPolicy(
        policy_id="JEE_MAIN_2025_V1",
        exam_code="JEE_MAIN",
        year_from=2025,
        year_to=2025,
        question_types=("SCQ", "NUMERICAL"),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        numerical_correct=4.0,
        numerical_incorrect=-1.0,
        verified=True,
        official_source_reference="NTA JEE (Main) 2025 Official Information Bulletin",
        notes="75 mandatory questions (20 SCQ + 5 Numerical per subject), -1 negative marking on both.",
    ),
    "JEE_MAIN_2026_PENDING": MarkingPolicy(
        policy_id="JEE_MAIN_2026_PENDING",
        exam_code="JEE_MAIN",
        year_from=2026,
        year_to=2026,
        question_types=("SCQ", "NUMERICAL"),
        verified=False,
        official_source_reference=None,
        notes="Awaiting verified official NTA JEE (Main) 2026 Information Bulletin binding.",
    ),
    # --- JEE ADVANCED (Section-Specific — Must Bind From Official Paper Instructions) ---
    "JEE_ADV_SCQ_PLUS3_MINUS1_V1": MarkingPolicy(
        policy_id="JEE_ADV_SCQ_PLUS3_MINUS1_V1",
        exam_code="JEE_ADVANCED",
        year_from=2015,
        year_to=2025,
        question_types=("SCQ",),
        scq_correct=3.0,
        scq_incorrect=-1.0,
        verified=True,
        official_source_reference="IIT JAB JEE (Advanced) Official Paper Section Instructions (SCQ +3/-1)",
    ),
    "JEE_ADV_MCQ_MULTI_PARTIAL_V1": MarkingPolicy(
        policy_id="JEE_ADV_MCQ_MULTI_PARTIAL_V1",
        exam_code="JEE_ADVANCED",
        year_from=2016,
        year_to=2025,
        question_types=("MCQ_MULTI", "MCQ_MULTIPLE"),
        mcq_multi_full=4.0,
        mcq_multi_incorrect=-2.0,
        mcq_multi_partial_credit=True,
        verified=True,
        official_source_reference="IIT JAB JEE (Advanced) Official Paper Section Instructions (Partial +4/+3/+2/+1/0/-2)",
    ),
    "JEE_ADV_NUMERICAL_PLUS3_ZERO_V1": MarkingPolicy(
        policy_id="JEE_ADV_NUMERICAL_PLUS3_ZERO_V1",
        exam_code="JEE_ADVANCED",
        year_from=2015,
        year_to=2025,
        question_types=("NUMERICAL",),
        numerical_correct=3.0,
        numerical_incorrect=0.0,
        verified=True,
        official_source_reference="IIT JAB JEE (Advanced) Official Paper Section Instructions (Numerical +3/0)",
    ),
    "JEE_ADV_NUMERICAL_PLUS4_ZERO_V1": MarkingPolicy(
        policy_id="JEE_ADV_NUMERICAL_PLUS4_ZERO_V1",
        exam_code="JEE_ADVANCED",
        year_from=2015,
        year_to=2025,
        question_types=("NUMERICAL",),
        numerical_correct=4.0,
        numerical_incorrect=0.0,
        verified=True,
        official_source_reference="IIT JAB JEE (Advanced) Official Paper Section Instructions (Numerical +4/0)",
    ),
    "JEE_ADV_MATCHING_PLUS3_MINUS1_V1": MarkingPolicy(
        policy_id="JEE_ADV_MATCHING_PLUS3_MINUS1_V1",
        exam_code="JEE_ADVANCED",
        year_from=2015,
        year_to=2025,
        question_types=("MATCHING", "MATCH"),
        matching_correct=3.0,
        matching_incorrect=-1.0,
        verified=True,
        official_source_reference="IIT JAB JEE (Advanced) Official Paper Section Instructions (Matching +3/-1)",
    ),
    # Legacy policy alias mapping for existing Sprint 9D ingest_jee_main_paper tags
    "NTA_SCQ_PLUS4_MINUS1": MarkingPolicy(
        policy_id="NTA_SCQ_PLUS4_MINUS1",
        exam_code="JEE_MAIN",
        year_from=2015,
        year_to=2025,
        question_types=("SCQ",),
        scq_correct=4.0,
        scq_incorrect=-1.0,
        verified=True,
        official_source_reference="NTA Official Information Bulletin (SCQ +4/-1)",
    ),
    "NTA_NUMERICAL_PLUS4_MINUS1": MarkingPolicy(
        policy_id="NTA_NUMERICAL_PLUS4_MINUS1",
        exam_code="JEE_MAIN",
        year_from=2022,
        year_to=2025,
        question_types=("NUMERICAL",),
        numerical_correct=4.0,
        numerical_incorrect=-1.0,
        verified=True,
        official_source_reference="NTA Official Information Bulletin (Numerical +4/-1, 2022+)",
    ),
}


def resolve_marking_policy(
    policy_id: Optional[str],
    *,
    require_verified: bool = True,
) -> MarkingPolicy:
    """
    Resolve a declarative MarkingPolicy by exact policy_id (strips ':key_version' suffix if present).
    Fails closed by raising UnresolvedMarkingPolicyError when missing, PENDING, UNRESOLVED_POLICY,
    or unverified without an official source reference.
    """
    if not policy_id:
        raise UnresolvedMarkingPolicyError("Missing marking policy_id; official scoring blocked.")

    base_id = str(policy_id).strip().split(":", 1)[0].upper()
    if base_id in ("UNRESOLVED_POLICY", "UNRESOLVED") or base_id.endswith("_PENDING"):
        raise UnresolvedMarkingPolicyError(
            f"Marking policy '{policy_id}' is unresolved/pending; official scoring blocked."
        )

    policy = MARKING_POLICY_REGISTRY.get(base_id)
    if policy is None:
        raise UnresolvedMarkingPolicyError(
            f"Unknown marking policy '{policy_id}'; official scoring blocked (no guessed defaults)."
        )

    if require_verified and (not policy.verified or not policy.official_source_reference):
        raise UnresolvedMarkingPolicyError(
            f"Marking policy '{policy_id}' is unverified or lacks official_source_reference; official scoring blocked."
        )

    return policy


def evaluate_question_with_policy(
    *,
    policy: MarkingPolicy,
    question_type: str,
    selected_option: Optional[str] = None,
    selected_options: Optional[Sequence[str]] = None,
    numerical_value: Optional[float] = None,
    correct_answer_raw: Optional[str] = None,
    correct_options: Optional[Sequence[str]] = None,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    epsilon: Optional[float] = None,
    official_status: Optional[str] = None,
    evaluation_policy: Optional[str] = None,
) -> Tuple[float, bool, bool, str]:
    """
    Score a single question strictly under `policy`.
    Returns (points_awarded, is_correct, is_attempted, outcome_code).
    """
    if not policy.verified or not policy.official_source_reference:
        raise UnresolvedMarkingPolicyError(
            f"Cannot score with unverified policy '{policy.policy_id}'."
        )

    qt = (question_type or "SCQ").strip().upper()
    off = (official_status or "REGULAR").strip().upper()
    evp = (evaluation_policy or "").strip().upper()
    max_pts = policy.max_marks_for_type(qt)

    sel_opts = [s.strip().upper() for s in (selected_options or []) if s and str(s).strip()]
    if not sel_opts and selected_option and str(selected_option).strip():
        sel_opts = [str(selected_option).strip().upper()]
    sel_opt = sel_opts[0] if sel_opts else None
    is_attempted = bool(sel_opts or numerical_value is not None)

    if evp == "DROPPED_EXCLUDED" or off == "DROPPED_EXCLUDED":
        return 0.0, False, is_attempted, "DROPPED_EXCLUDED"

    if evp == "DROPPED_FULL_MARKS" or off in ("DROPPED_FULL_MARKS", "DROPPED", "BONUS"):
        return max_pts, True, is_attempted, "BONUS_OR_DROPPED_FULL_MARKS"

    if not is_attempted:
        return policy.unattempted, False, False, "UNATTEMPTED"

    if qt in ("MCQ_MULTI", "MCQ_MULTIPLE"):
        corr_set = {o.strip().upper() for o in (correct_options or []) if o and str(o).strip()}
        if not corr_set and correct_answer_raw:
            corr_set = {o.strip().upper() for o in str(correct_answer_raw).split(",") if o.strip()}
        sel_set = set(sel_opts)
        if sel_set - corr_set:
            return policy.mcq_multi_incorrect, False, True, "INCORRECT"
        if sel_set == corr_set and corr_set:
            return policy.mcq_multi_full, True, True, "CORRECT_FULL"
        if policy.mcq_multi_partial_credit:
            n_sel = len(sel_set)
            n_corr = len(corr_set)
            if n_corr == 4 and n_sel == 3:
                return 3.0, False, True, "PARTIAL_CREDIT"
            if n_corr >= 3 and n_sel == 2:
                return 2.0, False, True, "PARTIAL_CREDIT"
            if n_corr >= 2 and n_sel == 1:
                return 1.0, False, True, "PARTIAL_CREDIT"
        return policy.mcq_multi_incorrect, False, True, "INCORRECT"

    if qt == "NUMERICAL":
        is_corr = False
        if numerical_value is not None:
            tol = 0.01 if epsilon is None else float(epsilon)
            if min_val is not None and max_val is not None:
                is_corr = float(min_val) - 1e-12 <= float(numerical_value) <= float(max_val) + 1e-12
            elif min_val is not None:
                is_corr = abs(float(numerical_value) - float(min_val)) <= tol
            elif correct_answer_raw is not None:
                try:
                    target = float(str(correct_answer_raw).strip())
                    is_corr = abs(float(numerical_value) - target) <= tol
                except ValueError:
                    is_corr = False
        if is_corr:
            return policy.numerical_correct, True, True, "CORRECT_FULL"
        return policy.numerical_incorrect, False, True, "INCORRECT"

    if qt in ("MATCHING", "MATCH"):
        corr = (correct_answer_raw or "").strip().upper()
        if not corr and correct_options:
            corr = ",".join(sorted(o.strip().upper() for o in correct_options if o))
        cand = (sel_opt or "").strip().upper()
        if cand == corr and corr:
            return policy.matching_correct, True, True, "CORRECT_FULL"
        return policy.matching_incorrect, False, True, "INCORRECT"

    # Default: SCQ
    corr = (correct_answer_raw or "").strip().upper()
    if sel_opt == corr and corr:
        return policy.scq_correct, True, True, "CORRECT_FULL"
    return policy.scq_incorrect, False, True, "INCORRECT"


def validate_policy_for_paper(
    policy: MarkingPolicy,
    *,
    exam_code: str,
    exam_year: Optional[int] = None,
    question_type: Optional[str] = None,
) -> None:
    """Ensure a resolved verified MarkingPolicy actually applies to the given exam, year, and question type."""
    if not policy.verified or not policy.official_source_reference:
        raise UnresolvedMarkingPolicyError(
            f"Marking policy '{policy.policy_id}' is unverified or missing official_source_reference."
        )
    if policy.exam_code.upper() != (exam_code or "").strip().upper():
        raise UnresolvedMarkingPolicyError(
            f"Marking policy '{policy.policy_id}' ({policy.exam_code}) does not match paper exam '{exam_code}'."
        )
    if exam_year is not None and not (policy.year_from <= int(exam_year) <= policy.year_to):
        raise UnresolvedMarkingPolicyError(
            f"Marking policy '{policy.policy_id}' covers {policy.year_from}-{policy.year_to}, not year {exam_year}."
        )
    if question_type is not None:
        qt = question_type.strip().upper()
        if qt not in {q.upper() for q in policy.question_types}:
            # Allow MCQ_MULTI <-> MCQ_MULTIPLE synonym
            if not (qt in ("MCQ_MULTI", "MCQ_MULTIPLE") and any(q in ("MCQ_MULTI", "MCQ_MULTIPLE") for q in policy.question_types)):
                raise UnresolvedMarkingPolicyError(
                    f"Marking policy '{policy.policy_id}' does not cover question type '{question_type}'."
                )


def apply_optional_section_caps(
    evaluated_items: List[Dict[str, Any]],
    section_caps: Dict[str, int],
) -> List[Dict[str, Any]]:
    """
    Enforce subject-specific optional section attempt caps (e.g., NEET Physics/Chemistry/Biology
    Sec B first 10 of 15 EACH, JEE Main Physics/Chemistry/Mathematics Sec B first 5 of 10 EACH).
    Items beyond the cap retain their record but receive 0.0 points and outcome IGNORED_OVER_SECTION_CAP.
    """
    if not section_caps:
        return evaluated_items

    attempted_counts: Dict[Tuple[str, str], int] = {}
    for item in evaluated_items:
        subj = str(item.get("subject_code") or item.get("subject_name") or "DEFAULT").strip().upper()
        sec = str(item.get("section_code") or "").strip().upper()
        cap = section_caps.get(sec)
        if cap is None or not item.get("is_attempted"):
            continue
        key = (subj, sec)
        cnt = attempted_counts.get(key, 0) + 1
        attempted_counts[key] = cnt
        if cnt > cap:
            item["points_awarded"] = 0.0
            item["is_correct"] = False
            item["outcome_code"] = "IGNORED_OVER_SECTION_CAP"
    return evaluated_items
