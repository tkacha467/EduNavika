# MAC02 — Cross-Platform Hardening & macOS Runtime Isolation Report

**Date:** 2026-12-30  
**Project Root:** `/Volumes/D-Drive/Developer/EduNavika`  
**Previous Report:** `docs/MAC01_MIGRATION_VERIFICATION_REPORT.md` (`PARTIALLY READY`)  
**Final Verdict:** **`MACOS DEVELOPMENT READY`**

---

## 1. Executive Summary

All macOS compatibility, process isolation, configuration portability, AI provider preflight, and regression blockers identified in `MAC-01` have been resolved while preserving Windows compatibility, protected SQLite databases, research artifacts, and complete isolation from **Vajra AI** and shared host services (PostgreSQL `5432`, Ollama `11434`, Valkey `6379`).

---

## 2. Git Normalization Results

- **Pre-Normalization Backup:** Saved full binary diff to `backups/mac02_pre_normalization.patch` and the 745-file normalization inventory to `backups/mac02_crlf_normalization_inventory.txt` (both under gitignored `backups/`).
- **Repository Config Inspection:** No `.gitattributes` file exists; `core.filemode=false`, `core.autocrlf` unset (global Git config untouched).
- **Classification & Normalization:**
  - Before: `768` modified tracked files in `git diff --name-only` (`745` verified byte-identical after `\r\n -> \n`, `23` substantive content changes).
  - Normalized **only** the `745` verified CRLF-only files back to LF matching the Git index.
  - After: `git diff --name-only` shows **`30`** files (`23` original substantive changes + `7` `MAC-02` tracked edits). Note: `git status --short` still lists stat-cache `M` entries from the cross-OS copy (`git diff -- <file>` is `0` bytes for all `745` normalized files).
- **Proposed `.gitattributes` Policy (for next clean commit):**
  ```gitattributes
  * text=auto eol=lf
  *.bat text eol=crlf
  *.ps1 text eol=crlf
  *.command text eol=lf
  *.sh text eol=lf
  ```

---

## 3. Files Changed

### Tracked Files Modified (7)
1. `run_edunavika.command` — Hardened macOS launcher (LF, `+x`, `.venv`-only, `127.0.0.1:8001`/`3001`, port pre-check, PID/metadata tracking, `--no-wait`/`--no-browser`, no DB auto-migration).
2. `stop_edunavika.command` — Hardened macOS stopper (LF, `+x`, PID/repo/command ownership validation, stale PID cleanup, no broad `pkill`).
3. `backend/app/core/config.py` — Added `3001` to `_DEV_DEFAULT_CORS_ORIGINS`, repo-root resolution for relative `EDUNAVIKA_LOCAL_MODEL_PATH`, and `PureWindowsPath` protected DB filename guard.
4. `.env.example` — Fixed stray backtick, added `3001` CORS example, documented relative `EDUNAVIKA_LOCAL_MODEL_PATH` and `EDUNAVIKA_OLLAMA_MODEL=qwen2.5:0.5b`.
5. `backend/app/services/learning_copilot_service.py` — Added macOS `vm_stat` + `sysctl -n hw.memsize` memory detection (`get_available_ram_gb()`, `get_memory_summary_gb()`), config-aware Ollama model resolution, and tag-aware RAM gates (`1.0 GB` for `<=1.5b`, `6.0 GB` for `4b+`).
6. `backend/tests/test_ed_arch_01_security_hardening.py` — Replaced hardcoded `D:\EduNavika\...` symlink target with repo-relative path and added explicit POSIX + Windows protected-path regression cases.
7. `frontend/package-lock.json` — Compatible non-breaking `npm audit fix` (`source-map-js 1.2.1 -> 1.3.0`, `vite 6.4.3 -> 6.4.6`).

### New / Local Files
- `backend/tests/test_mac02_runtime_safety.py` (new regression suite: `7` tests)
- `.env` (local gitignored): Updated `EDUNAVIKA_LOCAL_MODEL_PATH=./models/qwen2.5-0.5b-instruct-q4_k_m.gguf` and `EDUNAVIKA_OLLAMA_MODEL=qwen2.5:0.5b` (secrets preserved, never printed).
- `docs/MAC02_CROSS_PLATFORM_HARDENING_REPORT.md` (this report).

