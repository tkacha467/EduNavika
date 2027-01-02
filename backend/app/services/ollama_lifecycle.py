from contextlib import contextmanager
import json
import os
import subprocess
import threading
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import urlparse
import urllib.request
from backend.app.services.learning_copilot_service import get_available_ram_gb

MIN_AVAILABLE_RAM_GB = 1.0


def _validate_loopback(url: str) -> str:
    base = url.rstrip("/")
    parsed = urlparse(base)
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("NON_LOCAL_OLLAMA_URL_BLOCKED")
    return base


def sample_runtime_memory_mb(python_pid: Optional[int] = None) -> Dict[str, Any]:
    pid = python_pid or os.getpid()
    ps_script = (
        f"$py=Get-Process -Id {pid} -ErrorAction SilentlyContinue;"
        "$ol=Get-Process -Name '*ollama*' -ErrorAction SilentlyContinue;"
        "$ol_ws=($ol|Measure-Object -Property WorkingSet64 -Sum).Sum;"
        "$ol_priv=($ol|Measure-Object -Property PrivateMemorySize64 -Sum).Sum;"
        "$ol_cnt=($ol|Measure-Object).Count;"
        "$os=Get-CimInstance Win32_OperatingSystem;"
        "\"$($py.WorkingSet64),$($py.PrivateMemorySize64),$ol_ws,$ol_priv,$ol_cnt,$($os.FreePhysicalMemory)\""
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps_script],
            text=True,
            timeout=6,
        ).strip()
        parts = out.split(",")
        py_ws = int(parts[0] or 0)
        py_priv = int(parts[1] or 0)
        ol_ws = int(parts[2] or 0)
        ol_priv = int(parts[3] or 0)
        ol_cnt = int(parts[4] or 0)
        free_kb = int(parts[5] or 0)
        return {
            "python_pid": pid,
            "python_ws_mb": round(py_ws / 1048576, 2),
            "python_private_mb": round(py_priv / 1048576, 2),
            "ollama_process_count": ol_cnt,
            "ollama_ws_mb": round(ol_ws / 1048576, 2),
            "ollama_private_mb": round(ol_priv / 1048576, 2),
            "system_free_ram_gb": round(free_kb / 1048576, 2),
        }
    except Exception:
        return {
            "python_pid": pid,
            "python_ws_mb": None,
            "python_private_mb": None,
            "ollama_process_count": None,
            "ollama_ws_mb": None,
            "ollama_private_mb": None,
            "system_free_ram_gb": get_available_ram_gb(),
        }


class OllamaLifecycleManager:
    def __init__(self, base_url: Optional[str] = None, default_keep_alive: str = "120s"):
        self.base_url = _validate_loopback(base_url or os.getenv("EDUNAVIKA_OLLAMA_URL", "http://127.0.0.1:11434"))
        self.default_keep_alive = default_keep_alive

    def list_installed_models(self, timeout_s: float = 5.0) -> List[str]:
        req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [str(m.get("name")) for m in data.get("models", []) if m.get("name")]

    def list_resident_models(self, timeout_s: float = 5.0) -> List[Dict[str, Any]]:
        req = urllib.request.Request(f"{self.base_url}/api/ps", method="GET")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return list(data.get("models", []))

    def is_model_installed(self, model_name: str) -> bool:
        return model_name in set(self.list_installed_models())

    def unload_model(self, model_name: str, timeout_s: float = 15.0) -> bool:
        body = json.dumps({"model": model_name, "prompt": "", "stream": False, "keep_alive": 0}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return resp.status == 200

    def status(self, model_name: str = "gemma3:4b") -> Dict[str, Any]:
        try:
            installed = self.list_installed_models()
            resident = self.list_resident_models()
            return {
                "reachable": True,
                "model_installed": model_name in set(installed),
                "installed_models": installed,
                "resident_models": [m.get("name") for m in resident],
                "available_ram_gb": get_available_ram_gb(),
            }
        except Exception as exc:
            return {
                "reachable": False,
                "error": f"{type(exc).__name__}: {exc}",
                "model_installed": False,
                "installed_models": [],
                "resident_models": [],
                "available_ram_gb": get_available_ram_gb(),
            }


class CentralResourceGovernor:
    def __init__(
        self,
        min_free_ram_gb: float = MIN_AVAILABLE_RAM_GB,
        admission_reserve_gb: float = 0.0,
        max_queue: int = 2,
        ram_probe=None,
    ):
        self.min_free_ram_gb = min_free_ram_gb
        self.admission_reserve_gb = admission_reserve_gb
        self.max_queue = max_queue
        self._ram_probe = ram_probe or get_available_ram_gb
        self._lock = threading.Lock()
        self._active = 0
        self._queued = 0

    def check_admission(self) -> Dict[str, Any]:
        avail = self._ram_probe()
        required = self.min_free_ram_gb + self.admission_reserve_gb
        if avail is not None and avail < required:
            return {
                "admitted": False,
                "reason": f"INSUFFICIENT_RAM ({avail:.2f} GB < {required:.2f} GB)",
                "available_ram_gb": avail,
            }
        with self._lock:
            if self._active >= 1 and self._queued >= self.max_queue:
                return {"admitted": False, "reason": "QUEUE_FULL", "available_ram_gb": avail}
        return {"admitted": True, "reason": "OK", "available_ram_gb": avail}

    @contextmanager
    def acquire_generation_slot(self) -> Iterator[Dict[str, Any]]:
        decision = self.check_admission()
        if not decision["admitted"]:
            yield decision
            return
        with self._lock:
            if self._active >= 1:
                if self._queued >= self.max_queue:
                    yield {"admitted": False, "reason": "QUEUE_FULL", "available_ram_gb": decision["available_ram_gb"]}
                    return
                self._queued += 1
                was_queued = True
            else:
                self._active += 1
                was_queued = False
        if was_queued:
            with self._lock:
                self._queued -= 1
                self._active += 1
        try:
            yield {"admitted": True, "reason": "OK", "available_ram_gb": decision["available_ram_gb"]}
        finally:
            with self._lock:
                self._active = max(0, self._active - 1)
