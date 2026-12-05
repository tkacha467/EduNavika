# EduNavika Project Status (Living Document)

**Last Updated:** 2026-12-02  
**Branch / Baseline Commit:** `feat/longitudinal-assessment-engine` (branched from `chore/phase-d-foundation-checkpoint` @ `289ba2a`)

## 1. Subsystem Readiness
| Subsystem | Status | Notes |
|---|---|---|
| Auth, Refresh Rotation, CSRF, IDOR, Authoring RBAC | **Implemented** | `54/54` core security tests pass reproducibly; live HTTP login `JSONResponse` fixed |
| Curriculum, CBT Assessments, PYQ Reviewer | **Implemented** | Persistent CBT sessions + exam-specific marking (`+4/-1`, JEE Adv partial credit) |
| Rule-Based Mastery, Decay & Revision Queue | **Implemented** | Deterministic thresholds & `[1, 3, 7, 14, 30]`-day intervals; `learning_pace=None` |
| Review 1 Frontend SPA (Landing, Register, Onboarding, Showcase) | **Implemented** | `tsc` 0 errors, `41/41` Vitest, `vite build` ok, responsive screenshots verified |
| Teacher Cohort Roster & Admin Portal | **Partial / Planned** | `teacher_profiles` has 0 rows; `TeacherViews.ts` shows honest empty states |
| Release Engineering, CI & Browser E2E (Phase D.6 Checkpoint) | **`LOCAL_READY / PUSH_BLOCKED`** | Resolved 10 strict Ruff findings (`curriculum.py`, `security.py`), removed personal email/dev path (`topic_resolver.py`, `curriculum.py`), verified reproducibility & full local validation on `chore/phase-d-foundation-checkpoint`; remote push blocked until explicit owner confirmation of historical `Login.ts` (`36956ab` / `f1e74c5`) credential rotation/invalidation |
| Teacher Actions Ownership & Package Export Guard | **Implemented (Phase B.1)** | `verify_teacher_ownership` + `get_current_admin` on package export + `12/12` adversarial tests pass |
| Local GGUF SLM & RAG MCQ Generation | **Blocked / Contract-Only** | `llama_cpp` missing; GGUF file is `1,028`-byte dummy; `OllamaGenerator` raises `NotImplementedError` |
| Five-Round Longitudinal Assessment Persistence & State Machine (Phase E.2) | **`IMPLEMENTED_CONTRACTS / E.3_PENDING`** | 6 ORM/Alembic tables (`c9d0e1f2a3b4`), pure state machine (`backend/app/domain/longitudinal/`), `LongitudinalAssessmentService`, `10` acceptance tests pass; public `/api/v1/longitudinal/*` APIs (E.3), item selector (E.3), student UI (E.4), and ML training (F/G) remain planned; protocol constants (`5` items, `0.60`, `5–10d`/`18–28d`) remain unvalidated provisional assumptions |

## 2. Historical, Foundation & Phase E.2 Regression Baselines
- **Historical Protected Asset (`edunavika.db`):** Preserved unchanged at Alembic `b2c3d4e5f6a7` (`5,541,888` bytes, SHA-256 `FF2D36575122BDC1C90EE63390E3DBD8BA5A854EE30FF9EF56FBFAC8E226A3F0`).
- **Latest Validated Foundation (`chore/phase-d-foundation-checkpoint` @ `289ba2a`):** Alembic `b8c9d0e1f2a3` (`32` ORM tables); Backend `631 passed, 4 skipped, 0 failed`; Frontend `41 passed`, `tsc` `0` errors, `vite build` PASS, Playwright E2E PASS, `pip-audit`/`npm audit` `0` CVEs.
- **Current Phase E.2 (`feat/longitudinal-assessment-engine`):** Alembic head `c9d0e1f2a3b4` (`38` ORM tables: `32` foundation + `6` longitudinal tables); `10/10` Phase E.2 acceptance tests + `631` foundation tests (`641 passed, 4 skipped, 0 failed`).
- **Remaining Skips (4):** `test_retrieval_embeddings` (`sentence-transformers` optional package absent), `test_ingestion_scanner::test_full_corpus_pdf_discovery_and_reconciliation_86_books` (31/86 PDFs in `GSEB-Dataset`), `test_ocr_and_structure_auditors` x2 (missing `First Flight` PDF / 31/86 PDFs).
- **Frontend:** `npm run typecheck` (`0` errors), `npm test -- --run` (`41/41` passed across `2` test files), `npm run build` (`PASS`).
