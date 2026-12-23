"""
Question Quality Validation & Pilot Protocol Preparation Service (Phase E.5).

Separates automated structural validation from human academic review:
structural validation never auto-approves items or marks them formally eligible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.domain.longitudinal.state_machine import SUPPORTED_SCORING_POLICIES
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent, Topic
from backend.app.models.longitudinal_models import AssessmentProtocol
from backend.app.services.longitudinal_service import LongitudinalAssessmentService

_WS_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
        "have", "has", "had", "not", "but", "what", "which", "who", "when", "where",
        "why", "how", "into", "than", "then", "its", "their", "there", "also", "only",
        "more", "most", "such", "does", "did", "can", "will", "would", "should",
        "according", "passage", "following", "statement", "statements", "option",
        "explicitly", "states", "process", "processes", "uses", "used", "using",
        "within", "purview", "demonstrates", "setting", "falls", "correct",
    }
)
_AMBIGUOUS_OPT_RE = re.compile(
    r"(?i)^\s*(?:all of the above|none of the above|both [a-d] and [a-d]|a and b only|none of these|all of these)\s*\.?\s*$"
)
_PROOF_LEAK_RE = re.compile(r"(?i)\b(?:prove that|show that|verify that|demonstrate that)\b")
_UNSAFE_SYMPY_RE = re.compile(r"(?i)__|import|eval|exec|open\s*\(|os\.|sys\.|subprocess|lambda")
_UNSUPPORTED_CLAIM_RE = re.compile(r"(?i)cannot be determined from|not mentioned in the passage|outside the provided passage")
_NUM_UNIT_RE = re.compile(r"^\s*([-+]?\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?)\s*([a-zA-ZµΩ°/\^²³\d\s-]*)\s*$")

_PHYSICS_UNIT_RULES: tuple[tuple[str, re.Pattern[str], tuple[str, ...]], ...] = (
    ("acceleration", re.compile(r"(?i)\bacceleration\b"), ("m/s2", "m/s^2", "ms-2", "cm/s2", "cm/s^2")),
    ("velocity", re.compile(r"(?i)\bvelocity\b|\bspeed\b"), ("m/s", "ms-1", "km/h", "cm/s")),
    ("force", re.compile(r"(?i)\bforce\b"), ("n", "newton", "newtons", "kgm/s2")),
    ("energy", re.compile(r"(?i)\benergy\b|\bwork\b"), ("j", "joule", "joules", "ev", "kj")),
)


def _normalize_text(text: str) -> str:
    return _WS_RE.sub(" ", (text or "").strip().lower())


def _normalize_unit(unit_raw: str) -> str:
    u = (unit_raw or "").strip().lower()
    u = u.replace("²", "2").replace("³", "3").replace("^", "").replace(" ", "")
    return u


def _content_tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall((text or "").lower()) if len(t) > 2 and t not in _STOPWORDS}


def _safe_sympy_eval_expr(raw: str) -> Optional[Any]:
    txt = (raw or "").strip()
    if not txt or _UNSAFE_SYMPY_RE.search(txt):
        return None
    if re.search(r"[a-zA-Z]{4,}", txt):
        # Skip prose phrases; keep symbolic/numeric expressions
        return None
    cleaned = txt.replace("^", "**").replace("²", "**2").replace("³", "**3")
    try:
        import sympy as sp

        return sp.sympify(cleaned)
    except Exception:
        return None


def safe_verify_sympy_equality(expr: Optional[str]) -> Dict[str, Any]:
    if not expr or not str(expr).strip():
        return {"checked": False, "valid": None, "reason": "NO_EQUATION"}
    raw = str(expr).strip()
    if _UNSAFE_SYMPY_RE.search(raw):
        return {"checked": True, "valid": False, "reason": "UNSAFE_EXPRESSION_BLOCKED"}
    if "==" not in raw:
        return {"checked": False, "valid": None, "reason": "NOT_AN_EQUALITY"}
    try:
        import sympy as sp

        lhs_s, rhs_s = raw.split("==", 1)
        lhs = sp.sympify(lhs_s.strip())
        rhs = sp.sympify(rhs_s.strip())
        diff = sp.simplify(lhs - rhs)
        is_ok = diff == 0
        return {"checked": True, "valid": bool(is_ok), "reason": "EXACT_MATCH" if is_ok else f"NON_ZERO_DIFF:{diff}"}
    except Exception as exc:
        return {"checked": True, "valid": False, "reason": f"SYMPY_PARSE_ERROR:{type(exc).__name__}"}


@dataclass
class QuestionValidationResult:
    is_structurally_valid: bool
    errors: List[str] = field(default_factory=list)


@dataclass
class ScientificValidationResult:
    """
    Outcome tiers (automated validation is NEVER human academic approval):
    - VALIDATION_PASSED: No automated errors or review warnings detected.
    - NEEDS_EXPERT_REVIEW: Uncertain scientific/subject-specific risk requiring human expert review.
    - VALIDATION_FAILED: Concrete structural, consistency, leakage, equivalence, or math defect.
    """

    outcome: str
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    checks: Dict[str, Any] = field(default_factory=dict)


class QuestionQualityValidator:
    """Automated structural quality gate for candidate longitudinal MCQ items."""

    @staticmethod
    def validate_candidate(
        db: Session,
        *,
        topic_id: Optional[str],
        question_text: Optional[str],
        option_a: Optional[str],
        option_b: Optional[str],
        option_c: Optional[str],
        option_d: Optional[str],
        correct_option: Optional[str],
        explanation: Optional[str],
        source_content_id: Optional[str],
        language: Optional[str],
        generation_version: Optional[str],
        scoring_policy: str = "NORMALIZED_BINARY_NO_NEGATIVE",
        exclude_question_id: Optional[str] = None,
    ) -> QuestionValidationResult:
        errors: List[str] = []

        if not question_text or len(question_text.strip()) < 5:
            errors.append("MISSING_OR_SHORT_QUESTION_TEXT")

        opts = [option_a, option_b, option_c, option_d]
        if any(not o or not str(o).strip() for o in opts):
            errors.append("MISSING_OR_EMPTY_OPTIONS")
        else:
            norm_opts = [_normalize_text(str(o)) for o in opts]
            if len(set(norm_opts)) != 4:
                errors.append("DUPLICATE_OPTIONS")

        if not correct_option:
            errors.append("MISSING_ANSWER_KEY")
        elif str(correct_option).upper() not in ("A", "B", "C", "D"):
            errors.append("INVALID_CORRECT_OPTION")

        if not explanation or not explanation.strip():
            errors.append("MISSING_EXPLANATION")

        if not topic_id or not db.query(Topic).filter(Topic.id == topic_id).first():
            errors.append("MISSING_OR_INVALID_TOPIC")

        if not source_content_id or not db.query(LearningContent).filter(LearningContent.id == source_content_id).first():
            errors.append("MISSING_SOURCE_PROVENANCE")

        if not language or not language.strip():
            errors.append("MISSING_LANGUAGE_METADATA")

        if not generation_version or not generation_version.strip():
            errors.append("MISSING_OR_INVALID_VERSION")

        if scoring_policy not in SUPPORTED_SCORING_POLICIES:
            errors.append("UNSUPPORTED_SCORING_TYPE")

        if question_text and topic_id:
            norm_q = _normalize_text(question_text)
            dup_q = db.query(MCQQuestion.question_text).filter(MCQQuestion.topic_id == topic_id)
            if exclude_question_id:
                dup_q = dup_q.filter(MCQQuestion.id != exclude_question_id)
            existing = dup_q.all()
            if any(_normalize_text(row[0]) == norm_q for row in existing):
                errors.append("DUPLICATE_QUESTION_IN_TOPIC")

        return QuestionValidationResult(is_structurally_valid=len(errors) == 0, errors=errors)

    @staticmethod
    def validate_scientific_quality(
        *,
        question_text: str,
        option_a: str,
        option_b: str,
        option_c: str,
        option_d: str,
        correct_option: str,
        explanation: str,
        subject_code: Optional[str] = None,
        source_text: Optional[str] = None,
        math_check_expression: Optional[str] = None,
    ) -> ScientificValidationResult:
        """
        EI-4A Scientific MCQ Validation & Quality Assurance checks.
        Reused by TextbookRAGService so validation logic is never duplicated.
        """
        errors: List[str] = []
        warnings: List[str] = []
        checks: Dict[str, Any] = {}

        opts = {
            "A": (option_a or "").strip(),
            "B": (option_b or "").strip(),
            "C": (option_c or "").strip(),
            "D": (option_d or "").strip(),
        }
        c_key = (correct_option or "").strip().upper()
        stem = (question_text or "").strip()
        expl = (explanation or "").strip()
        subj = (subject_code or "").strip().upper()

        if c_key not in opts:
            errors.append(f"INVALID_CORRECT_OPTION:{c_key}")
            return ScientificValidationResult(outcome="VALIDATION_FAILED", errors=errors, warnings=warnings, checks=checks)

        # 1. Duplicate, ambiguous & mathematically equivalent options
        norm_opts = {k: _normalize_text(v) for k, v in opts.items()}
        if len(set(norm_opts.values())) < 4:
            errors.append("DUPLICATE_OPTIONS")
        if any(_AMBIGUOUS_OPT_RE.search(v) for v in opts.values()):
            errors.append("AMBIGUOUS_OPTION")

        # Mathematical/numeric equivalence check across options
        parsed_opts: Dict[str, Any] = {}
        for k, v in opts.items():
            m = _NUM_UNIT_RE.match(v)
            if m:
                expr_val = _safe_sympy_eval_expr(m.group(1))
                if expr_val is not None:
                    parsed_opts[k] = (expr_val, _normalize_unit(m.group(2)))
            else:
                expr_val = _safe_sympy_eval_expr(v)
                if expr_val is not None:
                    parsed_opts[k] = (expr_val, "")

        equiv_pairs: List[str] = []
        keys_list = list(parsed_opts.keys())
        for i in range(len(keys_list)):
            for j in range(i + 1, len(keys_list)):
                k1, k2 = keys_list[i], keys_list[j]
                e1, u1 = parsed_opts[k1]
                e2, u2 = parsed_opts[k2]
                if u1 == u2:
                    try:
                        import sympy as sp

                        if sp.simplify(e1 - e2) == 0:
                            equiv_pairs.append(f"{k1}={k2}")
                    except Exception:
                        pass
        if equiv_pairs:
            errors.append(f"MATHEMATICALLY_EQUIVALENT_OPTIONS:{','.join(equiv_pairs)}")
        checks["equivalent_options"] = equiv_pairs

        # 2. Unsupported claims / placeholders
        if _UNSUPPORTED_CLAIM_RE.search(expl) or _UNSUPPORTED_CLAIM_RE.search(stem):
            errors.append("UNSUPPORTED_CLAIM_OR_INSUFFICIENT_SOURCE")

        # 3. Answer leakage detection (proof stems + verbatim correct option inside stem)
        norm_stem = _normalize_text(stem)
        norm_correct = norm_opts[c_key]
        if _PROOF_LEAK_RE.search(stem):
            errors.append("PROOF_STYLE_ANSWER_LEAK")
        if len(norm_correct) >= 5 and norm_correct in norm_stem:
            errors.append("ANSWER_LEAKED_IN_STEM")
        checks["answer_leakage_checked"] = True

        # 4. Answer-explanation consistency check
        expl_toks = _content_tokens(expl)
        src_toks = _content_tokens(source_text or "")
        stem_toks = _content_tokens(stem)
        opt_overlap: Dict[str, int] = {k: len(_content_tokens(v) & expl_toks) for k, v in opts.items()}
        checks["explanation_option_overlap"] = opt_overlap
        correct_ov = opt_overlap[c_key]
        best_dist_key, best_dist_ov = max(
            ((k, ov) for k, ov in opt_overlap.items() if k != c_key),
            key=lambda x: x[1],
        )
        if best_dist_ov >= 2 and best_dist_ov >= correct_ov + 2:
            errors.append(f"EXPLANATION_SUPPORTS_DIFFERENT_OPTION:{best_dist_key}")
        elif correct_ov == 0 and best_dist_ov >= 2:
            errors.append(f"EXPLANATION_SUPPORTS_DIFFERENT_OPTION:{best_dist_key}")

        # 5. Source relevance & answer grounding
        if src_toks and not (src_toks & (stem_toks | expl_toks)):
            errors.append("SOURCE_RELEVANCE_TOO_LOW")
        ans_toks = _content_tokens(opts[c_key])
        if ans_toks and not (ans_toks & (expl_toks | src_toks)):
            errors.append("UNSUPPORTED_CORRECT_ANSWER")

        # 6. Safe SymPy equality check
        sympy_res = safe_verify_sympy_equality(math_check_expression)
        checks["sympy_check"] = sympy_res
        if sympy_res["checked"] and sympy_res["valid"] is False:
            errors.append(f"SYMPY_VERIFICATION_FAILED:{sympy_res['reason']}")

        # 7. Subject-specific validation
        if subj.startswith("PHY"):
            for qty_name, qty_re, allowed_units in _PHYSICS_UNIT_RULES:
                # Trigger when question explicitly asks for the quantity ("what is ... <qty>")
                if re.search(rf"(?i)(?:what is|find|calculate).*?\b{qty_name}\b", stem) and qty_re.search(stem):
                    correct_m = _NUM_UNIT_RE.match(opts[c_key])
                    if correct_m:
                        u_norm = _normalize_unit(correct_m.group(2))
                        if not u_norm:
                            warnings.append(f"PHYSICS_MISSING_UNIT:{qty_name}")
                        elif u_norm not in allowed_units:
                            errors.append(f"PHYSICS_INVALID_UNIT:{qty_name}:{u_norm}")
                    break
        elif subj.startswith("CHE"):
            if src_toks:
                supported_opts = [
                    k for k, v in opts.items()
                    if len(_content_tokens(v) & src_toks) >= 2
                ]
                if len(supported_opts) >= 2:
                    warnings.append(f"CHEMISTRY_MULTIPLE_CORRECT_RISK:{','.join(supported_opts)}")
        elif subj.startswith("MAT"):
            if not sympy_res["checked"]:
                warnings.append("MATHEMATICS_SYMBOLIC_CHECK_NOT_PROVIDED")
        elif subj.startswith("BIO"):
            if src_toks:
                bio_overlap = len((stem_toks | expl_toks) & src_toks)
                checks["biology_source_overlap"] = bio_overlap
                if bio_overlap < 2:
                    warnings.append("BIOLOGY_LOW_SOURCE_GROUNDING")

        if errors:
            outcome = "VALIDATION_FAILED"
        elif warnings:
            outcome = "NEEDS_EXPERT_REVIEW"
        else:
            outcome = "VALIDATION_PASSED"
        return ScientificValidationResult(outcome=outcome, errors=errors, warnings=warnings, checks=checks)

    @staticmethod
    def create_draft_candidate(
        db: Session,
        *,
        topic_id: str,
        question_text: str,
        option_a: str,
        option_b: str,
        option_c: str,
        option_d: str,
        correct_option: str,
        explanation: str,
        source_content_id: str,
        language: str,
        learning_objective: str,
        generation_model: str = "human_author_draft",
        generation_version: str = "v1.0-draft",
        difficulty: QuestionDifficulty = QuestionDifficulty.MEDIUM,
    ) -> MCQQuestion:
        """
        Validate structurally and persist as DRAFT (never auto-approved or
        marked formal_assessment_eligible=True without human academic review).
        """
        res = QuestionQualityValidator.validate_candidate(
            db,
            topic_id=topic_id,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option,
            explanation=explanation,
            source_content_id=source_content_id,
            language=language,
            generation_version=generation_version,
        )
        if not res.is_structurally_valid:
            raise ValueError(f"Structural validation failed: {', '.join(res.errors)}")

        q = MCQQuestion(
            topic_id=topic_id,
            question_text=question_text.strip(),
            option_a=option_a.strip(),
            option_b=option_b.strip(),
            option_c=option_c.strip(),
            option_d=option_d.strip(),
            correct_option=OptionKey[str(correct_option).upper()],
            explanation=explanation.strip(),
            difficulty=difficulty,
            source_content_id=source_content_id,
            generation_model=generation_model,
            generation_version=generation_version,
            status=QuestionStatus.DRAFT,
            language=language.strip().lower(),
            learning_objective=learning_objective.strip(),
            formal_assessment_eligible=False,
        )
        db.add(q)
        db.flush()
        return q


def ensure_pilot_10_item_protocol(db: Session) -> AssessmentProtocol:
    """
    Idempotently create a separate 10-item formal / 15-item R2 provisional pilot
    protocol version without modifying v1.0-provisional.
    """
    ver = "v1.0-pilot-10items"
    existing = db.query(AssessmentProtocol).filter(AssessmentProtocol.version == ver).first()
    if existing:
        return existing
    svc = LongitudinalAssessmentService()
    return svc.create_protocol(
        db,
        version=ver,
        name="Provisional 10-Item Pilot Protocol (v1.0)",
        r1_item_count=10,
        r3_item_count=10,
        r4_item_count=10,
        r5_item_count=10,
        r2_min_practice_attempts=15,
        r2_require_completed_event=True,
        r3_mastery_threshold=0.60,
        r4_min_delay_hours=120,
        r4_target_delay_hours=168,
        r4_max_delay_hours=240,
        r5_min_delay_hours=432,
        r5_target_delay_hours=504,
        r5_max_delay_hours=672,
        question_selection_policy="STRICT_RESEARCH",
        is_active=True,
    )
