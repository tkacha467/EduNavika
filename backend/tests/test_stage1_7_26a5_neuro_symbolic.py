import pytest
from backend.app.core.config import settings
from backend.app.services.neuro_symbolic_math import (
    MathRequest,
    MathRoute,
    VerificationState,
    convert_unit,
    route_natural_question,
    solve_math_request,
    validate_and_parse_expr,
)


def test_math_feature_flag_defaults_false():
    assert settings.ENABLE_NEURO_SYMBOLIC_MATH is False


def test_question_routing():
    assert route_natural_question("differentiate x**2 + 3*x") == MathRoute.DIFFERENTIATION
    assert route_natural_question("integrate 2*x") == MathRoute.INTEGRATION
    assert route_natural_question("solve x**2 - 4") == MathRoute.EQUATION_SOLVING
    assert route_natural_question("find determinant of matrix") == MathRoute.MATRIX_OPERATION
    assert route_natural_question("convert 5 km to m") == MathRoute.UNIT_CONVERSION
    assert route_natural_question("2 + 3 * 4") == MathRoute.EXACT_ARITHMETIC
    assert route_natural_question("What is Newton's first law?") == MathRoute.CONCEPTUAL_EXPLANATION


def test_security_limits_block_attacks():
    assert validate_and_parse_expr("__import__('os').system('dir')")[1] is not None
    assert validate_and_parse_expr("2**3**4")[1] == "NESTED_EXPONENT_BLOCKED"
    assert validate_and_parse_expr("x**99")[1] == "EXPONENT_LIMIT_EXCEEDED"
    assert validate_and_parse_expr("a + b + c + d + e")[1] == "VARIABLE_LIMIT_EXCEEDED"
    assert validate_and_parse_expr("True + 1")[1] == "NON_NUMERIC_CONSTANT"
    assert validate_and_parse_expr("eval('1+1')")[1] == "DISALLOWED_FUNCTION"


def test_deterministic_solver_and_verification():
    r_arith = solve_math_request(MathRequest(MathRoute.EXACT_ARITHMETIC, "1/2 + 1/3"))
    assert r_arith.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert abs(r_arith.numeric_result - 5 / 6) < 1e-6

    r_eq = solve_math_request(MathRequest(MathRoute.EQUATION_SOLVING, "x**2 - 5*x + 6", target_variable="x"))
    assert r_eq.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert "2" in r_eq.exact_result and "3" in r_eq.exact_result

    r_trig = solve_math_request(MathRequest(MathRoute.TRIGONOMETRIC_VERIFICATION, "sin(x)**2 + cos(x)**2 - 1"))
    assert r_trig.verification_state == VerificationState.SYMBOLICALLY_VERIFIED

    r_diff = solve_math_request(MathRequest(MathRoute.DIFFERENTIATION, "x**3 + 2*x", target_variable="x"))
    assert r_diff.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert r_diff.exact_result == "3*x**2 + 2"

    r_int = solve_math_request(MathRequest(MathRoute.INTEGRATION, "3*x**2", target_variable="x"))
    assert r_int.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert "x**3" in r_int.exact_result

    r_lim = solve_math_request(MathRequest(MathRoute.LIMIT_EVALUATION, "sin(x)/x", target_variable="x", limit_point="0"))
    assert r_lim.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert r_lim.exact_result == "1"

    r_mat = solve_math_request(MathRequest(MathRoute.MATRIX_OPERATION, matrix_a=[[1, 2], [3, 4]], matrix_op="det"))
    assert r_mat.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert r_mat.exact_result == "-2"

    r_big = solve_math_request(MathRequest(MathRoute.MATRIX_OPERATION, matrix_a=[[1] * 5] * 5, matrix_op="det"))
    assert r_big.verification_state == VerificationState.VERIFICATION_UNAVAILABLE

    r_eqv = solve_math_request(MathRequest(MathRoute.ANSWER_EQUIVALENCE, "(x+1)**2", supplied_answer="x**2 + 2*x + 1"))
    assert r_eqv.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert r_eqv.exact_result == "True"


def test_formulas_and_units():
    f_ok = solve_math_request(MathRequest(MathRoute.SCIENTIFIC_FORMULA_SUBSTITUTION, formula_id="PHY_NEWTON_2", variables={"m": 5, "a": 4}))
    assert f_ok.verification_state == VerificationState.CONDITIONALLY_VERIFIED
    assert f_ok.numeric_result == 20.0
    assert f_ok.units == "N"
    assert f_ok.formula_verification_status == "PENDING_HUMAN_REVIEW"

    f_dom = solve_math_request(MathRequest(MathRoute.SCIENTIFIC_FORMULA_SUBSTITUTION, formula_id="CHEM_MOLARITY", variables={"n": 1, "V": 0}))
    assert f_dom.verification_state == VerificationState.VERIFICATION_FAILED

    u_ok = convert_unit(5, "km", "m")
    assert u_ok.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert u_ok.numeric_result == 5000.0

    u_bad = convert_unit(5, "kg", "m")
    assert u_bad.verification_state == VerificationState.VERIFICATION_FAILED
