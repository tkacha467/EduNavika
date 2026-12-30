# MAC01 — macOS Migration Verification Report

**Date:** 2026-12-30  
**Project Location:** `/Volumes/D-Drive/Developer/EduNavika`  
**Platform:** macOS (Apple M5, ARM64, 10-core CPU, 16 GB unified memory, APFS)  
**Final Verdict:** **`PARTIALLY READY`**

---

## 1. Environment Inventory

| Component | Verified State |
|---|---|
| **Python Virtual Environment** | Dedicated Python 3.11 `.venv` (`requirements.txt` & `requirements-dev.txt` installed; `pip check` clean) |
| **Core Python Imports** | `fastapi`, `sqlalchemy`, `cv2`, `numpy`, `faiss`, `onnxruntime`, `sympy`, `rapid_latex_ocr`, `rapidocr_onnxruntime` all importable |
| **Missing Optional Python Backends** | `llama_cpp` (`llama-cpp-python`) is **not** installed in `.venv` |
| **Node.js / npm** | Node.js `20.20.2`, npm `11.21.1`, `npm ci` clean |
| **Playwright** | Python `playwright` package installed; `~/Library/Caches/ms-playwright/` is empty (browser binaries not yet downloaded) |
| **Shared Host Services** | PostgreSQL (`127.0.0.1:5432`, `[::1]:5432`), Ollama (`127.0.0.1:11434`), Valkey (`127.0.0.1:6379`, `[::1]:6379`), AirPlay (`5000`, `7000`), Atoll (`9020`) — all left untouched |

---

## 2. Transfer Integrity

- **Git Baseline:** `main` @ `7d68281` (`chore: synchronize EduNavika development progress`).
- **Working Tree Completeness:** Includes the latest Windows work through `PR-05.9` (`docs/PR05_9_COMPETITIVE_EXAM_INTEGRATION_REPORT.md`, `docs/PROJECT_STATUS.md`, `docs/ROADMAP.md`, `backend/app/domain/curriculum/dataset_portability.py`, `backend/app/services/exam_asset_registry.py`, `backend/tests/test_pr05_7_*` / `test_pr05_8_*` / `test_pr05_9_*`, and `data/processed/reports/*`).
- **Models & Assets Present:**
  - `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` (`469 MB`)
  - `8/8` `.joblib` ML research models under `data/research/models/ed_ml_01/` and `ed_ml_02/`
  - `231` PDFs across `data/` and `GSEB-Dataset/`
  - `data/curriculum/` v2 manifests (`canonical_curriculum_manifest_v2.json`, `curriculum_knowledge_relationships_v2.json`, `source_section_registry_v2.json`)
  - `data/research/raw/` (ASSISTments datasets)
- **Line-Ending Artifact:** `git diff --numstat` reports `768` modified tracked files, of which `745` are pure whitespace/CRLF differences from the Windows-to-macOS transfer and `23` have non-whitespace content changes (primarily `PR-05.8`/`PR-05.9` code, docs, and report artifacts).

---

## 3. Latest Verified Implementation Stage

- **Last Completed Stage (from `docs/PROJECT_STATUS.md`, `docs/ROADMAP.md`, `docs/PR05_9_COMPETITIVE_EXAM_INTEGRATION_REPORT.md`):**
  - **`PR-05.9`** (`PR05_9_ENGINEERING_VERIFIED / ACADEMIC_AND_RIGHTS_GATED`, dated `2026-12-29`)
  - **`FINAL-RC`** (`FINAL_RC_CONSOLIDATED_AND_VERIFIED / HUMAN_APPROVAL_GATE`, `data/demo/edunavika_final_rc.db`)
  - **`K.3`** (`K3_ENGINEERING_FREEZE_READY / RELEASE_APPROVAL_GATE`)
  - **`L.1-D`** (`L1D_DEMO_AND_REVIEW_READY / HUMAN_APPROVAL_GATE`)
