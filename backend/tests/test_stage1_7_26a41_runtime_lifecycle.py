import pytest
from backend.app.services.grounded_tutor_service import safe_eval_math_expression
from backend.app.services.ollama_lifecycle import (
    CentralResourceGovernor,
    OllamaLifecycleManager,
)


def test_lifecycle_manager_blocks_non_loopback_url():
    with pytest.raises(ValueError, match="NON_LOCAL_OLLAMA_URL_BLOCKED"):
        OllamaLifecycleManager(base_url="http://example.com:11434")


def test_resource_governor_enforces_ram_threshold_and_releases_slot():
    low = CentralResourceGovernor(min_free_ram_gb=1.0, ram_probe=lambda: 0.56)
    dec = low.check_admission()
    assert dec["admitted"] is False
    assert "INSUFFICIENT_RAM" in dec["reason"]

    ok_gov = CentralResourceGovernor(min_free_ram_gb=1.0, ram_probe=lambda: 6.0)
    with ok_gov.acquire_generation_slot() as slot:
        assert slot["admitted"] is True
    assert ok_gov._active == 0


def test_safe_math_expression_dos_limits():
    ok, val, err = safe_eval_math_expression("3 * 4 + 5")
    assert ok is True and val == "17" and err is None

    bad_exp, _, exp_err = safe_eval_math_expression("2 ** 9999")
    assert bad_exp is False and exp_err == "EXPONENT_LIMIT_EXCEEDED"

    bad_mag, _, mag_err = safe_eval_math_expression("1000000000000 + 1")
    assert bad_mag is False and mag_err == "NUMERIC_MAGNITUDE_LIMIT_EXCEEDED"

    bad_depth, _, dep_err = safe_eval_math_expression("(((((((((1+1)+1)+1)+1)+1)+1)+1)+1)+1)")
    assert bad_depth is False and dep_err == "AST_DEPTH_LIMIT_EXCEEDED"

    bad_bool, _, bool_err = safe_eval_math_expression("True + 1")
    assert bad_bool is False and bool_err == "NON_NUMERIC_CONSTANT"
