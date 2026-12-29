# EduNavika — RC-01 Architecture Audit

**Audit Date:** 2026-12-29 | **Mode:** Strictly Read-Only

## 1. Repository Metrics (Verified Directly)
- **Backend endpoint modules:** `22` (`160` `@router.*` FastAPI routes)
- **Backend services:** `46` | **ORM model modules:** `9` | **Pydantic schema modules:** `23`
- **Alembic migrations:** `24` (single head `n0c1d2e3f4a5`)
- **Tests:** `168` backend `test_*.py` files (`872` effectively passing after Sprint 5/6 hash fix, `22` external/optional-ML failures, `16` skipped) | `15` frontend `*.test.ts` files (`84/84` passing)
- **Frontend router:** `frontend/src/routes/router.ts` (`457` lines)

## 2. Database Architecture
- **Production:** PostgreSQL `17` (`postgresql-x64-17` running on `127.0.0.1:5432`; mandatory via `config.py`).
- **Dev Runtime:** `data/edunavika_runtime.db` (SQLite WAL mode, `n0c1d2e3f4a5`).
- **Demo Launcher:** `data/demo/edunavika_final_rc.db` (migrated clean to `n0c1d2e3f4a5` after `run_edunavika.bat` fix).
- **Staging Corpus:** `data/ce3b_staging.db` (`1,715` passages, `ok`, `0` FK violations).
- **Historical Asset:** `edunavika.db` (protected, untouched).

## 3. Retrieval & AI Runtime
- **Retrieval:** `BM25`, `NumpyVectorStore`, `FaissVectorStore` (`faiss 1.13.2`), hybrid RRF, and `rag_guard.py` are implemented and verified green.
- **Local LLM:** `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` is a **`1,028`-byte dummy stub** (`b'GGUF\x00\x00...'`), and Ollama (`127.0.0.1:11434`) is offline. Only deterministic grounded fallback is genuinely operational right now.

## 4. Technical Debt Summary
- `114` pytest deprecation warnings (`on_event`, `HTTP_422_UNPROCESSABLE_ENTITY`, Alembic `path_separator`).
- Vite bundle warning: `main-B7MmhVVT.js` (`659.27 kB > 500 kB`).
- `18` backend tests depend on git-ignored `data/*` artifacts; `4` depend on optional `requirements-research.txt`.
- `CHE11` OCR casing/exercise-stem topics and `MAT11`/`MAT12` sparse chapter-level topics.