- **Active Production Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`, `0` formally human-approved/rights-cleared items).

---

## 4. Database Integrity

All protected and release-candidate SQLite databases were checksummed in place and validated (`PRAGMA integrity_check;`, `PRAGMA foreign_key_check;`, table & row counts) on **disposable copies** in a temporary directory (including `-wal` and `-shm` sidecars where present). No protected database or WAL/SHM file was modified.

| Database | Size (bytes) | SHA-256 | Integrity | FK Violations | Alembic | Key Counts |
|---|---:|---|---|---|---|---|
| `edunavika.db` | 7,585,792 | `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` *(matches PR-05.9)* | `ok` | `0` | `e025394444f5` | 1,034 users, 122 subj, 220 ch, 309 top, 619 LCs, 80 MCQs |
| `data/edunavika_runtime.db` | 1,699,840 | `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb` | `ok` | `0` | `n0c1d2e3f4a5` | 7 users, 8 subj, 106 ch, 624 top, 0 LCs, 0 MCQs |
| `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db` | 32,710,656 | `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2` *(matches PR-05.9)* | `ok` | `0` | `n0c1d2e3f4a5` | 0 users, 95 ch, 365 top, 1,498 LCs, 13 vols, 3,286 regions |
| `data/recovery/validated/nl_validate/ce3b_staging_work.db` | 33,099,776 | `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a` *(matches PR-05.9)* | `ok` | `0` | `n0c1d2e3f4a5` | 0 users, 95 ch, 365 top, 1,498 LCs, 13 vols, 3,286 regions |
| `data/demo/edunavika_final_rc.db` | 2,650,112 | `94a615bcb4585c7fa96b37e936ac947d17140dc3bd6175cd1d26768077d009b9` *(+181,312 B WAL)* | `ok` | `0` | `n0c1d2e3f4a5` | 7 users, 8 subj, 106 ch, 1,297 top, 47 LCs, 137 MCQs |
| `data/demo/edunavika_release_candidate.db` | 2,580,480 | `3a9c72848977eca45bad8c9909dc5026c153cb8515264f6f06d96caee256bf2a` | `ok` | `0` | `n0c1d2e3f4a5` | 7 users, 8 subj, 106 ch, 1,297 top, 24 LCs, 80 MCQs |

---

## 5. Model Inference Results

- **Provider Architecture:** `LearningCopilotService` (`backend/app/services/learning_copilot_service.py`) and `textbook_rag_service.py` support:
  1. **Ollama HTTP API** (`http://127.0.0.1:11434`, loopback-restricted; default `EDUNAVIKA_OLLAMA_MODEL=gemma3:4b`)
  2. **Direct GGUF** via `llama_cpp` (`EDUNAVIKA_LOCAL_MODEL_PATH`)
  3. **Deterministic Grounded Fallback** (`DETERMINISTIC_GROUNDED`)
- **Installed Ollama Models:** `qwen2.5:0.5b` (`397 MB`) and `qwen3.5:latest` (`7.6 GB`). `gemma3:4b` is **not** installed.
- **Minimal Isolated Inference Test (`qwen2.5:0.5b`):**
  - Prompt: `'Reply with OK only.'` (`num_predict=10`, `num_ctx=256`)
  - Result: `'OK'` in `2.03s` (`done_reason='stop'`), `ollama ps` reported `412 MB` (`100% GPU`, `llamacpp` runner).
  - `detect_ollama_provider(model_name='qwen2.5:0.5b')` returned `{'available': True, 'reason': 'OLLAMA_MODEL_READY', ...}`.
  - *(Note: Technical connectivity only; no educational reasoning quality claims are made.)*
- **GGUF Compatibility:** `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` is present on disk, but `llama_cpp` is **not installed** in `.venv`, and `.env` still points to `D:\EduNavika\models\qwen2.5-0.5b-instruct-q4_k_m.gguf`.
- **macOS RAM Preflight Gap:** `get_available_ram_gb()` in `learning_copilot_service.py` checks only Windows `GlobalMemoryStatusEx` and Linux `/proc/meminfo`, returning `None` on macOS.

---

## 6. Port Allocation

| Service | Host Port | Status |
|---|---|---|
| **EduNavika Backend (FastAPI / Uvicorn)** | `127.0.0.1:8001` | Confirmed free pre-launch & post-shutdown; verified in smoke test |
| **EduNavika Frontend (Vite dev server)** | `127.0.0.1:3001` | Confirmed free pre-launch & post-shutdown; verified in smoke test |
| **Shared PostgreSQL** | `5432` | Active (untouched) |
| **Shared Ollama** | `11434` | Active (untouched; used read-only for `qwen2.5:0.5b` smoke test) |
| **Shared Valkey** | `6379` | Active (untouched; EduNavika does not use Valkey/Redis) |
| **Apple AirPlay / Atoll** | `5000`, `7000` / `9020` | Active (untouched) |

---

## 7. Vajra Isolation

