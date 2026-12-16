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


@dataclass(frozen=True)
class TemplateDefinition:
    template_id: str
    template_version: str
    subject: str
    chapter_hint: str
    concept_hint: str
    learning_objective: str
    parameter_domain: Dict[str, str]
    internal_difficulty: QuestionDifficulty
    variant_kind: str
    supported_question_type: str = "SCQ"
    review_status: str = "TEMPLATE_REGISTERED_CANDIDATE_ONLY"


TEMPLATE_REGISTRY: Dict[str, TemplateDefinition] = {
    "PHYSICS_KINEMATICS_DISPLACEMENT": TemplateDefinition(
        template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
        template_version="det-tmpl-v1.0",
        subject="Physics",
        chapter_hint="Motion in a Straight Line",
        concept_hint="Uniform Acceleration Kinematics",
        learning_objective="Compute displacement under constant acceleration using s = ut + 1/2 a t^2.",
        parameter_domain={"u": "int[1..50]", "a": "int[1..20]", "t": "int[1..20]"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "PHYSICS_OHMS_LAW_CIRCUIT": TemplateDefinition(
        template_id="PHYSICS_OHMS_LAW_CIRCUIT",
        template_version="det-tmpl-v1.0",
        subject="Physics",
        chapter_hint="Current Electricity",
        concept_hint="Ohm's Law & Series/Parallel Resistors",
        learning_objective="Compute current in a series resistor circuit using I = V / (R1 + R2).",
        parameter_domain={"voltage": "int[2..120]", "r1": "int[1..50]", "r2": "int[1..50]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "PHYSICS_WORK_ENERGY": TemplateDefinition(
        template_id="PHYSICS_WORK_ENERGY",
        template_version="det-tmpl-v1.0",
        subject="Physics",
        chapter_hint="Work, Energy and Power",
        concept_hint="Kinetic Energy",
        learning_objective="Compute kinetic energy K = 1/2 m v^2.",
        parameter_domain={"mass": "int[1..50]", "velocity": "int[1..30]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "MATH_QUADRATIC_DISCRIMINANT": TemplateDefinition(
        template_id="MATH_QUADRATIC_DISCRIMINANT",
        template_version="det-tmpl-v1.0",
        subject="Mathematics",
        chapter_hint="Quadratic Equations",
        concept_hint="Discriminant & Nature of Roots",
        learning_objective="Classify roots using D = b^2 - 4ac.",
        parameter_domain={"a": "int[-20..20, !=0]", "b": "int[-50..50]", "c": "int[-50..50]"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="REASONING_VARIANT",
    ),
    "MATH_FUNCTION_DERIVATIVE": TemplateDefinition(
        template_id="MATH_FUNCTION_DERIVATIVE",
        template_version="det-tmpl-v1.0",
        subject="Mathematics",
        chapter_hint="Derivatives",
        concept_hint="Polynomial Differentiation",
        learning_objective="Evaluate f'(x0) for f(x) = a x^2 + b x + c.",
        parameter_domain={"a": "int[1..10]", "b": "int[-20..20]", "c": "int[-20..20]", "x0": "int[1..10]"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "CHEM_MOLARITY": TemplateDefinition(
        template_id="CHEM_MOLARITY",
        template_version="det-tmpl-v1.0",
        subject="Chemistry",
        chapter_hint="Solutions",
        concept_hint="Molarity",
        learning_objective="Compute molarity M = n / V.",
        parameter_domain={"moles": "float[0.05..20.0]", "volume_l": "float[0.1..20.0]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "CHEM_STOICHIOMETRY_MOLES": TemplateDefinition(
        template_id="CHEM_STOICHIOMETRY_MOLES",
        template_version="det-tmpl-v1.0",
        subject="Chemistry",
        chapter_hint="Some Basic Concepts of Chemistry",
        concept_hint="Mole Calculations",
        learning_objective="Compute moles n = mass / molar_mass.",
        parameter_domain={"mass_g": "float[1..500]", "molar_mass": "float[2..200]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "BIO_CONCEPT_CONTRAST": TemplateDefinition(
        template_id="BIO_CONCEPT_CONTRAST",
        template_version="det-tmpl-v1.0",
        subject="Biology",
        chapter_hint="Cell: The Unit of Life",
        concept_hint="Source-Grounded Concept Verification",
        learning_objective="Identify accurate biological statements grounded in approved NCERT text.",
        parameter_domain={"source_content_id": "required", "distractors": "list[3]"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="REASONING_VARIANT",
    ),
    "PHYSICS_NEWTON_SECOND_LAW": TemplateDefinition(
        template_id="PHYSICS_NEWTON_SECOND_LAW",
        template_version="det-tmpl-v1.0",
        subject="Physics",
        chapter_hint="Laws of Motion",
        concept_hint="Newton's Second Law of Motion",
        learning_objective="Compute net force F = m * a.",
        parameter_domain={"mass": "int[1..100]", "accel": "int[1..20]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "PHYSICS_GRAVITATION_WEIGHT": TemplateDefinition(
        template_id="PHYSICS_GRAVITATION_WEIGHT",
        template_version="det-tmpl-v1.0",
        subject="Physics",
        chapter_hint="Gravitation",
        concept_hint="Gravitational Weight",
        learning_objective="Compute weight W = m * g using standard gravity g = 9.8 m/s^2.",
        parameter_domain={"mass": "int[1..100]", "g": "float[1.6..25.0]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "PHYSICS_ELECTROSTATICS_COULOMB": TemplateDefinition(
        template_id="PHYSICS_ELECTROSTATICS_COULOMB",
        template_version="det-tmpl-v1.0",
        subject="Physics",
        chapter_hint="Electric Charges and Fields",
        concept_hint="Coulomb's Law",
        learning_objective="Compute electrostatic force magnitude F = k q1 q2 / r^2 in vacuum.",
        parameter_domain={"q1_uc": "int[1..20]", "q2_uc": "int[1..20]", "r_m": "float[0.5..5.0]"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "MATH_AP_NTH_TERM": TemplateDefinition(
        template_id="MATH_AP_NTH_TERM",
        template_version="det-tmpl-v1.0",
        subject="Mathematics",
        chapter_hint="Sequences and Series",
        concept_hint="Arithmetic Progression",
        learning_objective="Compute the n-th term a_n = a + (n - 1) d of an AP.",
        parameter_domain={"a": "int[-50..50]", "d": "int[-20..20]", "n": "int[2..50]"},
        internal_difficulty=QuestionDifficulty.EASY,
        variant_kind="NUMERICAL_VARIANT",
    ),
    "MATH_TRIG_IDENTITY_CHECK": TemplateDefinition(
        template_id="MATH_TRIG_IDENTITY_CHECK",
        template_version="det-tmpl-v1.0",
        subject="Mathematics",
        chapter_hint="Trigonometric Functions",
        concept_hint="Pythagorean Trigonometric Identity",
        learning_objective="Find cos(theta) in Quadrant I given sin(theta) using sin^2 + cos^2 = 1.",
        parameter_domain={"opp": "int[3..15]", "hyp": "int[5..25] (Pythagorean triple)"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="REASONING_VARIANT",
    ),
    "CHEM_IDEAL_GAS_PRESSURE": TemplateDefinition(
        template_id="CHEM_IDEAL_GAS_PRESSURE",
        template_version="det-tmpl-v1.0",
        subject="Chemistry",
        chapter_hint="Thermodynamics / States of Matter",
        concept_hint="Ideal Gas Law",
        learning_objective="Compute pressure P = n R T / V using R = 0.0821 L·atm/(mol·K).",
        parameter_domain={"n": "float[0.5..10]", "t_k": "int[200..600]", "v_l": "float[1..50]"},
        internal_difficulty=QuestionDifficulty.MEDIUM,
        variant_kind="NUMERICAL_VARIANT",
    ),
}


def get_template_registry() -> List[Dict[str, Any]]:
    return [
        {
            "template_id": t.template_id,
            "template_version": t.template_version,
            "subject": t.subject,
            "chapter_hint": t.chapter_hint,
            "concept_hint": t.concept_hint,
            "learning_objective": t.learning_objective,
            "parameter_domain": t.parameter_domain,
            "internal_difficulty": t.internal_difficulty.value,
            "variant_kind": t.variant_kind,
            "supported_question_type": t.supported_question_type,
            "review_status": t.review_status,
        }
        for t in TEMPLATE_REGISTRY.values()
    ]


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
            "PHYSICS_OHMS_LAW_CIRCUIT": self._build_physics_ohms_law,
            "PHYSICS_WORK_ENERGY": self._build_physics_work_energy,
            "MATH_QUADRATIC_DISCRIMINANT": self._build_math_discriminant,
            "MATH_FUNCTION_DERIVATIVE": self._build_math_derivative,
            "CHEM_MOLARITY": self._build_chem_molarity,
            "CHEM_STOICHIOMETRY_MOLES": self._build_chem_stoichiometry,
            "BIO_CONCEPT_CONTRAST": self._build_bio_contrast,
            "PHYSICS_NEWTON_SECOND_LAW": self._build_physics_newton,
            "PHYSICS_GRAVITATION_WEIGHT": self._build_physics_gravitation,
            "PHYSICS_ELECTROSTATICS_COULOMB": self._build_physics_coulomb,
            "MATH_AP_NTH_TERM": self._build_math_ap,
            "MATH_TRIG_IDENTITY_CHECK": self._build_math_trig,
            "CHEM_IDEAL_GAS_PRESSURE": self._build_chem_ideal_gas,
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

    def _build_physics_newton(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 5))
        a = int(params.get("accel", 4))
        if not (1 <= m <= 100 and 1 <= a <= 20):
            raise ValueError("Newton second law parameters out of bounded range.")
        f_val = int(sp.Integer(m) * sp.Integer(a))
        return GeneratedCandidateSpec(
            template_id="PHYSICS_NEWTON_SECOND_LAW",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg accelerates uniformly at {a} m/s^2. What net force acts on it?",
            option_a=f"{f_val} N",
            option_b=f"{m + a} N",
            option_c=f"{f_val * 2} N",
            option_d=f"{max(1, f_val - a)} N",
            correct_option=OptionKey.A,
            explanation=f"By Newton's second law, F = m a = {m} * {a} = {f_val} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_gravitation(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 10))
        g = float(params.get("g", 9.8))
        if not (1 <= m <= 100 and 1.6 <= g <= 25.0):
            raise ValueError("Gravitation parameters out of bounded range.")
        w = round(m * g, 2)
        return GeneratedCandidateSpec(
            template_id="PHYSICS_GRAVITATION_WEIGHT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"What is the weight of a {m} kg object where local gravitational acceleration is g = {g} m/s^2?",
            option_a=f"{w:.1f} N",
            option_b=f"{m:.1f} N",
            option_c=f"{(w / 2):.1f} N",
            option_d=f"{(w + g):.1f} N",
            correct_option=OptionKey.A,
            explanation=f"Weight W = m g = {m} * {g} = {w:.1f} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_coulomb(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        q1 = int(params.get("q1_uc", 2))
        q2 = int(params.get("q2_uc", 4))
        r = float(params.get("r_m", 1.0))
        if not (1 <= q1 <= 20 and 1 <= q2 <= 20 and 0.5 <= r <= 5.0):
            raise ValueError("Coulomb law parameters out of bounded range.")
        k = 9e9
        force = (k * (q1 * 1e-6) * (q2 * 1e-6)) / (r * r)
        ans = f"{force:.3f} N"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_ELECTROSTATICS_COULOMB",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two point charges {q1} uC and {q2} uC are separated by {r} m in vacuum (k = 9 x 10^9 N·m^2/C^2). Find the electrostatic force.",
            option_a=ans,
            option_b=f"{(force / 2):.3f} N",
            option_c=f"{(force * 2):.3f} N",
            option_d=f"{(force + 0.1):.3f} N",
            correct_option=OptionKey.A,
            explanation=f"F = k q1 q2 / r^2 = {force:.3f} N.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_ap(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 3))
        d = int(params.get("d", 4))
        n = int(params.get("n", 10))
        if not (-50 <= a <= 50 and -20 <= d <= 20 and 2 <= n <= 50):
            raise ValueError("AP parameters out of bounded range.")
        an = int(sp.Integer(a) + (sp.Integer(n) - 1) * sp.Integer(d))
        d1, d2, d3 = an + d, an - d, a + n * d
        while len({an, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_AP_NTH_TERM",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Find the {n}th term of the arithmetic progression with first term a = {a} and common difference d = {d}.",
            option_a=str(an),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"a_n = a + (n - 1)d = {a} + ({n} - 1)({d}) = {an}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_trig(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        opp = int(params.get("opp", 3))
        hyp = int(params.get("hyp", 5))
        if not (1 <= opp < hyp <= 25):
            raise ValueError("Trigonometry parameters out of bounded range.")
        adj = sp.sqrt(hyp * hyp - opp * opp)
        ans = f"{adj}/{hyp}"
        return GeneratedCandidateSpec(
            template_id="MATH_TRIG_IDENTITY_CHECK",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If theta is in Quadrant I and sin(theta) = {opp}/{hyp}, what is cos(theta)?",
            option_a=ans,
            option_b=f"{opp}/{hyp}",
            option_c=f"{hyp}/{opp}",
            option_d=f"-{ans}",
            correct_option=OptionKey.A,
            explanation=f"Using sin^2 + cos^2 = 1 in Quadrant I (cos > 0): cos(theta) = sqrt(1 - ({opp}/{hyp})^2) = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_ideal_gas(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        n = float(params.get("n", 1.0))
        t_k = int(params.get("t_k", 300))
        v_l = float(params.get("v_l", 10.0))
        if not (0.5 <= n <= 10.0 and 200 <= t_k <= 600 and 1.0 <= v_l <= 50.0):
            raise ValueError("Ideal gas law parameters out of bounded range.")
        p_atm = (n * 0.0821 * t_k) / v_l
        ans = f"{p_atm:.2f} atm"
        return GeneratedCandidateSpec(
            template_id="CHEM_IDEAL_GAS_PRESSURE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"Calculate the pressure of {n} mol of an ideal gas at {t_k} K in a {v_l} L container (R = 0.0821 L·atm/(mol·K)).",
            option_a=ans,
            option_b=f"{(p_atm * 2):.2f} atm",
            option_c=f"{(p_atm / 2):.2f} atm",
            option_d=f"{(p_atm + 1.0):.2f} atm",
            correct_option=OptionKey.A,
            explanation=f"P = nRT / V = ({n} * 0.0821 * {t_k}) / {v_l} = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_ohms_law(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        v = int(params.get("voltage", 12))
        r1 = int(params.get("r1", 2))
        r2 = int(params.get("r2", 4))
        if not (2 <= v <= 120 and 1 <= r1 <= 50 and 1 <= r2 <= 50):
            raise ValueError("Ohm's law parameters out of bounded range.")
        v_s, r1_s, r2_s = sp.symbols("V R1 R2")
        cur = float((v_s / (r1_s + r2_s)).subs({v_s: v, r1_s: r1, r2_s: r2}))
        ans = f"{cur:.2f} A"
        d1 = f"{(v / r1):.2f} A"
        d2 = f"{(v / r2):.2f} A"
        d3 = f"{(cur + 1.5):.2f} A"
        if len({ans, d1, d2, d3}) < 4:
            d1 = f"{(cur + 0.5):.2f} A"
            d2 = f"{(cur + 1.0):.2f} A"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_OHMS_LAW_CIRCUIT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two resistors R1 = {r1} ohm and R2 = {r2} ohm are connected in series across a {v} V DC source. What is the circuit current?",
            option_a=ans,
            option_b=d1,
            option_c=d2,
            option_d=d3,
            correct_option=OptionKey.A,
            explanation=f"Series R_eq = {r1} + {r2} = {r1 + r2} ohm; I = V / R_eq = {v} / {r1 + r2} = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_work_energy(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 4))
        v = int(params.get("velocity", 5))
        if not (1 <= m <= 50 and 1 <= v <= 30):
            raise ValueError("Work-energy parameters out of bounded range.")
        m_s, v_s = sp.symbols("m v")
        ke = float((sp.Rational(1, 2) * m_s * v_s**2).subs({m_s: m, v_s: v}))
        ans = f"{ke:.1f} J"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_WORK_ENERGY",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg moves with speed {v} m/s. What is its kinetic energy?",
            option_a=ans,
            option_b=f"{(m * v * v):.1f} J",
            option_c=f"{(m * v):.1f} J",
            option_d=f"{(ke + 10.0):.1f} J",
            correct_option=OptionKey.A,
            explanation=f"K = (1/2) m v^2 = 0.5 * {m} * {v}^2 = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_derivative(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 2))
        b = int(params.get("b", 3))
        c = int(params.get("c", -1))
        x0 = int(params.get("x0", 2))
        if not (1 <= a <= 10 and -20 <= b <= 20 and -20 <= c <= 20 and 1 <= x0 <= 10):
            raise ValueError("Derivative parameters out of bounded range.")
        x = sp.Symbol("x")
        f = a * x**2 + b * x + c
        df = sp.diff(f, x)
        val = int(df.subs(x, x0))
        d1 = val + a
        d2 = val - 2
        d3 = int(f.subs(x, x0))
        while len({val, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_FUNCTION_DERIVATIVE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If f(x) = {a}x^2 + ({b})x + ({c}), what is the derivative f'({x0})?",
            option_a=str(val),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"f'(x) = {df}, so f'({x0}) = {val}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_newton(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 5))
        a = int(params.get("accel", 4))
        if not (1 <= m <= 100 and 1 <= a <= 20):
            raise ValueError("Newton second law parameters out of bounded range.")
        f_val = int(sp.Integer(m) * sp.Integer(a))
        return GeneratedCandidateSpec(
            template_id="PHYSICS_NEWTON_SECOND_LAW",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg accelerates uniformly at {a} m/s^2. What net force acts on it?",
            option_a=f"{f_val} N",
            option_b=f"{m + a} N",
            option_c=f"{f_val * 2} N",
            option_d=f"{max(1, f_val - a)} N",
            correct_option=OptionKey.A,
            explanation=f"By Newton's second law, F = m a = {m} * {a} = {f_val} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_gravitation(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 10))
        g = float(params.get("g", 9.8))
        if not (1 <= m <= 100 and 1.6 <= g <= 25.0):
            raise ValueError("Gravitation parameters out of bounded range.")
        w = round(m * g, 2)
        return GeneratedCandidateSpec(
            template_id="PHYSICS_GRAVITATION_WEIGHT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"What is the weight of a {m} kg object where local gravitational acceleration is g = {g} m/s^2?",
            option_a=f"{w:.1f} N",
            option_b=f"{m:.1f} N",
            option_c=f"{(w / 2):.1f} N",
            option_d=f"{(w + g):.1f} N",
            correct_option=OptionKey.A,
            explanation=f"Weight W = m g = {m} * {g} = {w:.1f} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_coulomb(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        q1 = int(params.get("q1_uc", 2))
        q2 = int(params.get("q2_uc", 4))
        r = float(params.get("r_m", 1.0))
        if not (1 <= q1 <= 20 and 1 <= q2 <= 20 and 0.5 <= r <= 5.0):
            raise ValueError("Coulomb law parameters out of bounded range.")
        k = 9e9
        force = (k * (q1 * 1e-6) * (q2 * 1e-6)) / (r * r)
        ans = f"{force:.3f} N"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_ELECTROSTATICS_COULOMB",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two point charges {q1} uC and {q2} uC are separated by {r} m in vacuum (k = 9 x 10^9 N·m^2/C^2). Find the electrostatic force.",
            option_a=ans,
            option_b=f"{(force / 2):.3f} N",
            option_c=f"{(force * 2):.3f} N",
            option_d=f"{(force + 0.1):.3f} N",
            correct_option=OptionKey.A,
            explanation=f"F = k q1 q2 / r^2 = {force:.3f} N.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_ap(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 3))
        d = int(params.get("d", 4))
        n = int(params.get("n", 10))
        if not (-50 <= a <= 50 and -20 <= d <= 20 and 2 <= n <= 50):
            raise ValueError("AP parameters out of bounded range.")
        an = int(sp.Integer(a) + (sp.Integer(n) - 1) * sp.Integer(d))
        d1, d2, d3 = an + d, an - d, a + n * d
        while len({an, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_AP_NTH_TERM",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Find the {n}th term of the arithmetic progression with first term a = {a} and common difference d = {d}.",
            option_a=str(an),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"a_n = a + (n - 1)d = {a} + ({n} - 1)({d}) = {an}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_trig(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        opp = int(params.get("opp", 3))
        hyp = int(params.get("hyp", 5))
        if not (1 <= opp < hyp <= 25):
            raise ValueError("Trigonometry parameters out of bounded range.")
        adj = sp.sqrt(hyp * hyp - opp * opp)
        ans = f"{adj}/{hyp}"
        return GeneratedCandidateSpec(
            template_id="MATH_TRIG_IDENTITY_CHECK",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If theta is in Quadrant I and sin(theta) = {opp}/{hyp}, what is cos(theta)?",
            option_a=ans,
            option_b=f"{opp}/{hyp}",
            option_c=f"{hyp}/{opp}",
            option_d=f"-{ans}",
            correct_option=OptionKey.A,
            explanation=f"Using sin^2 + cos^2 = 1 in Quadrant I (cos > 0): cos(theta) = sqrt(1 - ({opp}/{hyp})^2) = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_ideal_gas(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        n = float(params.get("n", 1.0))
        t_k = int(params.get("t_k", 300))
        v_l = float(params.get("v_l", 10.0))
        if not (0.5 <= n <= 10.0 and 200 <= t_k <= 600 and 1.0 <= v_l <= 50.0):
            raise ValueError("Ideal gas law parameters out of bounded range.")
        p_atm = (n * 0.0821 * t_k) / v_l
        ans = f"{p_atm:.2f} atm"
        return GeneratedCandidateSpec(
            template_id="CHEM_IDEAL_GAS_PRESSURE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"Calculate the pressure of {n} mol of an ideal gas at {t_k} K in a {v_l} L container (R = 0.0821 L·atm/(mol·K)).",
            option_a=ans,
            option_b=f"{(p_atm * 2):.2f} atm",
            option_c=f"{(p_atm / 2):.2f} atm",
            option_d=f"{(p_atm + 1.0):.2f} atm",
            correct_option=OptionKey.A,
            explanation=f"P = nRT / V = ({n} * 0.0821 * {t_k}) / {v_l} = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_stoichiometry(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        mass_g = float(params.get("mass_g", 36.0))
        molar_mass = float(params.get("molar_mass", 18.0))
        if not (1.0 <= mass_g <= 500.0 and 2.0 <= molar_mass <= 200.0):
            raise ValueError("Stoichiometry parameters out of bounded range.")
        n_val = float(sp.Rational(str(mass_g)) / sp.Rational(str(molar_mass)))
        ans = f"{n_val:.2f} mol"
        return GeneratedCandidateSpec(
            template_id="CHEM_STOICHIOMETRY_MOLES",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"How many moles are present in {mass_g} g of a substance with molar mass {molar_mass} g/mol?",
            option_a=ans,
            option_b=f"{(n_val * 2):.2f} mol",
            option_c=f"{(n_val / 2):.2f} mol",
            option_d=f"{(mass_g * molar_mass):.2f} mol",
            correct_option=OptionKey.A,
            explanation=f"n = mass / molar_mass = {mass_g} / {molar_mass} = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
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

    def _build_physics_newton(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 5))
        a = int(params.get("accel", 4))
        if not (1 <= m <= 100 and 1 <= a <= 20):
            raise ValueError("Newton second law parameters out of bounded range.")
        f_val = int(sp.Integer(m) * sp.Integer(a))
        return GeneratedCandidateSpec(
            template_id="PHYSICS_NEWTON_SECOND_LAW",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg accelerates uniformly at {a} m/s^2. What net force acts on it?",
            option_a=f"{f_val} N",
            option_b=f"{m + a} N",
            option_c=f"{f_val * 2} N",
            option_d=f"{max(1, f_val - a)} N",
            correct_option=OptionKey.A,
            explanation=f"By Newton's second law, F = m a = {m} * {a} = {f_val} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_gravitation(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 10))
        g = float(params.get("g", 9.8))
        if not (1 <= m <= 100 and 1.6 <= g <= 25.0):
            raise ValueError("Gravitation parameters out of bounded range.")
        w = round(m * g, 2)
        return GeneratedCandidateSpec(
            template_id="PHYSICS_GRAVITATION_WEIGHT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"What is the weight of a {m} kg object where local gravitational acceleration is g = {g} m/s^2?",
            option_a=f"{w:.1f} N",
            option_b=f"{m:.1f} N",
            option_c=f"{(w / 2):.1f} N",
            option_d=f"{(w + g):.1f} N",
            correct_option=OptionKey.A,
            explanation=f"Weight W = m g = {m} * {g} = {w:.1f} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_coulomb(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        q1 = int(params.get("q1_uc", 2))
        q2 = int(params.get("q2_uc", 4))
        r = float(params.get("r_m", 1.0))
        if not (1 <= q1 <= 20 and 1 <= q2 <= 20 and 0.5 <= r <= 5.0):
            raise ValueError("Coulomb law parameters out of bounded range.")
        k = 9e9
        force = (k * (q1 * 1e-6) * (q2 * 1e-6)) / (r * r)
        ans = f"{force:.3f} N"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_ELECTROSTATICS_COULOMB",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two point charges {q1} uC and {q2} uC are separated by {r} m in vacuum (k = 9 x 10^9 N·m^2/C^2). Find the electrostatic force.",
            option_a=ans,
            option_b=f"{(force / 2):.3f} N",
            option_c=f"{(force * 2):.3f} N",
            option_d=f"{(force + 0.1):.3f} N",
            correct_option=OptionKey.A,
            explanation=f"F = k q1 q2 / r^2 = {force:.3f} N.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_ap(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 3))
        d = int(params.get("d", 4))
        n = int(params.get("n", 10))
        if not (-50 <= a <= 50 and -20 <= d <= 20 and 2 <= n <= 50):
            raise ValueError("AP parameters out of bounded range.")
        an = int(sp.Integer(a) + (sp.Integer(n) - 1) * sp.Integer(d))
        d1, d2, d3 = an + d, an - d, a + n * d
        while len({an, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_AP_NTH_TERM",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Find the {n}th term of the arithmetic progression with first term a = {a} and common difference d = {d}.",
            option_a=str(an),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"a_n = a + (n - 1)d = {a} + ({n} - 1)({d}) = {an}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_trig(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        opp = int(params.get("opp", 3))
        hyp = int(params.get("hyp", 5))
        if not (1 <= opp < hyp <= 25):
            raise ValueError("Trigonometry parameters out of bounded range.")
        adj = sp.sqrt(hyp * hyp - opp * opp)
        ans = f"{adj}/{hyp}"
        return GeneratedCandidateSpec(
            template_id="MATH_TRIG_IDENTITY_CHECK",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If theta is in Quadrant I and sin(theta) = {opp}/{hyp}, what is cos(theta)?",
            option_a=ans,
            option_b=f"{opp}/{hyp}",
            option_c=f"{hyp}/{opp}",
            option_d=f"-{ans}",
            correct_option=OptionKey.A,
            explanation=f"Using sin^2 + cos^2 = 1 in Quadrant I (cos > 0): cos(theta) = sqrt(1 - ({opp}/{hyp})^2) = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_ideal_gas(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        n = float(params.get("n", 1.0))
        t_k = int(params.get("t_k", 300))
        v_l = float(params.get("v_l", 10.0))
        if not (0.5 <= n <= 10.0 and 200 <= t_k <= 600 and 1.0 <= v_l <= 50.0):
            raise ValueError("Ideal gas law parameters out of bounded range.")
        p_atm = (n * 0.0821 * t_k) / v_l
        ans = f"{p_atm:.2f} atm"
        return GeneratedCandidateSpec(
            template_id="CHEM_IDEAL_GAS_PRESSURE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"Calculate the pressure of {n} mol of an ideal gas at {t_k} K in a {v_l} L container (R = 0.0821 L·atm/(mol·K)).",
            option_a=ans,
            option_b=f"{(p_atm * 2):.2f} atm",
            option_c=f"{(p_atm / 2):.2f} atm",
            option_d=f"{(p_atm + 1.0):.2f} atm",
            correct_option=OptionKey.A,
            explanation=f"P = nRT / V = ({n} * 0.0821 * {t_k}) / {v_l} = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_ohms_law(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        v = int(params.get("voltage", 12))
        r1 = int(params.get("r1", 2))
        r2 = int(params.get("r2", 4))
        if not (2 <= v <= 120 and 1 <= r1 <= 50 and 1 <= r2 <= 50):
            raise ValueError("Ohm's law parameters out of bounded range.")
        v_s, r1_s, r2_s = sp.symbols("V R1 R2")
        cur = float((v_s / (r1_s + r2_s)).subs({v_s: v, r1_s: r1, r2_s: r2}))
        ans = f"{cur:.2f} A"
        d1 = f"{(v / r1):.2f} A"
        d2 = f"{(v / r2):.2f} A"
        d3 = f"{(cur + 1.5):.2f} A"
        if len({ans, d1, d2, d3}) < 4:
            d1 = f"{(cur + 0.5):.2f} A"
            d2 = f"{(cur + 1.0):.2f} A"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_OHMS_LAW_CIRCUIT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two resistors R1 = {r1} ohm and R2 = {r2} ohm are connected in series across a {v} V DC source. What is the circuit current?",
            option_a=ans,
            option_b=d1,
            option_c=d2,
            option_d=d3,
            correct_option=OptionKey.A,
            explanation=f"Series R_eq = {r1} + {r2} = {r1 + r2} ohm; I = V / R_eq = {v} / {r1 + r2} = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_work_energy(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 4))
        v = int(params.get("velocity", 5))
        if not (1 <= m <= 50 and 1 <= v <= 30):
            raise ValueError("Work-energy parameters out of bounded range.")
        m_s, v_s = sp.symbols("m v")
        ke = float((sp.Rational(1, 2) * m_s * v_s**2).subs({m_s: m, v_s: v}))
        ans = f"{ke:.1f} J"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_WORK_ENERGY",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg moves with speed {v} m/s. What is its kinetic energy?",
            option_a=ans,
            option_b=f"{(m * v * v):.1f} J",
            option_c=f"{(m * v):.1f} J",
            option_d=f"{(ke + 10.0):.1f} J",
            correct_option=OptionKey.A,
            explanation=f"K = (1/2) m v^2 = 0.5 * {m} * {v}^2 = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_derivative(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 2))
        b = int(params.get("b", 3))
        c = int(params.get("c", -1))
        x0 = int(params.get("x0", 2))
        if not (1 <= a <= 10 and -20 <= b <= 20 and -20 <= c <= 20 and 1 <= x0 <= 10):
            raise ValueError("Derivative parameters out of bounded range.")
        x = sp.Symbol("x")
        f = a * x**2 + b * x + c
        df = sp.diff(f, x)
        val = int(df.subs(x, x0))
        d1 = val + a
        d2 = val - 2
        d3 = int(f.subs(x, x0))
        while len({val, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_FUNCTION_DERIVATIVE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If f(x) = {a}x^2 + ({b})x + ({c}), what is the derivative f'({x0})?",
            option_a=str(val),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"f'(x) = {df}, so f'({x0}) = {val}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_newton(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 5))
        a = int(params.get("accel", 4))
        if not (1 <= m <= 100 and 1 <= a <= 20):
            raise ValueError("Newton second law parameters out of bounded range.")
        f_val = int(sp.Integer(m) * sp.Integer(a))
        return GeneratedCandidateSpec(
            template_id="PHYSICS_NEWTON_SECOND_LAW",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg accelerates uniformly at {a} m/s^2. What net force acts on it?",
            option_a=f"{f_val} N",
            option_b=f"{m + a} N",
            option_c=f"{f_val * 2} N",
            option_d=f"{max(1, f_val - a)} N",
            correct_option=OptionKey.A,
            explanation=f"By Newton's second law, F = m a = {m} * {a} = {f_val} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_gravitation(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 10))
        g = float(params.get("g", 9.8))
        if not (1 <= m <= 100 and 1.6 <= g <= 25.0):
            raise ValueError("Gravitation parameters out of bounded range.")
        w = round(m * g, 2)
        return GeneratedCandidateSpec(
            template_id="PHYSICS_GRAVITATION_WEIGHT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"What is the weight of a {m} kg object where local gravitational acceleration is g = {g} m/s^2?",
            option_a=f"{w:.1f} N",
            option_b=f"{m:.1f} N",
            option_c=f"{(w / 2):.1f} N",
            option_d=f"{(w + g):.1f} N",
            correct_option=OptionKey.A,
            explanation=f"Weight W = m g = {m} * {g} = {w:.1f} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_coulomb(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        q1 = int(params.get("q1_uc", 2))
        q2 = int(params.get("q2_uc", 4))
        r = float(params.get("r_m", 1.0))
        if not (1 <= q1 <= 20 and 1 <= q2 <= 20 and 0.5 <= r <= 5.0):
            raise ValueError("Coulomb law parameters out of bounded range.")
        k = 9e9
        force = (k * (q1 * 1e-6) * (q2 * 1e-6)) / (r * r)
        ans = f"{force:.3f} N"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_ELECTROSTATICS_COULOMB",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two point charges {q1} uC and {q2} uC are separated by {r} m in vacuum (k = 9 x 10^9 N·m^2/C^2). Find the electrostatic force.",
            option_a=ans,
            option_b=f"{(force / 2):.3f} N",
            option_c=f"{(force * 2):.3f} N",
            option_d=f"{(force + 0.1):.3f} N",
            correct_option=OptionKey.A,
            explanation=f"F = k q1 q2 / r^2 = {force:.3f} N.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_ap(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 3))
        d = int(params.get("d", 4))
        n = int(params.get("n", 10))
        if not (-50 <= a <= 50 and -20 <= d <= 20 and 2 <= n <= 50):
            raise ValueError("AP parameters out of bounded range.")
        an = int(sp.Integer(a) + (sp.Integer(n) - 1) * sp.Integer(d))
        d1, d2, d3 = an + d, an - d, a + n * d
        while len({an, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_AP_NTH_TERM",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Find the {n}th term of the arithmetic progression with first term a = {a} and common difference d = {d}.",
            option_a=str(an),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"a_n = a + (n - 1)d = {a} + ({n} - 1)({d}) = {an}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_trig(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        opp = int(params.get("opp", 3))
        hyp = int(params.get("hyp", 5))
        if not (1 <= opp < hyp <= 25):
            raise ValueError("Trigonometry parameters out of bounded range.")
        adj = sp.sqrt(hyp * hyp - opp * opp)
        ans = f"{adj}/{hyp}"
        return GeneratedCandidateSpec(
            template_id="MATH_TRIG_IDENTITY_CHECK",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If theta is in Quadrant I and sin(theta) = {opp}/{hyp}, what is cos(theta)?",
            option_a=ans,
            option_b=f"{opp}/{hyp}",
            option_c=f"{hyp}/{opp}",
            option_d=f"-{ans}",
            correct_option=OptionKey.A,
            explanation=f"Using sin^2 + cos^2 = 1 in Quadrant I (cos > 0): cos(theta) = sqrt(1 - ({opp}/{hyp})^2) = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_ideal_gas(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        n = float(params.get("n", 1.0))
        t_k = int(params.get("t_k", 300))
        v_l = float(params.get("v_l", 10.0))
        if not (0.5 <= n <= 10.0 and 200 <= t_k <= 600 and 1.0 <= v_l <= 50.0):
            raise ValueError("Ideal gas law parameters out of bounded range.")
        p_atm = (n * 0.0821 * t_k) / v_l
        ans = f"{p_atm:.2f} atm"
        return GeneratedCandidateSpec(
            template_id="CHEM_IDEAL_GAS_PRESSURE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"Calculate the pressure of {n} mol of an ideal gas at {t_k} K in a {v_l} L container (R = 0.0821 L·atm/(mol·K)).",
            option_a=ans,
            option_b=f"{(p_atm * 2):.2f} atm",
            option_c=f"{(p_atm / 2):.2f} atm",
            option_d=f"{(p_atm + 1.0):.2f} atm",
            correct_option=OptionKey.A,
            explanation=f"P = nRT / V = ({n} * 0.0821 * {t_k}) / {v_l} = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_stoichiometry(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        mass_g = float(params.get("mass_g", 36.0))
        molar_mass = float(params.get("molar_mass", 18.0))
        if not (1.0 <= mass_g <= 500.0 and 2.0 <= molar_mass <= 200.0):
            raise ValueError("Stoichiometry parameters out of bounded range.")
        n_val = float(sp.Rational(str(mass_g)) / sp.Rational(str(molar_mass)))
        ans = f"{n_val:.2f} mol"
        return GeneratedCandidateSpec(
            template_id="CHEM_STOICHIOMETRY_MOLES",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"How many moles are present in {mass_g} g of a substance with molar mass {molar_mass} g/mol?",
            option_a=ans,
            option_b=f"{(n_val * 2):.2f} mol",
            option_c=f"{(n_val / 2):.2f} mol",
            option_d=f"{(mass_g * molar_mass):.2f} mol",
            correct_option=OptionKey.A,
            explanation=f"n = mass / molar_mass = {mass_g} / {molar_mass} = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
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

    def _build_physics_newton(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 5))
        a = int(params.get("accel", 4))
        if not (1 <= m <= 100 and 1 <= a <= 20):
            raise ValueError("Newton second law parameters out of bounded range.")
        f_val = int(sp.Integer(m) * sp.Integer(a))
        return GeneratedCandidateSpec(
            template_id="PHYSICS_NEWTON_SECOND_LAW",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg accelerates uniformly at {a} m/s^2. What net force acts on it?",
            option_a=f"{f_val} N",
            option_b=f"{m + a} N",
            option_c=f"{f_val * 2} N",
            option_d=f"{max(1, f_val - a)} N",
            correct_option=OptionKey.A,
            explanation=f"By Newton's second law, F = m a = {m} * {a} = {f_val} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_gravitation(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 10))
        g = float(params.get("g", 9.8))
        if not (1 <= m <= 100 and 1.6 <= g <= 25.0):
            raise ValueError("Gravitation parameters out of bounded range.")
        w = round(m * g, 2)
        return GeneratedCandidateSpec(
            template_id="PHYSICS_GRAVITATION_WEIGHT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"What is the weight of a {m} kg object where local gravitational acceleration is g = {g} m/s^2?",
            option_a=f"{w:.1f} N",
            option_b=f"{m:.1f} N",
            option_c=f"{(w / 2):.1f} N",
            option_d=f"{(w + g):.1f} N",
            correct_option=OptionKey.A,
            explanation=f"Weight W = m g = {m} * {g} = {w:.1f} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_coulomb(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        q1 = int(params.get("q1_uc", 2))
        q2 = int(params.get("q2_uc", 4))
        r = float(params.get("r_m", 1.0))
        if not (1 <= q1 <= 20 and 1 <= q2 <= 20 and 0.5 <= r <= 5.0):
            raise ValueError("Coulomb law parameters out of bounded range.")
        k = 9e9
        force = (k * (q1 * 1e-6) * (q2 * 1e-6)) / (r * r)
        ans = f"{force:.3f} N"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_ELECTROSTATICS_COULOMB",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two point charges {q1} uC and {q2} uC are separated by {r} m in vacuum (k = 9 x 10^9 N·m^2/C^2). Find the electrostatic force.",
            option_a=ans,
            option_b=f"{(force / 2):.3f} N",
            option_c=f"{(force * 2):.3f} N",
            option_d=f"{(force + 0.1):.3f} N",
            correct_option=OptionKey.A,
            explanation=f"F = k q1 q2 / r^2 = {force:.3f} N.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_ap(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 3))
        d = int(params.get("d", 4))
        n = int(params.get("n", 10))
        if not (-50 <= a <= 50 and -20 <= d <= 20 and 2 <= n <= 50):
            raise ValueError("AP parameters out of bounded range.")
        an = int(sp.Integer(a) + (sp.Integer(n) - 1) * sp.Integer(d))
        d1, d2, d3 = an + d, an - d, a + n * d
        while len({an, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_AP_NTH_TERM",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Find the {n}th term of the arithmetic progression with first term a = {a} and common difference d = {d}.",
            option_a=str(an),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"a_n = a + (n - 1)d = {a} + ({n} - 1)({d}) = {an}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_trig(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        opp = int(params.get("opp", 3))
        hyp = int(params.get("hyp", 5))
        if not (1 <= opp < hyp <= 25):
            raise ValueError("Trigonometry parameters out of bounded range.")
        adj = sp.sqrt(hyp * hyp - opp * opp)
        ans = f"{adj}/{hyp}"
        return GeneratedCandidateSpec(
            template_id="MATH_TRIG_IDENTITY_CHECK",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If theta is in Quadrant I and sin(theta) = {opp}/{hyp}, what is cos(theta)?",
            option_a=ans,
            option_b=f"{opp}/{hyp}",
            option_c=f"{hyp}/{opp}",
            option_d=f"-{ans}",
            correct_option=OptionKey.A,
            explanation=f"Using sin^2 + cos^2 = 1 in Quadrant I (cos > 0): cos(theta) = sqrt(1 - ({opp}/{hyp})^2) = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_ideal_gas(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        n = float(params.get("n", 1.0))
        t_k = int(params.get("t_k", 300))
        v_l = float(params.get("v_l", 10.0))
        if not (0.5 <= n <= 10.0 and 200 <= t_k <= 600 and 1.0 <= v_l <= 50.0):
            raise ValueError("Ideal gas law parameters out of bounded range.")
        p_atm = (n * 0.0821 * t_k) / v_l
        ans = f"{p_atm:.2f} atm"
        return GeneratedCandidateSpec(
            template_id="CHEM_IDEAL_GAS_PRESSURE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"Calculate the pressure of {n} mol of an ideal gas at {t_k} K in a {v_l} L container (R = 0.0821 L·atm/(mol·K)).",
            option_a=ans,
            option_b=f"{(p_atm * 2):.2f} atm",
            option_c=f"{(p_atm / 2):.2f} atm",
            option_d=f"{(p_atm + 1.0):.2f} atm",
            correct_option=OptionKey.A,
            explanation=f"P = nRT / V = ({n} * 0.0821 * {t_k}) / {v_l} = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_ohms_law(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        v = int(params.get("voltage", 12))
        r1 = int(params.get("r1", 2))
        r2 = int(params.get("r2", 4))
        if not (2 <= v <= 120 and 1 <= r1 <= 50 and 1 <= r2 <= 50):
            raise ValueError("Ohm's law parameters out of bounded range.")
        v_s, r1_s, r2_s = sp.symbols("V R1 R2")
        cur = float((v_s / (r1_s + r2_s)).subs({v_s: v, r1_s: r1, r2_s: r2}))
        ans = f"{cur:.2f} A"
        d1 = f"{(v / r1):.2f} A"
        d2 = f"{(v / r2):.2f} A"
        d3 = f"{(cur + 1.5):.2f} A"
        if len({ans, d1, d2, d3}) < 4:
            d1 = f"{(cur + 0.5):.2f} A"
            d2 = f"{(cur + 1.0):.2f} A"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_OHMS_LAW_CIRCUIT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two resistors R1 = {r1} ohm and R2 = {r2} ohm are connected in series across a {v} V DC source. What is the circuit current?",
            option_a=ans,
            option_b=d1,
            option_c=d2,
            option_d=d3,
            correct_option=OptionKey.A,
            explanation=f"Series R_eq = {r1} + {r2} = {r1 + r2} ohm; I = V / R_eq = {v} / {r1 + r2} = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_work_energy(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 4))
        v = int(params.get("velocity", 5))
        if not (1 <= m <= 50 and 1 <= v <= 30):
            raise ValueError("Work-energy parameters out of bounded range.")
        m_s, v_s = sp.symbols("m v")
        ke = float((sp.Rational(1, 2) * m_s * v_s**2).subs({m_s: m, v_s: v}))
        ans = f"{ke:.1f} J"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_WORK_ENERGY",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg moves with speed {v} m/s. What is its kinetic energy?",
            option_a=ans,
            option_b=f"{(m * v * v):.1f} J",
            option_c=f"{(m * v):.1f} J",
            option_d=f"{(ke + 10.0):.1f} J",
            correct_option=OptionKey.A,
            explanation=f"K = (1/2) m v^2 = 0.5 * {m} * {v}^2 = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_derivative(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 2))
        b = int(params.get("b", 3))
        c = int(params.get("c", -1))
        x0 = int(params.get("x0", 2))
        if not (1 <= a <= 10 and -20 <= b <= 20 and -20 <= c <= 20 and 1 <= x0 <= 10):
            raise ValueError("Derivative parameters out of bounded range.")
        x = sp.Symbol("x")
        f = a * x**2 + b * x + c
        df = sp.diff(f, x)
        val = int(df.subs(x, x0))
        d1 = val + a
        d2 = val - 2
        d3 = int(f.subs(x, x0))
        while len({val, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_FUNCTION_DERIVATIVE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If f(x) = {a}x^2 + ({b})x + ({c}), what is the derivative f'({x0})?",
            option_a=str(val),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"f'(x) = {df}, so f'({x0}) = {val}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_newton(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 5))
        a = int(params.get("accel", 4))
        if not (1 <= m <= 100 and 1 <= a <= 20):
            raise ValueError("Newton second law parameters out of bounded range.")
        f_val = int(sp.Integer(m) * sp.Integer(a))
        return GeneratedCandidateSpec(
            template_id="PHYSICS_NEWTON_SECOND_LAW",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"A body of mass {m} kg accelerates uniformly at {a} m/s^2. What net force acts on it?",
            option_a=f"{f_val} N",
            option_b=f"{m + a} N",
            option_c=f"{f_val * 2} N",
            option_d=f"{max(1, f_val - a)} N",
            correct_option=OptionKey.A,
            explanation=f"By Newton's second law, F = m a = {m} * {a} = {f_val} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_gravitation(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        m = int(params.get("mass", 10))
        g = float(params.get("g", 9.8))
        if not (1 <= m <= 100 and 1.6 <= g <= 25.0):
            raise ValueError("Gravitation parameters out of bounded range.")
        w = round(m * g, 2)
        return GeneratedCandidateSpec(
            template_id="PHYSICS_GRAVITATION_WEIGHT",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"What is the weight of a {m} kg object where local gravitational acceleration is g = {g} m/s^2?",
            option_a=f"{w:.1f} N",
            option_b=f"{m:.1f} N",
            option_c=f"{(w / 2):.1f} N",
            option_d=f"{(w + g):.1f} N",
            correct_option=OptionKey.A,
            explanation=f"Weight W = m g = {m} * {g} = {w:.1f} N.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_physics_coulomb(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        q1 = int(params.get("q1_uc", 2))
        q2 = int(params.get("q2_uc", 4))
        r = float(params.get("r_m", 1.0))
        if not (1 <= q1 <= 20 and 1 <= q2 <= 20 and 0.5 <= r <= 5.0):
            raise ValueError("Coulomb law parameters out of bounded range.")
        k = 9e9
        force = (k * (q1 * 1e-6) * (q2 * 1e-6)) / (r * r)
        ans = f"{force:.3f} N"
        return GeneratedCandidateSpec(
            template_id="PHYSICS_ELECTROSTATICS_COULOMB",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Physics",
            topic_id=topic_id,
            question_text=f"Two point charges {q1} uC and {q2} uC are separated by {r} m in vacuum (k = 9 x 10^9 N·m^2/C^2). Find the electrostatic force.",
            option_a=ans,
            option_b=f"{(force / 2):.3f} N",
            option_c=f"{(force * 2):.3f} N",
            option_d=f"{(force + 0.1):.3f} N",
            correct_option=OptionKey.A,
            explanation=f"F = k q1 q2 / r^2 = {force:.3f} N.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_ap(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        a = int(params.get("a", 3))
        d = int(params.get("d", 4))
        n = int(params.get("n", 10))
        if not (-50 <= a <= 50 and -20 <= d <= 20 and 2 <= n <= 50):
            raise ValueError("AP parameters out of bounded range.")
        an = int(sp.Integer(a) + (sp.Integer(n) - 1) * sp.Integer(d))
        d1, d2, d3 = an + d, an - d, a + n * d
        while len({an, d1, d2, d3}) < 4:
            d3 += 1
        return GeneratedCandidateSpec(
            template_id="MATH_AP_NTH_TERM",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"Find the {n}th term of the arithmetic progression with first term a = {a} and common difference d = {d}.",
            option_a=str(an),
            option_b=str(d1),
            option_c=str(d2),
            option_d=str(d3),
            correct_option=OptionKey.A,
            explanation=f"a_n = a + (n - 1)d = {a} + ({n} - 1)({d}) = {an}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_math_trig(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        opp = int(params.get("opp", 3))
        hyp = int(params.get("hyp", 5))
        if not (1 <= opp < hyp <= 25):
            raise ValueError("Trigonometry parameters out of bounded range.")
        adj = sp.sqrt(hyp * hyp - opp * opp)
        ans = f"{adj}/{hyp}"
        return GeneratedCandidateSpec(
            template_id="MATH_TRIG_IDENTITY_CHECK",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="REASONING_VARIANT",
            subject="Mathematics",
            topic_id=topic_id,
            question_text=f"If theta is in Quadrant I and sin(theta) = {opp}/{hyp}, what is cos(theta)?",
            option_a=ans,
            option_b=f"{opp}/{hyp}",
            option_c=f"{hyp}/{opp}",
            option_d=f"-{ans}",
            correct_option=OptionKey.A,
            explanation=f"Using sin^2 + cos^2 = 1 in Quadrant I (cos > 0): cos(theta) = sqrt(1 - ({opp}/{hyp})^2) = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_ideal_gas(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        n = float(params.get("n", 1.0))
        t_k = int(params.get("t_k", 300))
        v_l = float(params.get("v_l", 10.0))
        if not (0.5 <= n <= 10.0 and 200 <= t_k <= 600 and 1.0 <= v_l <= 50.0):
            raise ValueError("Ideal gas law parameters out of bounded range.")
        p_atm = (n * 0.0821 * t_k) / v_l
        ans = f"{p_atm:.2f} atm"
        return GeneratedCandidateSpec(
            template_id="CHEM_IDEAL_GAS_PRESSURE",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"Calculate the pressure of {n} mol of an ideal gas at {t_k} K in a {v_l} L container (R = 0.0821 L·atm/(mol·K)).",
            option_a=ans,
            option_b=f"{(p_atm * 2):.2f} atm",
            option_c=f"{(p_atm / 2):.2f} atm",
            option_d=f"{(p_atm + 1.0):.2f} atm",
            correct_option=OptionKey.A,
            explanation=f"P = nRT / V = ({n} * 0.0821 * {t_k}) / {v_l} = {ans}.",
            internal_difficulty=QuestionDifficulty.MEDIUM,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )

    def _build_chem_stoichiometry(
        self,
        *,
        topic_id: str,
        params: Dict[str, Any],
        source_content_id: Optional[str],
        source_question_id: Optional[str],
    ) -> GeneratedCandidateSpec:
        mass_g = float(params.get("mass_g", 36.0))
        molar_mass = float(params.get("molar_mass", 18.0))
        if not (1.0 <= mass_g <= 500.0 and 2.0 <= molar_mass <= 200.0):
            raise ValueError("Stoichiometry parameters out of bounded range.")
        n_val = float(sp.Rational(str(mass_g)) / sp.Rational(str(molar_mass)))
        ans = f"{n_val:.2f} mol"
        return GeneratedCandidateSpec(
            template_id="CHEM_STOICHIOMETRY_MOLES",
            template_version=self.TEMPLATE_VERSION,
            variant_kind="NUMERICAL_VARIANT",
            subject="Chemistry",
            topic_id=topic_id,
            question_text=f"How many moles are present in {mass_g} g of a substance with molar mass {molar_mass} g/mol?",
            option_a=ans,
            option_b=f"{(n_val * 2):.2f} mol",
            option_c=f"{(n_val / 2):.2f} mol",
            option_d=f"{(mass_g * molar_mass):.2f} mol",
            correct_option=OptionKey.A,
            explanation=f"n = mass / molar_mass = {mass_g} / {molar_mass} = {ans}.",
            internal_difficulty=QuestionDifficulty.EASY,
            source_content_id=source_content_id,
            source_question_id=source_question_id,
        )


class QuestionGenerationService:
    """Validates and persists DRAFT candidate variants using QuestionQualityValidator."""

    def __init__(self, db: Session, provider: Optional[QuestionGenerationProvider] = None):
        self.db = db
        self.provider = provider or DeterministicTemplateProvider()

    @staticmethod
    def compute_template_fingerprint(template_id: str) -> str:
        import hashlib
        import json

        tmpl = TEMPLATE_REGISTRY.get(template_id)
        if not tmpl:
            raise ValueError(f"Unknown template_id '{template_id}'.")
        payload = json.dumps(
            {
                "template_id": tmpl.template_id,
                "template_version": tmpl.template_version,
                "subject": tmpl.subject,
                "chapter_hint": tmpl.chapter_hint,
                "concept_hint": tmpl.concept_hint,
                "learning_objective": tmpl.learning_objective,
                "parameter_domain": tmpl.parameter_domain,
                "supported_question_type": tmpl.supported_question_type,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def approve_template_for_practice(
        self,
        *,
        template_id: str,
        reviewer_id: str,
        template_version: Optional[str] = None,
        purpose: str = "OPERATIONAL_PRACTICE",
        notes: str = "",
    ) -> Dict[str, Any]:
        from datetime import datetime, timezone
        from backend.app.models.competitive_models import TemplateApprovalRecord

        if template_id not in TEMPLATE_REGISTRY:
            raise ValueError(f"Unknown template_id '{template_id}'.")
        tmpl = TEMPLATE_REGISTRY[template_id]
        if template_version and template_version != tmpl.template_version:
            raise ValueError(
                f"Template version mismatch for '{template_id}': expected '{tmpl.template_version}', got '{template_version}'."
            )
        if len((notes or "").strip()) < 5:
            raise ValueError("Substantive academic review notes are required for template approval.")

        fp = self.compute_template_fingerprint(template_id)
        now = datetime.now(timezone.utc)
        rec = (
            self.db.query(TemplateApprovalRecord)
            .filter(
                TemplateApprovalRecord.template_id == template_id,
                TemplateApprovalRecord.template_version == tmpl.template_version,
                TemplateApprovalRecord.purpose == purpose,
            )
            .first()
        )
        event = {
            "timestamp": now.isoformat(),
            "reviewer_id": reviewer_id,
            "review_status": "ACADEMICALLY_APPROVED",
            "content_fingerprint": fp,
            "notes": notes.strip(),
        }
        if rec:
            hist = list(rec.audit_history or [])
            hist.append(event)
            rec.content_fingerprint = fp
            rec.review_status = "ACADEMICALLY_APPROVED"
            rec.reviewer_id = reviewer_id
            rec.notes = notes.strip()
            rec.approved_at = now
            rec.audit_history = hist
        else:
            rec = TemplateApprovalRecord(
                id=str(uuid.uuid4()),
                template_id=template_id,
                template_version=tmpl.template_version,
                content_fingerprint=fp,
                purpose=purpose,
                review_status="ACADEMICALLY_APPROVED",
                reviewer_id=reviewer_id,
                notes=notes.strip(),
                approved_at=now,
                audit_history=[event],
            )
            self.db.add(rec)
        self.db.commit()
        return {
            "template_id": template_id,
            "template_version": tmpl.template_version,
            "content_fingerprint": fp,
            "purpose": purpose,
            "review_status": "ACADEMICALLY_APPROVED",
            "reviewer_id": reviewer_id,
            "approved_at": now.isoformat(),
        }

    def get_template_review_status(
        self,
        template_id: str,
        template_version: Optional[str] = None,
        purpose: str = "OPERATIONAL_PRACTICE",
    ) -> str:
        from backend.app.models.competitive_models import TemplateApprovalRecord

        tmpl = TEMPLATE_REGISTRY.get(template_id)
        if not tmpl:
            return "UNKNOWN"
        ver = template_version or tmpl.template_version
        if ver != tmpl.template_version:
            return "TEMPLATE_REGISTERED_CANDIDATE_ONLY"

        rec = (
            self.db.query(TemplateApprovalRecord)
            .filter(
                TemplateApprovalRecord.template_id == template_id,
                TemplateApprovalRecord.template_version == ver,
                TemplateApprovalRecord.purpose == purpose,
            )
            .first()
        )
        if not rec or rec.review_status != "ACADEMICALLY_APPROVED":
            return tmpl.review_status
        current_fp = self.compute_template_fingerprint(template_id)
        if rec.content_fingerprint != current_fp:
            return "TEMPLATE_INVALIDATED_CONTENT_CHANGED"
        return str(rec.review_status)

    def generate_and_stage_drafts(
        self,
        *,
        template_id: str,
        topic_id: str,
        params_list: List[Dict[str, Any]],
        source_content_id: Optional[str] = None,
        source_question_id: Optional[str] = None,
        operational_practice: bool = False,
    ) -> Dict[str, Any]:
        review_status = self.get_template_review_status(template_id)
        if operational_practice and review_status != "ACADEMICALLY_APPROVED":
            raise ValueError(
                f"Template '{template_id}' has status '{review_status}' and requires academic approval "
                "before generating student-facing operational practice items."
            )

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

    def generate_pyq_linked_candidates(
        self,
        *,
        source_question_id: str,
        template_id: str,
        params_list: List[Dict[str, Any]],
        source_content_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate 2–3 DRAFT practice variants linked to an eligible verified PYQ concept."""
        from backend.app.models.competitive_models import Question

        pyq = self.db.query(Question).filter(Question.id == source_question_id).first()
        if not pyq or pyq.eligibility_for_scoring != "ELIGIBLE_FOR_SCORING":
            raise ValueError("Source PYQ not found or not ELIGIBLE_FOR_SCORING.")

        res = self.generate_and_stage_drafts(
            template_id=template_id,
            topic_id=pyq.topic_id,
            params_list=params_list,
            source_content_id=source_content_id,
            source_question_id=pyq.id,
        )
        res["source_question_id"] = pyq.id
        res["official_pyq_label"] = False  # Never falsely label generated variants as official PYQs
        return res
