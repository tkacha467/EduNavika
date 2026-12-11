"""
Verified Question Generation Foundation (Sprint 2 — Batch 7).

Provides a replaceable QuestionGenerationProvider interface and a deterministic,
SymPy-validated template engine for Physics, Mathematics, Chemistry, and Biology.
All generated candidates remain DRAFT and formal_assessment_eligible=False until
explicit human academic review and publication gates are satisfied.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import uuid

import sympy as sp
from sqlalchemy.orm import Session

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent
from backend.app.services.question_quality_service import QuestionQualityValidator


@dataclass
class GeneratedCandidateSpec:
    template_id: str
    template_version: str
    variant_kind: str  # NUMERICAL_VARIANT | REASONING_VARIANT
    subject: str
    topic_id: str
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: OptionKey
    explanation: str
    internal_difficulty: QuestionDifficulty
    source_content_id: Optional[str] = None
    source_question_id: Optional[str] = None
    language: str = "en"


class QuestionGenerationProvider(ABC):
    """Replaceable provider interface for generating draft practice variants."""

    @abstractmethod
    def generate_variants(
        self,
        *,
        template_id: str,
        topic_id: str,
        params_list: List[Dict[str, Any]],
        source_content_id: Optional[str] = None,
        source_question_id: Optional[str] = None,
    ) -> List[GeneratedCandidateSpec]:
        raise NotImplementedError


class DeterministicTemplateProvider(QuestionGenerationProvider):
    """Deterministic, SymPy-backed template generator for Science & Mathematics."""

    TEMPLATE_VERSION = "det-tmpl-v1.0"

    def generate_variants(
        self,
        *,
        template_id: str,
        topic_id: str,
        params_list: List[Dict[str, Any]],
        source_content_id: Optional[str] = None,
        source_question_id: Optional[str] = None,
    ) -> List[GeneratedCandidateSpec]:
        builders = {
            "PHYSICS_KINEMATICS_DISPLACEMENT": self._build_physics_kinematics,
            "MATH_QUADRATIC_DISCRIMINANT": self._build_math_discriminant,
            "CHEM_MOLARITY": self._build_chem_molarity,
            "BIO_CONCEPT_CONTRAST": self._build_bio_contrast,
        }
        builder = builders.get(template_id)
        if not builder:
            raise ValueError(f"Unsupported template_id '{template_id}'.")

        return [
            builder(
                topic_id=topic_id,
                params=p,
                source_content_id=source_content_id,
                source_question_id=source_question_id,
            )
            for p in params_list
        ]

    def _build_physics_kinematics(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        u = int(params.get("u", 4))
        a = int(params.get("a", 2))
        t = int(params.get("t", 3))
        if not (1 <= u <= 50 and 1 <= a <= 20 and 1 <= t <= 20):
            raise ValueError("Kinematics parameters out of bounded range.")

        u_sym, a_sym, t_sym = sp.symbols("u a t")
        expr = u_sym * t_sym + sp.Rational(1, 2) * a_sym * t_sym**2
        ans_val = expr.subs({u_sym: u, a_sym: a, t_sym: t})
        ans_num = float(ans_val)
        ans_str = f"{int(ans_num)} m" if ans_num.is_integer() else f"{ans_num:.2f} m"

        d1 = f"{int(u * t)} m"
        d2 = f"{int(0.5 * a * t * t)} m"
        d3 = f"{int(u * t + a * t * t)} m"
        if len({ans_str, d1, d2, d3}) < 4:
            d3 = f"{int(ans_num + 5)} m"

        return GeneratedCandidateSpec(
            template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=(
                f"A particle starts with initial velocity u = {u} m/s and uniform acceleration "
                f"a = {a} m/s^2 along a straight line. What is its displacement after t = {t} s?"
            ),
            option_a=ans_str,
            option_b=d1,
            option_c=d2,
            option_d=d3,
            correct_option=OptionKey.A,
            explanation=f"Using s = ut + (1/2)at^2 = ({u})({t}) + 0.5({a})({t}^2) = {ans_str}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_discriminant(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 1))
        b = int(params.get("b", 5))
        c = int(params.get("c", 6))
        if a == 0 or not (-20 <= a <= 20 and -50 <= b <= 50 and -50 <= c <= 50):
            raise ValueError("Quadratic parameters out of bounded range.")

        x = sp.Symbol("x")
        poly = a * x**2 + b * x + c
        disc = int(sp.discriminant(poly, x))
        if disc > 0:
            nature = "Two distinct real roots"
            d1, d2, d3 = "Two equal real roots", "No real roots (complex conjugate)", "Infinitely many roots"
        elif disc == 0:
            nature = "Two equal real roots"
            d1, d2, d3 = "Two distinct real roots", "No real roots (complex conjugate)", "Exactly one irrational root"
        else:
            nature = "No real roots (complex conjugate)"
            d1, d2, d3 = "Two distinct real roots", "Two equal real roots", "Two rational roots"

        return GeneratedCandidateSpec(
            template_id="MATH_QUADRATIC_DISCRIMINANT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Determine the nature of the roots of the quadratic equation {a}x^2 + ({b})x + ({c}) = 0.",
            option_a=d1,
            option_b=nature,
            option_c=d2,
            option_d=d3,
            correct_option=OptionKey.B,
            explanation=f"Discriminant D = b^2 - 4ac = ({b})^2 - 4({a})({c}) = {disc}, hence: {nature}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_molarity(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        moles = float(params.get("moles", 0.5))
        vol_l = float(params.get("volume_l", 2.0))
        if not (0.05 <= moles <= 20.0 and 0.1 <= vol_l <= 20.0):
            raise ValueError("Molarity parameters out of bounded range.")

        m_sym, v_sym = sp.symbols("n V")
        molarity = float((m_sym / v_sym).subs({m_sym: moles, v_sym: vol_l}))
        ans_str = f"{molarity:.2f} M"
        return GeneratedCandidateSpec(
            template_id="CHEM_MOLARITY",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"What is the molarity of a solution containing {moles} mol of solute in {vol_l} L of solution?",
            option_a=ans_str,
            option_b=f"{molarity * 2:.2f} M",
            option_c=f"{molarity / 2:.2f} M",
            option_d=f"{moles + vol_l:.2f} M",
            correct_option=OptionKey.A,
            explanation=f"Molarity M = n / V = {moles} / {vol_l} = {ans_str}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_bio_contrast(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        concept_name = str(params.get("concept_name", "")).strip()
        correct_stmt = str(params.get("correct_statement", "")).strip()
        distractors = [str(x).strip() for x in (params.get("distractors") or []) if str(x).strip()]
        if not source_content_id or not concept_name or not correct_stmt or len(distractors) < 3:
            raise ValueError("Biology concept variant requires approved source_content_id, concept_name, correct_statement, and 3 distractors.")

        return GeneratedCandidateSpec(
            template_id="BIO_CONCEPT_CONTRAST",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Biology",
            topic_id=topic_id,
            question_text=f"Which of the following statements is scientifically accurate regarding {concept_name}?",
            option_a=correct_stmt,
            option_b=distractors[0],
            option_c=distractors[1],
            option_d=distractors[2],
            correct_option=OptionKey.A,
            explanation=f"Grounded in approved textbook source ({source_content_id}): {correct_stmt}",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )


class QuestionGenerationService:
    """Validates and persists DRAFT candidate variants using QuestionQualityValidator."""

    def __init__(self, db: Session, provider: Optional[QuestionGenerationProvider] = None):
        self.db = db
        self.provider = provider or DeterministicTemplateProvider()

    def generate_and_stage_drafts(
        self,
        *,
        template_id: str,
        topic_id: str,
        params_list: List[Dict[str, Any]],
        source_content_id: Optional[str] = None,
        source_question_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if source_content_id:
            lc = self.db.query(LearningContent).filter(LearningContent.id == source_content_id).first()
            if not lc:
                raise ValueError("Referenced source_content_id not found.")

        specs = self.provider.generate_variants(
            template_id=template_id,
            topic_id=topic_id,
            params_list=params_list,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

        created_ids: List[str] = []
        rejected: List[Dict[str, Any]] = []

        for spec in specs:
            gen_ver = f"{spec.template_id}:{spec.template_version}:{spec.variant_kind}"
            val = QuestionQualityValidator.validate_candidate(
                self.db,
                topic_id=spec.topic_id,
                question_text=spec.question_text,
                option_a=spec.option_a,
                option_b=spec.option_b,
                option_c=spec.option_c,
                option_d=spec.option_d,
                correct_option=spec.correct_option.value,
                explanation=spec.explanation,
                source_content_id=spec.source_content_id,
                language=spec.language,
                generation_version=gen_ver,
            )
            if not val.is_structurally_valid:
                rejected.append({"question_text": spec.question_text, "errors": val.errors})
                continue

            qid = str(uuid.uuid4())
            self.db.add(
                MCQQuestion(
                    id=qid,
                    topic_id=spec.topic_id,
                    source_content_id=spec.source_content_id,
                    question_text=spec.question_text,
                    option_a=spec.option_a,
                    option_b=spec.option_b,
                    option_c=spec.option_c,
                    option_d=spec.option_d,
                    correct_option=spec.correct_option,
                    explanation=spec.explanation,
                    difficulty=spec.internal_difficulty,
                    status=QuestionStatus.DRAFT,
                    language=spec.language,
                    generation_version=gen_ver,
                    formal_assessment_eligible=False,
                )
            )
            self.db.flush()
            created_ids.append(qid)

        self.db.commit()
        return {
            "created_draft_ids": created_ids,
            "created_count": len(created_ids),
            "rejected_count": len(rejected),
            "rejected": rejected,
            "status_enforced": QuestionStatus.DRAFT.value,
        }