- **Zero Port Collision:** Neither `8001` nor `3001` is used by `VAJRA-Techworks` or any listening service on the host.
- **Zero Valkey Collision:** `rg -n "valkey|redis"` in `backend/app/`, `.env*`, and `docker-compose.yml` returned 0 matches; EduNavika has no Valkey/Redis client dependency.
- **Frontend Proxy Alignment:** `frontend/src/services/api.ts` uses relative `API_BASE = '/api/v1'`, and `frontend/vite.config.ts` already defaults `VITE_API_PROXY_TARGET` to `http://127.0.0.1:8001`.
- **CORS Alignment:** `backend/app/core/config.py` `_DEV_DEFAULT_CORS_ORIGINS` includes `3000`, `3013`–`3015`, `5173`, `8000`, `8001`, **but omits `3001`**. Passing `BACKEND_CORS_ORIGINS='["http://localhost:3001","http://127.0.0.1:3001"]'` is required until `3001` is added to `_DEV_DEFAULT_CORS_ORIGINS`.
- **Critical Launcher Safety Hazard Found:** `run_edunavika.command` and `stop_edunavika.command`:
  - Hardcode ports `8000` and `3000`
  - Execute `pkill -f "vite"` (which can terminate any unrelated Vite process such as Vajra AI)
  - Have CRLF (`\r\n`) line endings and lack `+x` execute permissions.
  - `docker-compose.yml` also binds `127.0.0.1:8000:8000` and `127.0.0.1:3000:80`.

---

## 8. Frontend Security Findings

Read-only `npm audit` in `frontend/` (no `npm audit fix --force` executed, lockfile untouched):

- **Production-only (`npm audit --omit=dev`):** **`0 vulnerabilities`** (`frontend/package.json` has zero runtime `dependencies`; all packages are `devDependencies`).
- **Full dev/test audit (`7` vulnerabilities: `3` critical, `1` high, `3` moderate):**
  - **Critical (3):** `tinypool <=2.1.1`, `vite <=6.4.5`, `vitest <=4.1.10` (all dev/test tooling; fix requires breaking SemVer major upgrade to `vitest@4.1.12`).
  - **High (1):** `source-map-js 1.0.0 - 1.2.1` (non-breaking `npm audit fix` available; dev/build-time only).
  - **Moderate (3):** `@vitest/mocker <=4.1.11`, `esbuild <=0.24.2`, `vite-node <=2.2.0-beta.2` (dev server / test runner only).
- **Controlled Remediation Plan:**
  1. Runtime exposure in production static `dist/` is **none** (`0` prod CVEs).
  2. When ready for a maintenance window, apply non-breaking `npm audit fix` for `source-map-js` first, and schedule a separate tested upgrade PR for `vitest@4.x` + `vite@6.4.x+` (verifying all `84` Vitest specs).
  3. **Vite Chunk-Size Optimization (separate from security):** `dist/assets/main-B7MmhVVT.js` is `659.27 kB` (`> 500 kB`); consider route-level dynamic `import()` code-splitting for Teacher/Reviewer/Exam workspaces.

---

## 9. Backend and Frontend Test Results

- **Backend Targeted Suites:**
  - `test_pr05_7_corpus_validation.py` + `test_pr05_8_portability_and_retrieval.py` + `test_pr05_9_unified_exam_intelligence.py` + `test_ed_exam_01_cbt_and_policies.py` + `test_ed_arch_01_security_hardening.py`: **`20 passed, 1 failed`** (`3.04s`).
    - *Sole failure:* `test_allow_dev_demo_fixtures_path_and_alias_hardening` in `backend/tests/test_ed_arch_01_security_hardening.py:169` due to hardcoded Windows path `Path(r"D:\EduNavika\data\edunavika_runtime.db")` in symlink test.
  - `test_adaptive_practice.py` + `test_real_http_auth_integration.py` + `test_ed_content_04_pipeline.py`: **`22 passed, 0 failed`** (`6.36s`).
- **Frontend Suite & Build:**
  - `npm test` (Vitest): **`15` files, `84 passed` (`1.08s`)**.
  - `npm run typecheck` (`tsc --noEmit`): **`0` errors**.
  - `npm run build` (`tsc && vite build`): **PASS (`1.09s`)**.
- **OCR & RAG Smoke Tests:**
  - `RapidOCR` + `LaTeXOCR` (`rapid_latex_ocr`, ONNX models cached in `.venv`): **PASS**.
  - `NumpyVectorStore` (`backend/app/retrieval/vector_store/numpy_store.py`): **PASS** (`score=1.0`).
