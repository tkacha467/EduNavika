"""MAC-02 Cross-platform runtime safety, process isolation, and AI provider regression tests."""

from __future__ import annotations

import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import pytest

from backend.app.core.config import Settings
from backend.app.services.learning_copilot_service import (
    detect_ollama_provider,
    get_available_ram_gb,
    get_memory_summary_gb,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VALID_SECRET = "mac02-test-secret-key-at-least-32-chars!"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_development_cors_includes_3001_and_prod_fails_closed() -> None:
    dev = Settings(ENV="development", SECRET_KEY=VALID_SECRET)
    assert "http://localhost:3001" in dev.BACKEND_CORS_ORIGINS
    assert "http://127.0.0.1:3001" in dev.BACKEND_CORS_ORIGINS

    prod = Settings(
        ENV="production",
        SECRET_KEY=VALID_SECRET,
        DATABASE_URL="postgresql+psycopg://u:p@db.internal:5432/edunavika",
    )
    assert prod.BACKEND_CORS_ORIGINS == []


def test_model_path_resolution_macos_relative_and_windows_compat() -> None:
    rel = Settings(
        ENV="development",
        SECRET_KEY=VALID_SECRET,
        EDUNAVIKA_LOCAL_MODEL_PATH="models/qwen2.5-0.5b-instruct-q4_k_m.gguf",
    )
    resolved = Path(rel.EDUNAVIKA_LOCAL_MODEL_PATH)
    assert resolved.is_absolute()
    assert resolved == (REPO_ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf").resolve()

    win = Settings(
        ENV="development",
        SECRET_KEY=VALID_SECRET,
        EDUNAVIKA_LOCAL_MODEL_PATH=r"D:\EduNavika\models\qwen2.5-0.5b-instruct-q4_k_m.gguf",
    )
    assert "qwen2.5-0.5b-instruct-q4_k_m.gguf" in win.EDUNAVIKA_LOCAL_MODEL_PATH


def test_available_memory_detection_distinguishes_total_and_available() -> None:
    summary = get_memory_summary_gb()
    avail = get_available_ram_gb()
    if sys.platform == "darwin":
        assert summary["total_gb"] is not None and summary["total_gb"] > 0
        assert summary["available_gb"] is not None and summary["available_gb"] > 0
        assert avail is not None and avail > 0
        assert summary["total_gb"] >= summary["available_gb"]


def test_missing_ollama_model_fails_closed_without_download() -> None:
    res = detect_ollama_provider(model_name="edunavika-nonexistent-model:0.5b")
    assert res["available"] is False
    assert res["reason"] in {"OLLAMA_MODEL_NOT_INSTALLED", "OLLAMA_UNREACHABLE: URLError"} or str(
        res["reason"]
    ).startswith("OLLAMA_UNREACHABLE")


def test_protected_databases_rejected_by_dev_demo_fixtures() -> None:
    for db_url in (
        "sqlite:///./edunavika.db",
        "sqlite:///./data/edunavika_runtime.db",
        "sqlite:///./data/recovery/validated/nl03r/ce3b_staging_reconstructed.db",
        "sqlite:///./data/recovery/validated/nl_validate/ce3b_staging_work.db",
    ):
        with pytest.raises(ValueError, match="protected"):
            Settings(
                ENV="demo",
                SECRET_KEY=VALID_SECRET,
                DATABASE_URL=db_url,
                ALLOW_DEV_DEMO_FIXTURES=True,
            )


@pytest.mark.skipif(os.name == "nt", reason="macOS/POSIX shell launcher tests")
def test_launcher_rejects_occupied_port_without_killing_owner(tmp_path: Path) -> None:
    port_be = _free_port()
    port_fe = _free_port()
    runtime_dir = tmp_path / "runtime"
    runtime_dir.mkdir()

    # Harmless disposable listener occupying port_be
    dummy = subprocess.Popen(
        [sys.executable, "-c", f"import socket, time; s=socket.socket(); s.bind(('127.0.0.1', {port_be})); s.listen(1); time.sleep(15)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(0.3)
        env = os.environ.copy()
        env.update(
            {
                "EDUNAVIKA_PYTHON": sys.executable,
                "EDUNAVIKA_BACKEND_PORT": str(port_be),
                "EDUNAVIKA_FRONTEND_PORT": str(port_fe),
                "EDUNAVIKA_RUNTIME_DIR": str(runtime_dir),
                "EDUNAVIKA_NO_BROWSER": "1",
            }
        )
        proc = subprocess.run(
            ["bash", str(REPO_ROOT / "run_edunavika.command"), "--no-wait"],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        assert proc.returncode != 0
        assert "already in use" in (proc.stdout + proc.stderr)
        # Disposable process must still be alive
        assert dummy.poll() is None
    finally:
        dummy.terminate()
        dummy.wait(timeout=5)


@pytest.mark.skipif(os.name == "nt", reason="macOS/POSIX shell stopper tests")
def test_stopper_handles_stale_pid_and_preserves_unrelated_process(tmp_path: Path) -> None:
    runtime_dir = tmp_path / "runtime"
    runtime_dir.mkdir()

    # 1. Stale PID file (non-existent PID)
    stale_pid = runtime_dir / "backend.pid"
    stale_pid.write_text(f"pid=999999\nrole=backend\nport=8001\nrepo={REPO_ROOT}\nmarker=uvicorn\n")

    # 2. Harmless unrelated disposable process whose PID is wrongly placed in frontend.pid
    unrelated = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(15)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        mismatch_pid = runtime_dir / "frontend.pid"
        mismatch_pid.write_text(
            f"pid={unrelated.pid}\nrole=frontend\nport=3001\nrepo={REPO_ROOT}\nmarker=vite\n"
        )

        env = os.environ.copy()
        env["EDUNAVIKA_RUNTIME_DIR"] = str(runtime_dir)
        res = subprocess.run(
            ["bash", str(REPO_ROOT / "stop_edunavika.command")],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        assert res.returncode == 0
        assert not stale_pid.exists()
        assert not mismatch_pid.exists()
        # Unrelated process MUST survive!
        assert unrelated.poll() is None
    finally:
        unrelated.terminate()
        unrelated.wait(timeout=5)
