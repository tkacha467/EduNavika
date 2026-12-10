# EduNavika Project Status (Living Document)

**Last Updated:** 2026-12-06  
**Branch / Baseline Commit:** `feat/longitudinal-assessment-engine` (at `7c2e7a7`, branched from `chore/phase-d-foundation-checkpoint` @ `289ba2a`)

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
| Five-Round Longitudinal Assessment Engine (Phases E.1–E.5) | **`ENGINEERING_PASS / PILOT_NOT_READY`** | `d0e1f2a3b4c5` (`38` ORM tables + `mcq_questions` quality/review/eligibility fields), `LongitudinalQuestionSelector` (`STRICT_RESEARCH` requires `formal_assessment_eligible` + `language` + `reviewer_id`/`reviewed_at`), `QuestionQualityValidator` (`12` checks, `DRAFT`-only), full R1–R5 browser E2E pass; **Research Pilot `NOT_READY`**: `0` formally verified items (`330`-item target across 5 Grade 10 Science topics) and institutional/guardian approvals not yet obtained |
| Longitudinal Research Dataset Pipeline (Phase F) | **`DATASET_ENGINEERING_PASS / TRAINING_NOT_READY`** | `longitudinal_contracts.py` + `longitudinal_pipeline.py` (`LongitudinalObservationBuilder`, `LongitudinalFeatureExtractor`, `LongitudinalDatasetDiagnosticsBuilder`, `LongitudinalPartitionValidator`, `LongitudinalDatasetExporter`); **`SCIENTIFIC_MODEL_TRAINING_READINESS: NOT_READY`** (0 real consented observations) |
| Std 11–12 NCERT & Competitive Exam Corpus Discovery (Phase CE.1) | **`PARTIAL / DISCOVERY_COMPLETE`** | `13` Std 11–12 Science PDFs + `64` JEE/NEET PDFs (`2007–2025`) inventoried in `data/processed/reports/ce1_corpus_inventory.json`; `edunavika.db` (`80` Std 10 MCQs, `272` PYQs) audited; **Missing**: `2026` JEE Adv, **all** JEE Main (2015–2026), NEET `2015`/`2025`/`2026`, and standalone official answer keys |
| Textbook Extraction, Region Recovery, 2D Formula OCR & Controlled Staging (Phases CE.2, CE.2R, CE.3A & CE.3B) | **`SECURITY_PASS / STAGING_COMPLETE`** | Resolved CSRF/replay security regressions (`75/75` security+migration tests pass); fixed `Std-11_Maths` blank vs vector/scanned classification (`121` reclassified `NEEDS_OCR`, `1` genuine `BLANK`) & multi-anchor TOC alignment (`Ch 1` at p. `14`); staged all **`13` Std 11–12 textbooks (`2,803` physical pages, `99` chapters, `464` topics/concepts, `598` regions)** into isolated `data/ce3b_staging.db` (`ce3b_13_books_corpus_manifest.json`); **`SCIENTIFIC_CONTENT_VERIFICATION: NOT_READY`**, **`STUDENT_CONTENT_PUBLICATION: NOT_READY`**, **`QUESTION_GENERATION_READINESS: NOT_READY`** |

## 2. Historical, Foundation & Phase E.5 Regression Baselines
- **Historical Protected Asset (`edunavika.db`):** Preserved unchanged at Alembic `b2c3d4e5f6a7` (`5,541,888` bytes, SHA-256 `FF2D36575122BDC1C90EE63390E3DBD8BA5A854EE30FF9EF56FBFAC8E226A3F0`).
- **Latest Validated Foundation (`chore/phase-d-foundation-checkpoint` @ `289ba2a`):** Alembic `b8c9d0e1f2a3` (`32` ORM tables); Backend `631 passed, 4 skipped, 0 failed`; Frontend `41 passed`, `tsc` `0` errors, `vite build` PASS, Playwright E2E PASS, `pip-audit`/`npm audit` `0` CVEs.
- **Current Phase E.5 (`feat/longitudinal-assessment-engine`):** Alembic head `d0e1f2a3b4c5` (`38` ORM tables); Backend `652 passed, 4 skipped, 0 failed`; Frontend `45 passed` (`3` Vitest files), `tsc` `0` errors, `vite build` PASS, `browser_e2e_longitudinal.py` (full R1–R5) & `browser_e2e_suite.py` PASS.
- **Remaining Skips (4):** `test_retrieval_embeddings` (`sentence-transformers` optional package absent), `test_ingestion_scanner::test_full_corpus_pdf_discovery_and_reconciliation_86_books` (31/86 PDFs in `GSEB-Dataset`), `test_ocr_and_structure_auditors` x2 (missing `First Flight` PDF / 31/86 PDFs).
- **Frontend:** `npm run typecheck` (`0` errors), `npm test -- --run` (`41/41` passed across `2` test files), `npm run build` (`PASS`).
