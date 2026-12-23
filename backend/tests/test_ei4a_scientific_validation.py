"""
EI-4A Focused Verification Tests: Scientific MCQ Validation & Quality Assurance Engine.

Covers:
- Answer-explanation consistency (including actual EI-2G Chemistry defect)
- Answer leakage detection (including actual EI-2G Mathematics proof-style leak)
- Positive EI-2G Physics numerical & SymPy-verified fixture
- Distractor exclusivity (duplicate, ambiguous, mathematically equivalent options)
- Unsafe SymPy expression blocking & unsupported claim detection
- Subject-specific rules: Physics invalid/missing unit, Chemistry multi-correct risk,
  Mathematics missing symbolic check, Biology low source grounding
- Integration through TextbookRAGService.generate_grounded_draft_mcq()
"""

from __future__ import annotations

import json

from backend.app.domain.enums import QuestionStatus
from backend.app.services.question_quality_service import QuestionQualityValidator
from backend.app.services.textbook_rag_service import chunk_textbook_passage, generate_grounded_draft_mcq


def test_ei4a_ei2g_chemistry_defect_explanation_supports_wrong_option():
    source_text = (
        "Redox reactions involve simultaneous oxidation and reduction. "
        "Processes such as the manufacturing of caustic soda, extraction of metals, "
        "and operation of a dry battery fall within the purview of redox processes."
    )
    res = QuestionQualityValidator.validate_scientific_quality(
        question_text="According to the passage, which of the following processes relies on redox reactions?",
        option_a="Measuring the density of a liquid using a graduated cylinder.",
        option_b="The production of caustic soda in a chemical manufacturing plant.",
        option_c="The operation of a dry battery.",
        option_d="Determining the melting point of a solid compound.",
        correct_option="C",
        explanation=(
            "The passage explicitly states that the manufacturing of caustic soda is a process "
            "that falls within the purview of redox processes. This demonstrates the practical "
            "application of redox reactions in a specific industrial setting."
        ),
        subject_code="CHE11",
        source_text=source_text,
    )
    assert res.outcome == "VALIDATION_FAILED"
    assert "EXPLANATION_SUPPORTS_DIFFERENT_OPTION:B" in res.errors
    assert any(w.startswith("CHEMISTRY_MULTIPLE_CORRECT_RISK:") for w in res.warnings)


def test_ei4a_ei2g_mathematics_defect_proof_style_answer_leak():
    source_text = (
        "Let S be the sum, P the product and R the sum of reciprocals of n terms in a G.P. "
        "Then P^2 * R^n = S^n."
    )
    res = QuestionQualityValidator.validate_scientific_quality(
        question_text="Let S be the sum, P the product and R the sum of reciprocals of n terms in a G.P. Prove that P²Rn = Sⁿ.",
        option_a="P²Rn = S²n",
        option_b="P²Rn = Sⁿ/2",
        option_c="P²Rn = Sⁿ",
        option_d="P²Rn = Sⁿ + Rn",
        correct_option="C",
        explanation=(
            "The passage states that P²Rn = Sⁿ. This option directly reflects the given equation "
            "derived from the properties of a Geometric Progression's sum and product of terms."
        ),
        subject_code="MAT11",
        source_text=source_text,
    )
    assert res.outcome == "VALIDATION_FAILED"
    assert "PROOF_STYLE_ANSWER_LEAK" in res.errors
    assert "ANSWER_LEAKED_IN_STEM" in res.errors
    assert "MATHEMATICS_SYMBOLIC_CHECK_NOT_PROVIDED" in res.warnings


def test_ei4a_ei2g_physics_verified_positive_fixture():
    source_text = (
        "For uniform acceleration a, final velocity v = u + a*t connects initial velocity u, "
        "acceleration a, and time t."
    )
    res = QuestionQualityValidator.validate_scientific_quality(
        question_text=(
            "An object is uniformly accelerating from rest. After 2 seconds, its velocity is 18 m/s. "
            "Using the appropriate kinematic equation, what is the object's acceleration?"
        ),
        option_a="3.6 m/s²",
        option_b="6 m/s²",
        option_c="9 m/s²",
        option_d="18 m/s²",
        correct_option="C",
        explanation=(
            "The kinematic equation v = u + at is applicable here, where v is final velocity, "
            "u is initial velocity (0 m/s), a is acceleration, and t is time. Substituting the "
            "given values (v = 18 m/s, u = 0 m/s, t = 2 s), we solve for 'a' to get 9 m/s²."
        ),
        subject_code="PHY11",
        source_text=source_text,
        math_check_expression="0 + 9*2 == 18",
    )
    assert res.outcome == "VALIDATION_PASSED"
    assert res.errors == []
    assert res.warnings == []
    assert res.checks["sympy_check"]["valid"] is True


