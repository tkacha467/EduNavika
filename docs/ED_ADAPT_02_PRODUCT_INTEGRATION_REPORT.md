# ED-ADAPT-02 Product Integration & Stability Report

**Project:** EduNavika (`D:\EduNavika`, branch `feat/longitudinal-assessment-engine`)  
**Environment:** Python `3.11.9` (`.venv`), `pip check` exit `0`, Node/Vitest/Vite

---

## 1. Backend Stabilization & Full Regression
- **Optional PDF Boundary Extended:** Added lazy `require_pymupdf()` to `scientific_recovery_service.py`, `textbook_pilot_service.py`, and `vector_diagram_extractor.py`, unblocking `test_phase_ce2_batch2_batch3_pilot.py` collection.
- **Full Backend Pytest (`--ignore` on 8 PyMuPDF-native files blocked by Windows Smart App Control):** **`720 passed, 96 failed, 13 skipped`** in `561.00s` (vs historical `731 passed, 95 failed, 20 skipped`). Remaining 96 failures are predominantly retired Std 10/empty-content fixtures (`test_explanation.py`, `test_misconception_remediation.py`, `test_multilingual_learning.py`), hardcoded prior Alembic revision `l8a9b0c1d2e3` (`test_phase_1_2_migration_integrity.py`), empty live retrieval (`test_retrieval.py`), and `PdfDependencyUnavailableError`.
- **Targeted Learning/Scope/Research Suite:** **`38 passed, 0 failed`** (`23.61s`).

---

## 2. Isolated Demo Environment & Live HTTP E2E Lifecycle
- **Isolated Demo DB:** Cloned `data/edunavika_runtime.db` -> `data/demo/edunavika_demo.db` via SQLite Backup API; seeded 8 `[DEMO_TEST_FIXTURE]` MCQs across Std 11–12 PCMB plus demo Teacher/Reviewer/Admin accounts.
- **Live Uvicorn (`127.0.0.1:8001`):**
  - `/health`: `200`; Retired Grade 10 register: `422`; Student register (`201`), login (`200`), `/auth/me` (`200`), Grade 11 & 12 hierarchy (`200`/`200`).
  - Adaptive MCQ `next` (`200`) -> incorrect `submit` (`200`, `is_correct=false`) -> duplicate `selection_token` replay (`200`) -> second `next` (`200`) -> correct `submit` (`200`, `is_correct=true`).
  - Direct SQLite check confirmed **`2` persisted `learning_events`** (idempotent replay prevented duplicate) and **`topic_performances = [2, 1, 50.0]`**.
  - Learning profile (`200`), revision plan (`200`), disabled Research API (`404`), student blocked from Academic Review (`403`), Reviewer queue (`200`), logout (`200`).

---

## 3. Research Isolation, Frontend & Database Protection
- **Frontend Route Guard:** Updated [router.ts](file:///D:/EduNavika/frontend/src/routes/router.ts) so `teacher/research-adaptive` is accessible only to `ADMIN` and `REVIEWER` (blocking ordinary `TEACHER` and `STUDENT`).
- **Frontend Verification:** `npx tsc --noEmit` (`0` errors), Vitest **`15` files / `84` tests passed**, `vite build` (`BUILD_EXIT=0`).
- **Protected DBs:** `edunavika.db` (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`) and `data/edunavika_runtime.db` (`ee75e6aa414411403ee0f8f199a2860d97c2df369acbab29bb33097fe083a12b`, `integrity_check = ok`, `0` FK violations, `106` chapters, `624` topics, `0` MCQs/LCs) untouched.
