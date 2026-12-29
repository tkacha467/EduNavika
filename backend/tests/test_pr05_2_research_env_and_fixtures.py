"""
PR-05.2 — Research Environment, Optional Dependency & Fixture Availability Tests.

Covers:
1. Optional joblib unavailable -> ResearchInferenceService returns MODEL_UNAVAILABLE cleanly.
2. Optional joblib available (mocked) -> checksum-verified artifact loads normally.
3. Corrupt/tampered artifact (SHA-256 mismatch) -> rejected even when joblib is available.
4. Non-ImportError exception inside joblib.load() -> NOT silently swallowed.
5. Missing research bank fixture in optional mode -> pytest.skip.
6. Missing research bank fixture in required mode -> FileNotFoundError.
7. Invalid research bank fixture schema -> ValueError.
8. Normal FastAPI startup/health works without optional research dependencies.
"""

from __future__ import annotations

import hashlib
import json
import sys
import types
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.domain.prediction.research_inference_service import (
    ApplicabilityState,
    MODEL_A_FEATURES,
    RegisteredModelSpec,
    ResearchInferenceService,
)
from backend.tests.test_ed_pilot_03_telemetry_and_bank import validate_ed_pilot_03_research_bank


def _sample_model_a_features() -> dict:
    return {
        "prior_skill_attempts": 5,
        "prior_skill_correct": 3,
        "prior_skill_incorrect": 2,
        "prior_skill_accuracy": 0.6,
        "prior_skill_accuracy_is_missing": 0,
        "prior_skill_ewma_accuracy": 0.62,
        "prior_skill_hint_count": 1,
        "prior_skill_hint_rate": 0.2,
        "prior_mean_response_time_ms": 3200.0,
        "prior_rt_is_missing": 0,
        "steps_since_last_skill_practice": 4,
        "prior_global_attempts": 20,
        "prior_global_accuracy": 0.7,
    }


def _make_dummy_artifact(tmp_path: Path, payload: bytes = b"dummy-model-bytes") -> tuple[RegisteredModelSpec, str]:
    art = tmp_path / "dummy.joblib"
    art.write_bytes(payload)
    sha = hashlib.sha256(payload).hexdigest()
    spec = RegisteredModelSpec(
        model_id="test_model_a_v1",
        task_name="test_task",
        schema_version="1.0.0",
        artifact_rel_path="dummy.joblib",
        expected_sha256=sha,
        required_features=list(MODEL_A_FEATURES),
    )
    return spec, sha


def test_pr052_joblib_unavailable_returns_model_unavailable(tmp_path):
    spec, _ = _make_dummy_artifact(tmp_path)
    svc = ResearchInferenceService(repo_root=tmp_path)

    with patch.dict("backend.app.domain.prediction.research_inference_service.RESEARCH_MODEL_REGISTRY", {"test_model_a_v1": spec}):
        real_import = __import__

        def _block_joblib(name, *args, **kwargs):
            if name == "joblib":
                raise ImportError("No module named 'joblib'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=_block_joblib):
            res = svc.predict("test_model_a_v1", _sample_model_a_features())

    assert res.applicability_status == ApplicabilityState.MODEL_UNAVAILABLE
    assert res.probability_incorrect is None


def test_pr052_joblib_available_loads_verified_artifact(tmp_path):
    spec, _ = _make_dummy_artifact(tmp_path)
    svc = ResearchInferenceService(repo_root=tmp_path)

    fake_model = object()
    fake_joblib = types.SimpleNamespace(load=lambda _p: fake_model)
    with patch.dict(sys.modules, {"joblib": fake_joblib}):
        loaded = svc._load_verified_model(spec)
    assert loaded is fake_model


def test_pr052_corrupt_artifact_rejected_even_with_joblib_available(tmp_path):
    spec, _ = _make_dummy_artifact(tmp_path, payload=b"expected-bytes")
    # Tamper with artifact bytes after spec checksum was computed
    (tmp_path / "dummy.joblib").write_bytes(b"corrupted-bytes")
    svc = ResearchInferenceService(repo_root=tmp_path)

    called = {"count": 0}

    def _fail_if_called(_p):
        called["count"] += 1
        return object()

    fake_joblib = types.SimpleNamespace(load=_fail_if_called)
    with patch.dict(sys.modules, {"joblib": fake_joblib}):
        loaded = svc._load_verified_model(spec)
    assert loaded is None
    assert called["count"] == 0


def test_pr052_non_import_error_in_joblib_load_is_not_swallowed(tmp_path):
    spec, _ = _make_dummy_artifact(tmp_path)
    svc = ResearchInferenceService(repo_root=tmp_path)

    def _boom(_p):
        raise RuntimeError("corrupt pickle payload")

    fake_joblib = types.SimpleNamespace(load=_boom)
    with patch.dict(sys.modules, {"joblib": fake_joblib}):
        with pytest.raises(RuntimeError, match="corrupt pickle payload"):
            svc._load_verified_model(spec)


def test_pr052_missing_fixture_optional_skips_and_required_fails(tmp_path):
    missing_path = tmp_path / "ed_pilot_03_research_bank.json"

    with pytest.raises(pytest.skip.Exception):
        validate_ed_pilot_03_research_bank(missing_path, required=False)

    with pytest.raises(FileNotFoundError, match="ED-PILOT-03 research bank artifact missing"):
        validate_ed_pilot_03_research_bank(missing_path, required=True)


def test_pr052_invalid_fixture_schema_raises_value_error(tmp_path):
    bad_path = tmp_path / "bad_bank.json"
    bad_path.write_text(json.dumps({"status": "DRAFT"}), encoding="utf-8")

    with pytest.raises(ValueError, match="missing required keys"):
        validate_ed_pilot_03_research_bank(bad_path, required=True)


def test_pr052_fastapi_health_works_without_optional_research_deps(client):
    res = client.get("/health")
    assert res.status_code == 200
