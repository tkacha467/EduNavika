"""
Scientific Content & Original Assessment Quality Validators (ED-CONTENT-01).

Provides automated structural, mathematical (SymPy), dimensional (Physics),
stoichiometric (Chemistry), and terminological (Biology) validation gates.
Automated validation NEVER constitutes human academic approval or publication
eligibility.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import sympy


ACTIVE_GRADES = {11, 12}
ACTIVE_SUBJECTS = {"Physics", "Chemistry", "Mathematics", "Biology"}


@dataclass
class ValidationResult:
    passed: bool
    reasons: List[str] = field(default_factory=list)
    limitations: List[str] = field(
        default_factory=lambda: [
            "Automated validation does not substitute for human academic review or publication rights clearance."
        ]
    )


@dataclass
class LearningContentCandidate:
    candidate_id: str
    topic_id: str
    grade: int
    subject: str
    concept_title: str
    definition: str
    explanation: str
    prerequisites: List[str]
    key_principles: List[str]
    formula: Optional[str] = None
    variable_definitions: Optional[Dict[str, str]] = None
    units: Optional[str] = None
    validity_conditions: Optional[str] = None
    worked_example: Optional[str] = None
    common_misconception: Optional[str] = None
    source_reference: str = ""
    scientific_validation_state: str = "AUTOMATED_VALIDATION_PENDING"
    human_review_state: str = "REVIEW_PENDING"
    rights_state: str = "ORIGINAL_AUTHORED_DRAFT"
    publication_eligible: bool = False


@dataclass
class AssessmentCandidate:
    candidate_id: str
    topic_id: str
    grade: int
    subject: str
    question_type: str  # SCQ, MCQ_MULTIPLE, NUMERICAL
    difficulty_estimate: str  # EASY, MEDIUM, HARD (author-estimated, not IRT-calibrated)
    cognitive_skill_level: str  # FOUNDATIONAL, APPLICATION, NUMERICAL, MISCONCEPTION, ADVANCED
    statement: str
    options: Optional[Dict[str, str]]  # {"A": ..., "B": ..., "C": ..., "D": ...}
    correct_answer: str
    solution: str
    explanation: str
    misconception_tags: List[str]
    required_formula: Optional[str] = None
    numerical_tolerance: Optional[float] = None
    unit: Optional[str] = None
    source_provenance: str = ""
    authoring_method: str = "ORIGINAL_AUTHORED"
    automated_validation_state: str = "AUTOMATED_VALIDATION_PENDING"
    human_review_state: str = "REVIEW_PENDING"
    rights_state: str = "ORIGINAL_AUTHORED_DRAFT"
    version: str = "1.0.0"
    publication_eligible: bool = False


@dataclass
class DelayedRetentionAssessmentPair:
    pair_id: str
    topic_id: str
    grade: int
    subject: str
    acquisition_candidate_id: str
    followup_candidate_id: str
    pair_type: str  # same_skill or same_item
    author_estimated_comparability: str
    psychometrically_calibrated: bool = False


def validate_math_sympy_equivalence(expr_a: str, expr_b: str) -> ValidationResult:
    try:
        a = sympy.sympify(expr_a)
        b = sympy.sympify(expr_b)
        eq = sympy.simplify(a - b) == 0
        if eq:
            return ValidationResult(passed=True)
        return ValidationResult(passed=False, reasons=[f"SymPy expressions not equivalent: {expr_a} != {expr_b}"])
    except Exception as exc:
        return ValidationResult(passed=False, reasons=[f"SymPy parse error: {exc}"])


def validate_chemistry_stoichiometry(
    reactant_atoms: Dict[str, int],
    product_atoms: Dict[str, int],
) -> ValidationResult:
    if not reactant_atoms or not product_atoms:
        return ValidationResult(passed=False, reasons=["Empty reactant or product atom counts."])
    if reactant_atoms == product_atoms:
        return ValidationResult(passed=True)
    return ValidationResult(
        passed=False,
        reasons=[f"Unbalanced stoichiometry: reactants={reactant_atoms}, products={product_atoms}"],
    )


def validate_physics_units(unit: Optional[str], allowed_units: Set[str]) -> ValidationResult:
    if not unit or not unit.strip():
        return ValidationResult(passed=False, reasons=["Missing required physical unit."])
    if unit.strip() not in allowed_units:
        return ValidationResult(passed=False, reasons=[f"Unexpected unit '{unit}', expected one of {sorted(allowed_units)}."])
    return ValidationResult(passed=True)


def validate_biology_terms(text: str, required_terms: List[str]) -> ValidationResult:
    low = text.lower()
    missing = [t for t in required_terms if t.lower() not in low]
    if missing:
        return ValidationResult(passed=False, reasons=[f"Missing required biological terms: {missing}"])
    return ValidationResult(passed=True)


def normalize_stem_hash(statement: str) -> str:
    cleaned = re.sub(r"\s+", " ", statement.strip().lower())
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def validate_assessment_candidate(
    cand: AssessmentCandidate,
    seen_stem_hashes: Optional[Set[str]] = None,
) -> ValidationResult:
    reasons: List[str] = []

    if cand.grade not in ACTIVE_GRADES:
        reasons.append(f"Unsupported grade {cand.grade}; only 11 and 12 are active.")
    if cand.subject not in ACTIVE_SUBJECTS:
        reasons.append(f"Unsupported subject {cand.subject}.")
    if not cand.topic_id.strip():
        reasons.append("Missing canonical topic_id.")
    if len(cand.statement.strip()) < 15:
        reasons.append("Question statement too short (< 15 chars).")
    if not cand.solution.strip() or not cand.explanation.strip():
        reasons.append("Solution and explanation must both be non-empty.")
    if cand.publication_eligible:
        reasons.append("Draft assessment candidates must not be marked publication_eligible without human review and rights clearance.")

    if seen_stem_hashes is not None:
        h = normalize_stem_hash(cand.statement)
        if h in seen_stem_hashes:
            reasons.append("Duplicate or near-duplicate question stem detected.")
        seen_stem_hashes.add(h)

    if cand.question_type in ("SCQ", "MCQ_MULTIPLE"):
        if not cand.options or set(cand.options.keys()) != {"A", "B", "C", "D"}:
            reasons.append("MCQ must define exactly options A, B, C, D.")
        else:
            vals = [v.strip().lower() for v in cand.options.values()]
            if any(not v for v in vals):
                reasons.append("Empty option text detected.")
            if len(set(vals)) != 4:
                reasons.append("Duplicate option text detected.")
        if cand.question_type == "SCQ" and cand.correct_answer not in ("A", "B", "C", "D"):
            reasons.append(f"SCQ correct_answer must be A/B/C/D, got '{cand.correct_answer}'.")
        if cand.question_type == "MCQ_MULTIPLE":
            keys = [k.strip() for k in cand.correct_answer.split(",") if k.strip()]
            if not keys or not set(keys).issubset({"A", "B", "C", "D"}):
                reasons.append(f"Invalid MCQ_MULTIPLE correct_answer '{cand.correct_answer}'.")
    elif cand.question_type == "NUMERICAL":
        try:
            float(cand.correct_answer)
        except ValueError:
            reasons.append(f"NUMERICAL correct_answer must be numeric, got '{cand.correct_answer}'.")
        if cand.numerical_tolerance is None or cand.numerical_tolerance < 0:
            reasons.append("NUMERICAL item requires non-negative numerical_tolerance.")
    else:
        reasons.append(f"Unsupported question_type '{cand.question_type}'.")

    return ValidationResult(passed=(len(reasons) == 0), reasons=reasons)