### Windows `.bat` Review (Read-Only, Unmodified)
- `run_edunavika.bat` / `stop_edunavika.bat` already use `8001` and `3000`, though `stop_edunavika.bat` kills any listener on those ports without PID command validation and `run_edunavika.bat` line 111 checks `data\edunavika_runtime.db` while `RUNTIME_DB` is `data\demo\edunavika_final_rc.db`. Left untouched per safety rules.

---

## 4. Process Isolation Design

- **Runtime Directory:** `output/runtime/` (gitignored via `output/`).
- **PID & Metadata Files:** `output/runtime/backend.pid` and `output/runtime/frontend.pid` store `pid`, `role`, `port`, `host`, `repo`, and `marker`.
- **Pre-Launch Guard:** `run_edunavika.command` checks `lsof -nP -iTCP:<port> -sTCP:LISTEN -t` before starting; if either port is occupied, it aborts without touching the existing owner.
- **Validated Shutdown:** `stop_edunavika.command` verifies `repo == $DIR`, checks `kill -0 $pid` (cleaning stale PID files safely), inspects `ps -p $pid -o command=` against EduNavika markers/ports/paths, and terminates only that validated PID (and its direct children via `pkill -TERM -P $pid`). Zero broad `pkill -f vite`, `pkill node`, or `killall python`.

---

## 5. Final Port Configuration

| Component | Default Bind | Env Override |
|---|---|---|
| **EduNavika Backend (Uvicorn)** | `127.0.0.1:8001` | `EDUNAVIKA_HOST`, `EDUNAVIKA_BACKEND_PORT` |
| **EduNavika Frontend (Vite)** | `127.0.0.1:3001` | `EDUNAVIKA_HOST`, `EDUNAVIKA_FRONTEND_PORT` (`VITE_PORT`) |
| **Vite `/api` Proxy Target** | `http://127.0.0.1:8001` | `VITE_API_PROXY_TARGET` |
| **Shared PostgreSQL / Ollama / Valkey** | `5432` / `11434` / `6379` | Untouched |

---

## 6. Database Safety Results

Protected databases were never modified, migrated, or promoted. SHA-256 checksums verified **identical before and after** all tests and the full `./run_edunavika.command` -> `./stop_edunavika.command` E2E cycle:

- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` (unchanged)
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb` (unchanged)
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2` (unchanged)
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a` (unchanged)

---

## 7. AI Provider Verification

- **macOS Memory Detection:** `get_memory_summary_gb()` reports `{'total_gb': 16.0, 'available_gb': 4.87}` (distinguishing 16 GB unified memory from current free+inactive+speculative+purgeable runtime memory).
- **Provider Detection (`detect_ollama_provider()`):**
  - Configured `.env` (`qwen2.5:0.5b`): `available=True`, `reason='OLLAMA_MODEL_READY'`, `available_ram_gb=4.83`.
  - Larger installed model (`qwen3.5:latest`, 7.6 GB): `available=False`, `reason='INSUFFICIENT_RAM (4.83 GB < 6.0 GB)'` (safety gate prevents memory pressure).
  - Missing model (`nonexistent:0.5b`): `available=False`, `reason='OLLAMA_MODEL_NOT_INSTALLED'` (no auto-download).
  - Unreachable endpoint (`127.0.0.1:19999`): `available=False`, `reason='OLLAMA_UNREACHABLE: URLError'`.
- **Direct Ollama Inference (`qwen2.5:0.5b`):** `'OK.'` in `1.19s` at `127.0.0.1:11434`.
- **Copilot Endpoint Smoke (`/api/v1/exams/copilot/ask` on disposable `edunavika_final_rc.db`):** HTTP `200`, `provider_status='INSUFFICIENT_APPROVED_EVIDENCE'`, `provider_kind=None` — verified honest grounded abstention when `0` human-approved LCs exist.
- **GGUF / `llama_cpp`:** `EDUNAVIKA_LOCAL_MODEL_PATH` resolves cleanly to `models/qwen2.5-0.5b-instruct-q4_k_m.gguf`; `llama-cpp-python` was intentionally not installed since Ollama is operational.

---

## 8. Security Audit Results

