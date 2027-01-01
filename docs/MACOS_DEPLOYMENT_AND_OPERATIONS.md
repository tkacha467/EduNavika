# EduNavika — macOS Deployment & Operations Guide

## 1. Apple ARM64 Prerequisites

- **Hardware / OS:** Apple Silicon (`arm64`), macOS with APFS, 16 GB unified memory.
- **Python:** Dedicated Python 3.11 virtual environment (`.venv`). Never modify global Python.
- **Node.js:** Node.js 20.x and npm (`frontend/node_modules` installed via `npm ci`, never `npm audit fix --force`).
- **Shared Host Services (Do Not Stop or Reset):**
  - PostgreSQL on `127.0.0.1:5432`
  - Ollama on `127.0.0.1:11434` (`qwen2.5:0.5b`, `qwen3.5:latest`)
  - Valkey on `127.0.0.1:6379`
- **Isolation Rules:**
  - EduNavika runs on `127.0.0.1:8001` (backend) and `127.0.0.1:3001` (frontend).
  - Never touch Vajra AI processes, configs, or databases.
  - Never delete SQLite `-wal` / `-shm` files or overwrite protected databases.

---

## 2. Dependency Profiles (Runtime vs. Offline OCR)

Per `SEC-02` and `FREEZE-01`:
- **Online Runtime (`requirements-runtime.txt`):** Zero-CVE production/runtime dependency profile (excludes Pillow/OCR packages).
  ```bash
  python3.11 -m venv .venv-runtime
  .venv-runtime/bin/pip install --upgrade pip
  .venv-runtime/bin/pip install -r requirements-runtime.txt
  ```
- **Offline OCR Ingestion (`requirements-ocr.txt`):** Carries `pillow==13.0.0` (`CVE-2026-137940`, no upstream PyPI fix). Keep isolated to offline ingestion environments only.
- **ML Research (`.venv-research`):** Isolated `requirements-research.txt` environment.

---

## 3. Preflight Verification

Run the non-destructive preflight check before starting services:

```bash
.venv/bin/python scripts/macos_preflight.py --profile runtime
```

For machine-readable JSON output or strict gating:

```bash
.venv/bin/python scripts/macos_preflight.py --profile runtime --json --strict
```

---

## 4. Startup & Shutdown Procedures

- **Start EduNavika (interactive):**
  ```bash
  ./run_edunavika.command
  ```
- **Start EduNavika (background / CI smoke check):**
  ```bash
  ./run_edunavika.command --no-wait --no-browser
  ```
- **Stop EduNavika (process-verified shutdown via `output/runtime/*.pid`):**
  ```bash
  ./stop_edunavika.command
  ```
- **Health Checks:**
  - Backend: `curl -fsS http://127.0.0.1:8001/health`
  - Frontend: `curl -fsS http://127.0.0.1:3001/`

---

## 5. Curriculum Database Handoff Verification

When receiving a WAL-checkpointed curriculum database snapshot out-of-band:

```bash
.venv/bin/python scripts/verify_curriculum_handoff_db.py \
  --db /path/to/handoff_snapshot.db \
  --expected-sha256 <sha256> \
  --expected-revision <alembic_head>
```

The verifier opens SQLite in read-only URI mode (`?mode=ro`), checks for non-empty `-wal` sidecars, validates SHA-256, `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, `alembic_version`, and core table row counts.

---

## 6. Troubleshooting & Rollback

- **Port 8001 or 3001 already in use:** Inspect `lsof -nP -iTCP:8001 -sTCP:LISTEN` and `output/runtime/*.pid`. Never run broad `pkill -f vite` or `killall python`.
- **Stale PID files:** `./stop_edunavika.command` verifies process ownership before terminating and cleans stale PID files automatically.
- **Dense retrieval unavailable:** If `sentence_transformers` / `torch` or `all-MiniLM-L6-v2` cache are absent, EduNavika falls back to deterministic BM25 lexical retrieval (`rank_bm25`).
- **Database Rollback:** Never mutate protected DBs in place. Keep pre-integration SHA-256 backups of `edunavika.db`, `data/edunavika_runtime.db`, `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`, and `data/recovery/validated/nl_validate/ce3b_staging_work.db`, and revert `DATABASE_URL` or git worktree to `7cbf707` if any staging validation fails.