- **Isolated Full-Stack Smoke Test (`127.0.0.1:8001` + `127.0.0.1:3001` on disposable `/tmp` copy of `edunavika_final_rc.db`):**
  - `GET /health` (`8001`): **`200`** (`healthy`)
  - `GET /` (`3001`): **`200`**
  - `POST /api/v1/auth/login` (Student & Teacher via Vite proxy `3001 -> 8001`): **`200`**
  - `GET /api/v1/auth/me`: **`200`** (`role=STUDENT`)
  - `GET /api/v1/curriculum/hierarchy`: **`200`** (`172,813` bytes)
  - `GET /api/v1/adaptive/progress/{id}` & `GET /api/v1/exams/navigator`: **`200`**, **`200`**
  - `GET /api/v1/teacher/my-cohorts`: **`200`** (`[]`)
  - `POST /api/v1/exams/copilot/ask`: Route live (returned `422` on `"question"` vs required `"prompt"` field; Ollama `qwen2.5:0.5b` verified separately at `2.03s`).
  - **Clean Shutdown:** Both `8001` and `3001` confirmed freed via `lsof -ti :8001` / `lsof -ti :3001`.

---

## 10. Git Status

- **Branch:** `main` @ `7d68281` (up to date with `origin/main`).
- **Stashes:** None.
- **Pending Changes:** `768` modified tracked files (`745` whitespace/CRLF-only, `23` content changes) + untracked `PR-05.7`–`PR-05.9` modules, tests, and `data/processed/reports/*` artifacts. Preserved untouched.

---

## 11. Remaining Blockers

1. **Launcher & Port Isolation Scripts:** `run_edunavika.command` and `stop_edunavika.command` need LF line endings, `chmod +x`, ports `8001`/`3001`, and removal of broad `pkill -f "vite"` (replace with PID-file or port/cwd-scoped shutdown).
2. **Environment Config (`.env` / `config.py`):** Update `.env` `EDUNAVIKA_LOCAL_MODEL_PATH` from `D:\EduNavika\...` to `./models/qwen2.5-0.5b-instruct-q4_k_m.gguf` and `EDUNAVIKA_OLLAMA_MODEL=qwen2.5:0.5b` (or install `gemma3:4b`); add `3001` to `_DEV_DEFAULT_CORS_ORIGINS` in `backend/app/core/config.py`.
3. **Optional GGUF Runtime:** Install `llama-cpp-python` in `.venv` if direct GGUF inference (without Ollama) is required.
4. **macOS Test & RAM Check Fixes:** Fix hardcoded `Path(r"D:\EduNavika\data\edunavika_runtime.db")` in `backend/tests/test_ed_arch_01_security_hardening.py:169` and add macOS `sysctl`/`vm_stat` support to `get_available_ram_gb()` in `backend/app/services/learning_copilot_service.py`.
5. **Playwright Browsers:** Run `.venv/bin/playwright install chromium` if browser E2E suites will be executed on macOS.
6. **Project-Level Content/Academic Gates (Unchanged from Windows):** `0` human-reviewed / rights-cleared LCs/MCQs; production remains `HEURISTIC_ONLY`.

---

## 12. Recommended Implementation Resume Point

1. **Immediate macOS Stabilization Patch (with approval):**
   - Convert `run_edunavika.command` & `stop_edunavika.command` to LF + `+x`, switch to ports `8001`/`3001`, and scope shutdown strictly to EduNavika's PIDs/ports.
   - Add `http://localhost:3001` and `http://127.0.0.1:3001` to `_DEV_DEFAULT_CORS_ORIGINS` in `backend/app/core/config.py`, update `.env` (`EDUNAVIKA_LOCAL_MODEL_PATH`, `EDUNAVIKA_OLLAMA_MODEL=qwen2.5:0.5b`), and fix `test_ed_arch_01_security_hardening.py:169`.
   - Normalize Git CRLF noise (`git add --renormalize` or `core.autocrlf`) before committing pending `PR-05.7`–`PR-05.9` work.
2. **Feature/Product Resume Point:** Continue from **`PR-05.9`** (Academic review & rights clearance of the `120`-item research bank / `47` LCs / `137` draft MCQs, or `K.3` PostgreSQL role/DB setup on macOS using an independent `edunavika` database & role).