def test_ei4a_equivalent_options_detected():
    # Pure numeric fractions vs decimals
    res_frac = QuestionQualityValidator.validate_scientific_quality(
        question_text="What is the probability of getting heads on a fair coin?",
        option_a="1/2",
        option_b="0.5",
        option_c="1/3",
        option_d="1/4",
        correct_option="A",
        explanation="A fair coin has 1/2 probability of landing heads.",
        subject_code="MAT11",
        math_check_expression="1/2 == 0.5",
    )
    assert res_frac.outcome == "VALIDATION_FAILED"
    assert "MATHEMATICALLY_EQUIVALENT_OPTIONS:A=B" in res_frac.errors

    # Numeric with normalized units (9.0 m/s² vs 9 m/s^2)
    res_unit = QuestionQualityValidator.validate_scientific_quality(
        question_text="Calculate the acceleration of the body.",
        option_a="9.0 m/s²",
        option_b="9 m/s^2",
        option_c="3 m/s²",
        option_d="6 m/s²",
        correct_option="A",
        explanation="The acceleration is 9 m/s².",
        subject_code="PHY11",
        math_check_expression="18/2 == 9",
    )
    assert res_unit.outcome == "VALIDATION_FAILED"
    assert "MATHEMATICALLY_EQUIVALENT_OPTIONS:A=B" in res_unit.errors


def test_ei4a_duplicate_ambiguous_unsupported_and_unsafe_sympy():
    res = QuestionQualityValidator.validate_scientific_quality(
        question_text="Which statement cannot be determined from the passage?",
        option_a="Force equals mass times acceleration",
        option_b="force equals mass times acceleration",
        option_c="All of the above",
        option_d="Momentum is conserved",
        correct_option="A",
        explanation="This cannot be determined from the passage.",
        subject_code="PHY11",
        math_check_expression="__import__('os').system('echo bad') == 0",
    )
    assert res.outcome == "VALIDATION_FAILED"
    assert "DUPLICATE_OPTIONS" in res.errors
    assert "AMBIGUOUS_OPTION" in res.errors
    assert "UNSUPPORTED_CLAIM_OR_INSUFFICIENT_SOURCE" in res.errors
    assert any("UNSAFE_EXPRESSION_BLOCKED" in err for err in res.errors)


def test_ei4a_physics_invalid_and_missing_units():
    # Invalid unit -> VALIDATION_FAILED
    bad_unit = QuestionQualityValidator.validate_scientific_quality(
        question_text="An object accelerates from rest to 18 m/s in 2 s. What is the acceleration?",
        option_a="9 kg",
        option_b="6 kg",
        option_c="3 kg",
        option_d="12 kg",
        correct_option="A",
        explanation="Acceleration is 9 kg.",
        subject_code="PHY11",
        math_check_expression="18/2 == 9",
    )
    assert bad_unit.outcome == "VALIDATION_FAILED"
    assert "PHYSICS_INVALID_UNIT:acceleration:kg" in bad_unit.errors

    # Missing unit -> NEEDS_EXPERT_REVIEW
    missing_unit = QuestionQualityValidator.validate_scientific_quality(
        question_text="An object accelerates from rest to 18 m/s in 2 s. What is the acceleration?",
        option_a="9",
        option_b="6",
        option_c="3",
        option_d="12",
        correct_option="A",
        explanation="Using v = u + at, acceleration is 9.",
        subject_code="PHY11",
        math_check_expression="18/2 == 9",
    )
    assert missing_unit.outcome == "NEEDS_EXPERT_REVIEW"
    assert missing_unit.errors == []
    assert "PHYSICS_MISSING_UNIT:acceleration" in missing_unit.warnings


