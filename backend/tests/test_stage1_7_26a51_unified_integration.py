import pytest
from backend.app.core.config import settings
from backend.app.services.grounded_copilot_adapter import handle_grounded_copilot_ask
from backend.app.services.isolated_math_worker import run_math_isolated
from backend.app.services.neuro_symbolic_math import MathRequest, MathRoute, VerificationState, solve_math_request


def test_both_feature_flags_default_false():
    assert settings.ENABLE_GROUNDED_TUTOR_V2 is False
    assert settings.ENABLE_NEURO_SYMBOLIC_MATH is False


def test_isolated_worker_computes_deterministically():
    res = run_math_isolated(MathRequest(MathRoute.EXACT_ARITHMETIC, "2**6 + 3*4"), timeout_s=5.0)
    assert res.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert res.exact_result == "76"


def test_unified_adapter_routes_arithmetic_without_llm(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_NEURO_SYMBOLIC_MATH", True)
    res = handle_grounded_copilot_ask(prompt="2 + 3 * 4")
    assert res["question_route"] == "EXACT_ARITHMETIC"
    assert res["exact_math_result"] == "14"
    assert res["math_verification_state"] == "SYMBOLICALLY_VERIFIED"
    assert res["llm_used"] is False


def test_domain_and_singular_matrix_handling():
    r_zero = solve_math_request(MathRequest(MathRoute.EXACT_ARITHMETIC, "1/0"))
    assert r_zero.verification_state == VerificationState.VERIFICATION_FAILED

    r_sing = solve_math_request(MathRequest(MathRoute.MATRIX_OPERATION, matrix_a=[[1, 2], [2, 4]], matrix_op="det"))
    assert r_sing.verification_state == VerificationState.SYMBOLICALLY_VERIFIED
    assert r_sing.exact_result == "0"

    r_nonsq = solve_math_request(MathRequest(MathRoute.MATRIX_OPERATION, matrix_a=[[1, 2, 3], [4, 5, 6]], matrix_op="det"))
    assert r_nonsq.verification_state == VerificationState.VERIFICATION_FAILED


def test_h40_empty_ambiguous_and_unsupported_semantics():
    r_amb = solve_math_request(MathRequest(MathRoute.AMBIGUOUS_QUESTION, ""))
    assert r_amb.verification_state == VerificationState.VERIFICATION_UNAVAILABLE
    assert r_amb.error == "AMBIGUOUS_QUESTION"

    r_uns = solve_math_request(MathRequest(MathRoute.UNSUPPORTED_QUESTION, "something"))
    assert r_uns.verification_state == VerificationState.VERIFICATION_UNAVAILABLE
    assert r_uns.error == "UNSUPPORTED_QUESTION"
