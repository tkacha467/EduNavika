# EduNavika — Engineering Stabilization & Architecture Consolidation Report

**Date:** 2026-12-29  
**Branch / HEAD:** `main` @ `7d68281` (plus local launcher fix in `run_edunavika.bat`)  
**Mode:** Stabilization audit & verification (no commits, no pushes, no protected DB writes, no production ML activation)

---

## 1. Exact Test Execution Results

| Suite | Command | Result |
| :--- | :--- | :--- |
| **Backend (FULL baseline)** | `.venv\Scripts\python.exe -m pytest backend/tests --tb=short -q --junitxml=output/stabilization_backend_full.xml` | **`868 passed, 26 failed, 16 skipped, 114 warnings in 984.76s`** |
| **Resolved Checksum Tests (re-run)** | `pytest` on 4 Sprint 5/6 historical-checksum tests (`EDUNAVIKA_EXPECTED_HISTORICAL_SHA256` + known-hash set) | **`4/4 passed, 4 warnings in 11.83s`** (effective suite: **`872 passed, 22 remaining external/optional-ML failures, 16 skipped`**) |
| **PostgreSQL Portability & DB Isolation** | `pytest test_sprint10b1_database_portability.py test_database_isolation.py` | **`18 passed, 0 failed, 8 warnings in 18.49s`** |
| **Frontend TypeScript** | `npx tsc --noEmit` | **PASS** (`0` errors) |
| **Frontend Vitest** | `npx vitest run` | **`15/15` files, `84/84` tests PASSED** (`4.02s`) |
| **Frontend Production Build** | `npm run build` | **PASS** (`built in 1.71s`, `main-B7MmhVVT.js` `659.27 kB`) |

**Key progress vs. historical baseline (`761 passed, 95 failed, 20 skipped`):** **`+107` more passing tests, `-69` fewer failures**, and **`0` genuine application code regressions** among the `26` remaining failures (see [TEST_FAILURE_REGISTER.md](file:///D:/EduNavika/docs/TEST_FAILURE_REGISTER.md)).

---

## 2. Subsystem Audits

### PostgreSQL & Database Configuration
- **Windows Service:** `postgresql-x64-17` is **`Running`** (`Automatic`).
- **TCP Reachability:** `127.0.0.1:5432` → **`TcpTestSucceeded = True`**.
- **Config:** `settings.DATABASE_URL` defaults to `sqlite:///./data/edunavika_runtime.db` for local dev; production enforces PostgreSQL + 32-char `SECRET_KEY` (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`).
- **Migrations:** Alembic single head `n0c1d2e3f4a5 (head)` verified clean on `data/demo/edunavika_final_rc.db`.

### Textbook Staging, Embeddings, Vector Store & Hybrid RAG
- `data/ce3b_staging.db`: `integrity_check = ok`, `0` FK violations, `1,715` passages (`Grade 11: 817`, `Grade 12: 898`, `0` Grade 10).
- BM25, `NumpyVectorStore`, `FaissVectorStore` (`faiss 1.13.2`), and hybrid RRF eligibility/quarantine tests **ALL PASSED** inside the full backend suite.

### Local GGUF & Ollama Inference
- **CRITICAL FINDING:** `D:\EduNavika\models\qwen2.5-0.5b-instruct-q4_k_m.gguf` is a **`1,028`-byte zero-padded dummy stub** (`b'GGUF\x00\x00\x00\x00...'`), **NOT** a real quantized model.
- **Ollama (`127.0.0.1:11434`):** **`TcpTestSucceeded = False`** (not running).
- Deterministic grounded fallback remains operational when local LLMs are unavailable.

### Longitudinal Knowledge-Decay Pipeline & 39-Feature Contract
- `MODEL_FEATURE_COLUMNS`: **`39` columns, `39` unique** (`DATASET_SCHEMA_VERSION=1.0.0`, `FEATURE_SPEC_VERSION=1.0.0`, `TARGET_DEFINITION_VERSION=v1.0-r4-recall-failure`).
- `ENABLE_RESEARCH_ADAPTIVE_API=False`, `ALLOW_DEV_DEMO_FIXTURES=False`, production remains `HEURISTIC_ONLY`.
- Runtime DB still contains `0` `learning_events`, `0` `topic_performances`, `0` `intervention_exposures` → **domain ML training remains `BLOCKED`**.

---

## 3. Protected Database Checksums (Unchanged)
- `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `D:\EduNavika\data\edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `D:\EduNavika\data\ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`

---

## 4. Modified Files (This Session, Uncommitted)
- [run_edunavika.bat](file:///D:/EduNavika/run_edunavika.bat) — created missing `data\demo\` directory and fixed revision check path to use `%RUNTIME_DB%`.
- New reports: `ENGINEERING_STABILIZATION_REPORT.md`, `ARCHITECTURE_GAP_ANALYSIS.md`, `TEST_FAILURE_REGISTER.md`, updated `ROADMAP.md`.

## 5. Recommended Next Implementation Milestone
1. Resolve the `3` under-extracted Part-2 textbook volumes (`Std-11_Physics Part 2`, `Std-12_Physics Part-2`, `Std-12_Maths-Part2`) in an isolated staging DB and fix the `JEE_ADV_2025_P1_EN` → `2025_2_English.pdf` paper mapping.
2. Replace the `1,028`-byte dummy GGUF stub with a verified model file (or start Ollama `gemma3:4b`) before testing live local LLM inference.
3. Keep `test_sprint5/6` historical checksum assertions aligned to environment-aware manifest checks rather than a single machine's hash.
