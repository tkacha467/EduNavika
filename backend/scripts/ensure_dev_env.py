"""
Ensure a persistent, Git-ignored local `.env` exists for EduNavika development.

- Never overwrites existing non-empty values in `.env`.
- Generates a strong SECRET_KEY (>= 64 hex chars) only if missing/empty.
- Generates unique development account passwords only if missing/empty.
- NEVER prints secret keys or passwords to stdout/stderr.
"""

from __future__ import annotations

from pathlib import Path
import secrets

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = REPO_ROOT / ".env"

DEV_DB_URL = "sqlite:///./data/demo/edunavika_final_rc.db"


def _parse_env_lines(text: str) -> tuple[list[str], dict[str, str]]:
    lines = text.splitlines()
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        values[k.strip()] = v.strip()
    return lines, values


def ensure_dev_env(env_path: Path = ENV_PATH) -> dict[str, object]:
    """Idempotently ensure `.env` contains persistent dev SECRET_KEY and dev seed keys."""
    if env_path.exists():
        lines, existing = _parse_env_lines(env_path.read_text(encoding="utf-8"))
    else:
        lines = [
            "# EduNavika local development environment (Git-ignored; DO NOT COMMIT)",
        ]
        existing = {}

    if existing.get("ENV", "").lower() in {"production", "prod"}:
        return {"status": "skipped_production", "created_keys": []}

    defaults: dict[str, str] = {
        "ENV": "development",
        "DATABASE_URL": DEV_DB_URL,
        "SECRET_KEY": secrets.token_hex(32),
        "DEV_STUDENT_PASSWORD": secrets.token_urlsafe(18),
        "DEV_TEACHER_PASSWORD": secrets.token_urlsafe(18),
        "DEV_REVIEWER_PASSWORD": secrets.token_urlsafe(18),
        "DEV_ADMIN_PASSWORD": secrets.token_urlsafe(18),
    }

    created_keys: list[str] = []
    updated_lines: list[str] = []
    seen_keys: set[str] = set()

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k, v = stripped.split("=", 1)
            key = k.strip()
            val = v.strip()
            if key in defaults and not val:
                updated_lines.append(f"{key}={defaults[key]}")
                created_keys.append(key)
                seen_keys.add(key)
                continue
            seen_keys.add(key)
        updated_lines.append(line)

    for key, val in defaults.items():
        if key not in seen_keys:
            updated_lines.append(f"{key}={val}")
            created_keys.append(key)

    if created_keys or not env_path.exists():
        env_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")

    return {"status": "ok", "env_path": str(env_path), "created_keys": created_keys}


def main() -> int:
    res = ensure_dev_env()
    created = res.get("created_keys") or []
    print(f"[OK] Local .env ready (keys initialized: {len(created)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
