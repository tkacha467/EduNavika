"""Non-destructive macOS environment preflight utility for EduNavika."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

REPO_ROOT = Path(__file__).resolve().parents[1]

RUNTIME_MODULES = (
    "fastapi",
    "uvicorn",
    "pydantic",
    "pydantic_settings",
    "sqlalchemy",
    "alembic",
    "psycopg",
    "httpx",
    "jwt",
    "passlib",
    "pypdf",
    "fontTools",
    "fitz",
    "faiss",
    "pgvector",
    "rank_bm25",
    "sympy",
)

OCR_MODULES = (
    "PIL",
    "pypdfium2",
    "rapidocr_onnxruntime",
    "rapid_latex_ocr",
)

PROTECTED_DB_PATHS = (
    "edunavika.db",
    "data/edunavika_runtime.db",
    "data/recovery/validated/nl03r/ce3b_staging_reconstructed.db",
    "data/recovery/validated/nl_validate/ce3b_staging_work.db",
)


def mask_database_url(raw_url: str) -> str:
    if not raw_url:
        return ""
    if "://" not in raw_url:
        return raw_url
    parsed = urlsplit(raw_url)
    if parsed.password is None and parsed.username is None:
        return raw_url
    host_part = parsed.hostname or ""
    if parsed.port is not None:
        host_part = f"{host_part}:{parsed.port}"
    user_part = parsed.username or ""
    netloc = f"{user_part}:***@{host_part}" if user_part else f"***@{host_part}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def probe_tcp_port(host: str, port: int, timeout: float = 0.5) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def check_modules(modules: tuple[str, ...]) -> dict[str, bool]:
    results: dict[str, bool] = {}
    for mod in modules:
        try:
            importlib.import_module(mod)
            results[mod] = True
        except Exception:
            results[mod] = False
    return results


def _run_cmd_line(cmd: list[str]) -> str | None:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True, timeout=2)
        return out.strip()
    except Exception:
        return None


def inspect_ollama(host: str = "127.0.0.1", port: int = 11434) -> dict[str, Any]:
    listening = probe_tcp_port(host, port)
    models: list[str] = []
    if listening:
        try:
            with urllib.request.urlopen(f"http://{host}:{port}/api/tags", timeout=1.5) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in payload.get("models", []) if m.get("name")]
        except (urllib.error.URLError, TimeoutError, ValueError):
            pass
    return {
        "listening": listening,
        "port": port,
        "models": models,
    }


def collect_preflight(repo_root: Path = REPO_ROOT, profile: str = "runtime") -> dict[str, Any]:
    mem_bytes_raw = _run_cmd_line(["sysctl", "-n", "hw.memsize"])
    mem_gb = round(int(mem_bytes_raw) / (1024**3), 2) if mem_bytes_raw and mem_bytes_raw.isdigit() else None
    macos_ver = _run_cmd_line(["sw_vers", "-productVersion"]) or platform.mac_ver()[0]

    runtime_status = check_modules(RUNTIME_MODULES)
    ocr_status = check_modules(OCR_MODULES)
    missing_runtime = [k for k, v in runtime_status.items() if not v]
    installed_ocr = [k for k, v in ocr_status.items() if v]

    node_bin = shutil.which("node")
    npm_bin = shutil.which("npm")
    node_ver = _run_cmd_line([node_bin, "--version"]) if node_bin else None
    npm_ver = _run_cmd_line([npm_bin, "--version"]) if npm_bin else None
    frontend_modules_present = (repo_root / "frontend" / "node_modules").is_dir()

    backend_port = int(os.environ.get("EDUNAVIKA_BACKEND_PORT", "8001"))
    frontend_port = int(os.environ.get("EDUNAVIKA_FRONTEND_PORT", "3001"))
    backend_in_use = probe_tcp_port("127.0.0.1", backend_port)
    frontend_in_use = probe_tcp_port("127.0.0.1", frontend_port)

    pg_listening = probe_tcp_port("127.0.0.1", 5432)
    valkey_listening = probe_tcp_port("127.0.0.1", 6379)
    ollama_info = inspect_ollama("127.0.0.1", 11434)

    gguf_path = repo_root / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf"
    gguf_size = gguf_path.stat().st_size if gguf_path.is_file() else 0

    hf_hub = Path.home() / ".cache" / "huggingface" / "hub"
    minilm_cached = (hf_hub / "models--sentence-transformers--all-MiniLM-L6-v2").exists()

    manifest_proposed = repo_root / "data" / "manifests" / "canonical_curriculum_manifest_v2_proposed.json"
    manifest_v2 = repo_root / "data" / "curriculum" / "canonical_curriculum_manifest_v2.json"
    gseb_jee = repo_root / "GSEB-Dataset" / "Dataset" / "Dataset" / "jee"
    gseb_neet = repo_root / "GSEB-Dataset" / "Dataset" / "Dataset" / "Neet"
    if not gseb_neet.exists():
        gseb_neet = repo_root / "GSEB-Dataset" / "Dataset" / "Dataset" / "neet"

    raw_db_url = os.environ.get("DATABASE_URL", "sqlite:///./data/edunavika_runtime.db")
    protected_dbs = {
        rel: (repo_root / rel).is_file()
        for rel in PROTECTED_DB_PATHS
    }

    blockers: list[str] = []
    warnings: list[str] = []

    if platform.system() != "Darwin":
        warnings.append(f"Non-macOS host detected: {platform.system()}")
    if sys.version_info < (3, 11):
        blockers.append(f"Python 3.11+ required; found {platform.python_version()}")
    if missing_runtime:
        blockers.append(f"Missing runtime Python modules: {', '.join(missing_runtime)}")
    if not node_bin or not npm_bin:
        blockers.append("Node.js and npm must be available in PATH")
    if not frontend_modules_present:
        warnings.append("frontend/node_modules not present in current workspace")
    if backend_in_use:
        warnings.append(f"Configured backend port {backend_port} is already listening")
    if frontend_in_use:
        warnings.append(f"Configured frontend port {frontend_port} is already listening")
    if profile == "runtime" and installed_ocr:
        warnings.append(
            f"OCR packages installed in active environment ({', '.join(installed_ocr)}); "
            "online runtime should use requirements-runtime.txt without Pillow"
        )
    if not minilm_cached:
        warnings.append("Dense embedding cache (all-MiniLM-L6-v2) absent; BM25 lexical fallback applies")

    return {
        "repo_root": str(repo_root),
        "profile": profile,
        "platform": {
            "system": platform.system(),
            "machine": platform.machine(),
            "macos_version": macos_ver,
            "cpu_count": os.cpu_count(),
            "memory_gb": mem_gb,
        },
        "python": {
            "executable": sys.executable,
            "version": platform.python_version(),
            "sqlite_version": sqlite3.sqlite_version,
            "runtime_modules": runtime_status,
            "missing_runtime": missing_runtime,
            "ocr_modules": ocr_status,
            "installed_ocr": installed_ocr,
        },
        "node": {
            "node_version": node_ver,
            "npm_version": npm_ver,
            "frontend_node_modules": frontend_modules_present,
        },
        "ports": {
            "backend_port": backend_port,
            "backend_in_use": backend_in_use,
            "frontend_port": frontend_port,
            "frontend_in_use": frontend_in_use,
        },
        "shared_services": {
            "postgresql_5432_listening": pg_listening,
            "valkey_6379_listening": valkey_listening,
            "ollama": ollama_info,
        },
        "models": {
            "local_gguf_present": gguf_path.is_file(),
            "local_gguf_bytes": gguf_size,
            "local_gguf_valid_size": gguf_size > 1_000_000,
            "minilm_hf_cached": minilm_cached,
        },
        "datasets": {
            "canonical_manifest_v2_proposed": manifest_proposed.is_file(),
            "canonical_manifest_v2": manifest_v2.is_file(),
            "gseb_jee_dir": gseb_jee.is_dir(),
            "gseb_neet_dir": gseb_neet.is_dir(),
        },
        "database": {
            "configured_database_url": mask_database_url(raw_db_url),
            "protected_dbs_present": protected_dbs,
        },
        "blockers": blockers,
        "warnings": warnings,
        "ready": len(blockers) == 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Non-destructive EduNavika macOS preflight check")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--profile", choices=("runtime", "full"), default="runtime")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    report = collect_preflight(repo_root=args.repo_root.resolve(), profile=args.profile)

    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        plat = report["platform"]
        print(f"EduNavika macOS Preflight ({plat['system']} {plat['machine']}, macOS {plat['macos_version']})")
        print(f"Python: {report['python']['version']} ({report['python']['executable']})")
        print(f"SQLite: {report['python']['sqlite_version']} | Node: {report['node']['node_version']}")
        print(
            f"Ports: backend {report['ports']['backend_port']} "
            f"({'in use' if report['ports']['backend_in_use'] else 'free'}), "
            f"frontend {report['ports']['frontend_port']} "
            f"({'in use' if report['ports']['frontend_in_use'] else 'free'})"
        )
        print(
            f"Services: PG={report['shared_services']['postgresql_5432_listening']} "
            f"Valkey={report['shared_services']['valkey_6379_listening']} "
            f"Ollama={report['shared_services']['ollama']['listening']}"
        )
        print(f"DB URL: {report['database']['configured_database_url']}")
        if report["blockers"]:
            print("Blockers:")
            for item in report["blockers"]:
                print(f"  - {item}")
        if report["warnings"]:
            print("Warnings:")
            for item in report["warnings"]:
                print(f"  - {item}")
        print(f"Ready: {report['ready']}")

    if args.strict and not report["ready"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