def test_ei4a_subject_warnings_chemistry_math_biology():
    # Chemistry multi-correct risk (no hard error) -> NEEDS_EXPERT_REVIEW
    che = QuestionQualityValidator.validate_scientific_quality(
        question_text="Which industrial example illustrates a redox process?",
        option_a="Manufacturing caustic soda",
        option_b="Dry battery operation",
        option_c="Cutting paper sheets",
        option_d="Folding aluminum foil",
        correct_option="A",
        explanation="Manufacturing caustic soda is explicitly listed as a redox process.",
        subject_code="CHE11",
        source_text="Manufacturing caustic soda and dry battery operation involve redox processes.",
    )
    assert che.outcome == "NEEDS_EXPERT_REVIEW"
    assert che.errors == []
    assert any(w.startswith("CHEMISTRY_MULTIPLE_CORRECT_RISK:") for w in che.warnings)

    # Mathematics missing symbolic check -> NEEDS_EXPERT_REVIEW
    mat = QuestionQualityValidator.validate_scientific_quality(
        question_text="Which sequence has a constant ratio between consecutive terms?",
        option_a="Geometric progression",
        option_b="Arithmetic progression",
        option_c="Harmonic progression",
        option_d="Prime sequence",
        correct_option="A",
        explanation="A geometric progression has a constant common ratio between consecutive terms.",
        subject_code="MAT11",
        source_text="A geometric progression has a constant ratio between consecutive terms.",
    )
    assert mat.outcome == "NEEDS_EXPERT_REVIEW"
    assert "MATHEMATICS_SYMBOLIC_CHECK_NOT_PROVIDED" in mat.warnings

    # Biology low source grounding -> NEEDS_EXPERT_REVIEW (1 overlapping token passes relevance gate but flags low grounding)
    bio = QuestionQualityValidator.validate_scientific_quality(
        question_text="Which molecule carries genetic instructions in most organisms?",
        option_a="DNA",
        option_b="Glycogen",
        option_c="Chitin",
        option_d="Starch",
        correct_option="A",
        explanation="DNA carries genetic instructions inside the nucleus of cells.",
        subject_code="BIO11",
        source_text="Mitosis produces two genetically identical daughter cells.",
    )
    assert bio.outcome == "NEEDS_EXPERT_REVIEW"
    assert "BIOLOGY_LOW_SOURCE_GROUNDING" in bio.warnings


def test_ei4a_rag_integration_surfaces_review_and_reject_outcomes():
    chem_chunk = chunk_textbook_passage(
        text=(
            "Redox reactions involve simultaneous oxidation and reduction. "
            "Manufacturing of caustic soda and operation of a dry battery involve redox processes."
        ),
        standard_grade=11,
        subject_code="CHE11",
        chapter_id="ch-che-8",
        chapter_title="Redox Reactions",
        topic_id="t-che-8-1",
        topic_title="Applications of Redox",
        verification_status="EXTRACTED_NO_CORRUPTION_DETECTED",
    )[0]

    # 1. Defect rejected via generate_grounded_draft_mcq
    bad_payload = json.dumps(
        {
            "question_text": "According to the passage, which process relies on redox reactions?",
            "option_a": "Measuring liquid density.",
            "option_b": "Manufacturing of caustic soda.",
            "option_c": "Operation of a dry battery.",
            "option_d": "Determining melting point.",
            "correct_option": "C",
            "explanation": "The passage explicitly states that manufacturing of caustic soda relies on redox processes.",
            "concept_title": "Applications of Redox",
            "math_check_expression": None,
        }
    )
    rej = generate_grounded_draft_mcq(
        chunk=chem_chunk,
        intended_difficulty="DEVELOPING",
        llm_runner=lambda _s, _u, _m, _e: bad_payload,
    )
    assert rej["status"] == "REJECTED_VALIDATION"
    assert rej["validation_outcome"] == "VALIDATION_FAILED"
    assert "EXPLANATION_SUPPORTS_DIFFERENT_OPTION:B" in rej["errors"]
    assert rej.get("formal_assessment_eligible", False) is False

    # 2. Multi-correct warning surfaces NEEDS_EXPERT_REVIEW, remains DRAFT & ineligible
    warn_payload = json.dumps(
        {
            "question_text": "Which industrial example involves redox processes?",
            "option_a": "Manufacturing of caustic soda",
            "option_b": "Operation of a dry battery",
            "option_c": "Cutting dry paper",
            "option_d": "Bending a wooden stick",
            "correct_option": "A",
            "explanation": "Manufacturing of caustic soda involves redox processes.",
            "concept_title": "Applications of Redox",
            "math_check_expression": None,
        }
    )
    rev = generate_grounded_draft_mcq(
        chunk=chem_chunk,
        intended_difficulty="DEVELOPING",
        llm_runner=lambda _s, _u, _m, _e: warn_payload,
    )
    assert rev["status"] == "NEEDS_EXPERT_REVIEW"
    assert rev["validation_outcome"] == "NEEDS_EXPERT_REVIEW"
    assert rev["question_status"] == QuestionStatus.DRAFT.value
    assert rev["formal_assessment_eligible"] is False
    assert any(w.startswith("CHEMISTRY_MULTIPLE_CORRECT_RISK:") for w in rev["warnings"])
