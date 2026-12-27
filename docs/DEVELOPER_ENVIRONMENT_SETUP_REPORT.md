# EduNavika — Developer Environment Setup & Stabilization Report

**Date:** 2026-12-24  
**OS:** Microsoft Windows 11 Home Single Language (`10.0.26200`, `64-bit`)  
**Git Branch & Commit:** `feat/longitudinal-assessment-engine` @ `6d7915d`  
**Python / Node.js / npm:** `3.11.9` (`.venv`) / `v24.19.0` / `11.17.0`  

---

## 1. Stabilization Fixes Applied
1. **Grade 11/12 Dashboard Curriculum Hierarchy 404 Fix:**
   - **Root Cause:** `GlobalSearch.ts:177` and `StudentViews.ts:2524` hardcoded `curriculumService.getHierarchy(10)`, and `curriculumService.ts:177` defaulted `grade` to `10`.
   - **Fix:** Added `resolveActiveGrade(user)` in `frontend/src/utils/productScope.ts` (`12` for Grade 12, `11` for Grade 11/fallback), updated `GlobalSearch.ts` and `StudentViews.ts` to pass the active student grade, updated `curriculumService.getHierarchy(grade = 11)` default while preserving explicit `grade` parameter compatibility, and added unit regression coverage in `frontend/src/tests/frontend.test.ts`.
   - **Browser Verification:** Logged in as Grade 11 student (`browser_e2e_test@example.com`), verified `GET /api/v1/curriculum/hierarchy?grade=11` returns `200 OK`, `0` requests to `grade=10`, `0` 404s, and `0` console errors.
2. **PR-03 Legacy Archival Test Fix:**
   - **Root Cause:** `test_pr03b2a_disposable_clone_non_destructive_archival_dry_run` copied `data/edunavika_runtime.db` and assumed a pre-seeded legacy Standard 10 row plus `99` chapters / `464` topics.
   - **Fix:** Updated the test in `backend/tests/test_pr03b2a_legacy_scope_isolation.py` to build an isolated temporary SQLite database in `tmp_path` containing synthetic Standard 10 (with `LearningContent` and `MCQQuestion`) alongside Standards 11–12, verifying non-destructive archival (`is_active=0`, `0` deletions, `integrity_check=ok`, `foreign_key_check=[]`).
3. **FAISS Lazy-Import Isolation:**
   - Preserved `_require_faiss()` in `backend/app/retrieval/vector_store/faiss_store.py`. `BM25Retriever`, `TextbookRAGService`, and chapter workspace routes import cleanly; `FAISSStore(...)` raises a clear `RuntimeError` when Windows Application Control blocks `_swigfaiss.pyd`.

## 2. Test & Lint Results (After Stabilization)
- **Frontend:**
  - `npm run typecheck`: **PASS** (`0` errors)
  - `npm test` (`vitest run`): **PASS** (`14` files, `82` tests passed)
  - `npm run build`: **PASS** (`50` modules, `697 ms`)
- **Backend Regression Groups:**
  - **PR-03 Scope & Isolation (`test_pr03a`, `test_pr03b2a`, `test_pr03b2d`):** **PASS** (`8` passed, `0` failed)
  - **Auth & DB Guards (`test_database_isolation`, `test_db_migration_safeguards`, `test_phase_1_2_migration_integrity`, `test_real_http_auth_integration`, `test_phase_d_pyjwt_security`, `test_csrf_session_binding`):** `43` passed, `8` failed (all 8 are pre-existing baseline assertions: `test_database_isolation.py` expects an older `edunavika.db` revision or Std 10 topic, `test_phase_1_2_migration_integrity.py` expects older head `f6a7b8c9d0e1`, `test_real_http_auth_integration.py` expects Std 10 registration). `0` `edunavika.db` teardown errors.
  - **Curriculum, Longitudinal & Retrieval (`test_api_curriculum`, `test_curriculum_seeding`, `test_phase_e2_longitudinal_persistence`, `test_phase_e3_batch1_api`, `test_retrieval`):** `26` passed, `6` failed (all 6 are pre-existing Std 10 fixture assertions).
- **Ruff:** `0` errors on modified Python files (`faiss_store.py`, `test_pr03b2a_legacy_scope_isolation.py`); `377` pre-existing baseline errors across repo.

## 3. Database & Historical Integrity
- **Runtime DB (`D:\EduNavika\data\edunavika_runtime.db`):** Alembic `n0c1d2e3f4a5`, `53` tables, `integrity_check=ok`, seeded with canonical Standards 11–12, 3 Examinations, 8 Subjects, 18 Exam-Subject mappings.
- **Protected Historical DB (`D:\EduNavika\edunavika.db`):** **UNTOUCHED** (`SHA-256`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` before and after).
- **PostgreSQL 17 (`17.12-4`):** Running on `127.0.0.1:5432`, optional for local SQLite dev (`PSYCOPG_IMPL=python` + `C:\Program Files\PostgreSQL\17\bin` on `PATH`).

---

**Final Classification:** **`PARTIALLY READY`**  
*(Core application, auth, Grade 11/12 dashboard hierarchy, PR-03 scope isolation, BM25, local GGUF inference, and all 82 frontend tests pass; `faiss-cpu` remains blocked by Windows Application Control and pre-existing Std 10-era backend tests/ruff lints remain.)*