- **Production-only (`npm audit --omit=dev`):** **`0 vulnerabilities`**.
- **Compatible Fix Applied (`npm audit fix`, no `--force`):**
  - `source-map-js`: `1.2.1 -> 1.3.0` (eliminated High `GHSA-68fv-2mgg-jv7q`).
  - `vite`: `6.4.3 -> 6.4.6`.
- **Remaining Dev-Only Advisories (`6`: `3` critical, `3` moderate):**
  - `tinypool <=2.1.1` (`GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`, Critical)
  - `vitest <=4.1.10` (Critical, via `tinypool`/`@vitest/mocker`/`vite-node`)
  - `vite <=6.4.5` (Critical advisory bucket in npm tree via nested `vitest`/`vite-node` `vite` + `esbuild`)
  - `@vitest/mocker <=4.1.11` (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`, Moderate)
  - `esbuild <=0.24.2` (`GHSA-67mh-4wv8-2f99`, Moderate, nested in `vitest`/`vite-node`)
  - `vite-node <=2.2.0-beta.2` (Moderate, via `vite`)
  - **Exposure & Remediation:** Dev/test-only (`0` production bundle exposure); remediation requires a breaking SemVer major upgrade to `vitest@4.1.12` (deferred for owner approval).
- **Lifecycle Script Warnings:** `esbuild@0.25.12`, `esbuild@0.21.5`, and `fsevents@2.3.3` postinstall/install scripts (standard Vite/macOS watcher binaries).

---

## 9. Backend & Frontend Test Results

| Check | Result |
|---|---|
| `pip check` | `No broken requirements found.` |
| `test_mac02_runtime_safety.py` | **`7 passed`** (`1.31s`) |
| `test_ed_arch_01_security_hardening.py` | **`7 passed`** (`1.46s`) |
| Combined targeted backend suites (`9` test files) | **`50 passed, 0 failed`** (`9.39s`) |
| Frontend Vitest (`npm test`) | **`15` files, `84 passed`** (`2.56s`) |
| TypeScript (`npm run typecheck`) | **`0` errors** |
| Production build (`npm run build`) | **PASS (`1.06s`)** |
| OCR (`RapidOCR` + `LaTeXOCR`) & RAG (`NumpyVectorStore`) | **PASS** |
| Isolated `./run_edunavika.command` -> E2E -> `./stop_edunavika.command` (`8001`/`3001`) | **PASS** (`200` on `/health`, `/`, student/teacher login, `/curriculum/hierarchy`, `/adaptive/progress`, `/exams/navigator`, `/exams/copilot/ask`, `/teacher/my-cohorts`; unrelated test process survived; ports `8001`/`3001` freed) |

---

## 10. Project Continuity & Remaining Blockers

- **Continuity Reconciliation:** The MacBook snapshot is synchronized at `main` @ `7d68281` with **`PR-05.9`** (`PR05_9_COMPETITIVE_EXAM_INTEGRATION_REPORT.md`), `FINAL-RC`, `K.3`, and `L.1-D`. No `Stage 1.7.x` files or reports exist in `docs/` or `scripts/`.
- **Remaining Non-Blocking / Gated Items:**
  1. Major `vitest@4.1.12` upgrade requires owner approval.
  2. Playwright browser binaries (`playwright install chromium`) are not yet downloaded on macOS.
  3. Content/academic/rights gates remain unchanged (`0` human-approved/rights-cleared LCs/MCQs; production stays `HEURISTIC_ONLY`).

---

## 11. Exact Commands for Normal macOS Startup & Shutdown

- **Start (interactive, opens browser on `http://127.0.0.1:3001`, backend on `http://127.0.0.1:8001`):**
  ```bash
  ./run_edunavika.command
  ```
- **Start (headless/backgrounded):**
  ```bash
  ./run_edunavika.command --no-wait --no-browser
  ```
- **Stop (EduNavika-only validated shutdown):**
  ```bash
  ./stop_edunavika.command
  ```

---

## 12. Recommended Next Implementation Stage

1. Review and commit the pending `PR-05.7`–`PR-05.9` + `MAC-02` changes (with `.gitattributes` to prevent future Windows/macOS CRLF noise).
2. Proceed with **Academic Review & Rights Clearance** from `PR-05.9` / `L.1-D` (or `K.3` PostgreSQL `edunavika` database/role setup on macOS).
