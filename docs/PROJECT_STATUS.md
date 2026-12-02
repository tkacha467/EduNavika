# EduNavika Project Status (Living Document)

**Last Updated:** 2026-11-30  
**Branch / Baseline Commit:** `chore/phase-d-foundation-checkpoint` (branched from `master` @ `f1e74c5a447d568b9b6898a7101f2e122cdf3911`)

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
| ML Forgetting Model & 5-Round Controller | **Planned Research** | Feature extractor (`PointInTimeFeatureExtractor`) ready; awaits multi-week cohort labels |

## 2. Historical & Current Regression Baseline (Phase C.1R Verified)
- **Alembic Head:** `b8c9d0e1f2a3` (reconciled `learning_quests` & `users.role` `VARCHAR(8)` parity across fresh installs, historical upgrades, and `Base.metadata`).
- **Complete Backend Regression Suite (`pytest backend/tests` outside sandbox):** **`616 passed, 4 skipped, 0 failed, 0 errors`** across `620` total tests (includes `5` new Phase C.1R schema parity & migration-backed E2E workflow tests).
- **Remaining Skips (4):** `test_retrieval_embeddings` (`sentence-transformers` optional package absent), `test_ingestion_scanner::test_full_corpus_pdf_discovery_and_reconciliation_86_books` (31/86 PDFs in `GSEB-Dataset`), `test_ocr_and_structure_auditors` x2 (missing `First Flight` PDF / 31/86 PDFs).
- **Frontend:** `npm run typecheck` (`0` errors), `npm test -- --run` (`41/41` passed across `2` test files), `npm run build` (`PASS`).
- **Canonical DB Integrity:** `D:\EduNavika\edunavika.db` untouched (`5,541,888` bytes, Alembic `b2c3d4e5f6a7`, SHA-256 `FF2D36575122BDC1C90EE63390E3DBD8BA5A854EE30FF9EF56FBFAC8E226A3F0`).
