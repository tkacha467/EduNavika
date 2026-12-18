# Sprint 9F — Integrated Academic Validation & Hardening

**Date:** 2026-12-18  
**Branch:** `feat/longitudinal-assessment-engine` (Baseline commit: `7bf49ac`)  
**Scope:** Integrated academic content integrity, competitive examination integrity, study planner hardening, and integrated browser verification on disposable `TEST_ONLY` databases.

## 1. Academic Content Integrity
- Verified explicit approval allowlist (`CurriculumPromotionService.is_learning_content_approved`) requiring `academic_review.status == "HUMAN_APPROVED"` and `purpose_eligibility.student_learning == True`.
- Verified content-fingerprint binding on activation (`content_fingerprint` mismatch skipped as stale).
- Verified historical/staging SQLite reader uses read-only URI mode (`mode=ro&uri=true`).
- Verified Ch. 2 (`Acids, Bases and Salts`) candidate artifact (`data/processed/sprint9b_ch2_acids_bases_salts_candidates.json`) contains `66` items across `5` rounds with balanced answer-key distribution (max-min spread `<= 2` per round).
- No content was auto-approved.

## 2. Competitive Examination Integrity
- Verified official paper/question identity (`exam_paper_id` + `paper_question_number`) and `DROPPED_FULL_MARKS` / numerical tolerance (`numerical_tolerance_epsilon`) scoring in `CompetitiveAssessmentService`.
- Verified immutable historical scoring snapshots: revising an official answer key via `PYQProcessingEngine.reconcile_official_answer_key()` after `submit_assessment()` does **not** alter completed session scores (`total_score` remains `8.0`).

## 3. Study Planner Hardening & Demonstrated Defects Corrected
- **Duplicate recommendation prevention (`LearningNavigatorService.build_study_plan`):** Deduplicates `nav_actions` against already-queued `RevisionPlan` items (`COMPLETE_REVISION` for the same `topic_id`) and by `(action_type, target_ref)`.
- **Future reschedule & rest-day/break respect (`build_study_plan`):** Preserves `scheduled_date` so future-rescheduled revisions are not pulled back onto today; supports `rest_days` (`is_rest_day: True`, `planned_minutes: 0`) and `include_breaks` reserve (`5–10` min when `daily_budget_minutes >= 45`); preserves `0` estimated minutes for `INSUFFICIENT_CONTENT` / `INSUFFICIENT_EVIDENCE`.
- **Rescheduling authorization & state guards (`reschedule_revision_task` & `POST /api/v1/exams/study-planner/reschedule`):** Enforces student ownership (`404` on cross-account), rejects non-`PENDING` revisions (`400`), and rejects past target dates (`400`).
- **Frontend stale async & 403 retry loop fixes:**
  - Added `studyPlannerRequestSeq` guard in `frontend/src/features/student/StudentViews.ts` (`loadStudyPlanner`) so overlapping budget changes discard stale responses.
  - Fixed infinite `403` retry loop in `frontend/src/services/teacherService.ts` (`loadTeacherCohorts`) by setting `teacherDashboardState.cohortsLoaded = true` in the non-abort `catch` path when non-teacher roles (e.g., `REVIEWER`) render shared shell/routes.

## 4. Verification Evidence (Sprint 9F)
- **Focused Backend Pytest (`test_sprint9b`–`test_sprint9f`):** `9 passed, 5 warnings in 9.77s` (FastAPI `on_event` / Starlette `HTTP_422_UNPROCESSABLE_ENTITY` deprecation warnings).
- **Ruff Check:** `All checks passed!` on `learning_navigator_service.py`, `exams.py`, `test_sprint9f_integrated_validation.py`, and `browser_e2e_sprint9f_integrated.py`.
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest (`12` files, `76` tests passed in `2.90s`), Vite production build (`built in 1.16s`).
- **Integrated Playwright E2E (`browser_e2e_sprint9f_integrated.py`, disposable `TEST_ONLY` DB):** `SPRINT 9F INTEGRATED PLAYWRIGHT E2E: PASS` (`21s`, exit code `0`, zero 4xx/5xx API errors across Reviewer queue -> Student dashboard/study planner/budget switch -> Student learn -> Student revision).
- **Protected Historical Database (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

## 5. Remaining Limitations & Sprint 9R Readiness
- **Remaining Limitations:**
  - Persistent `data/edunavika_runtime.db` was not modified in Sprint 9F; all newly authored Ch. 2 candidates remain `DRAFT` (`0` formally approved research items, `0` consented pilot observations, `SCIENTIFIC_ML_TRAINING: NOT_READY`).
  - Browser E2E used isolated `TEST_ONLY` fixtures and did not claim genuine academic approval or scientific validation.
  - Pre-existing FastAPI `@app.on_event` and Starlette `HTTP_422_UNPROCESSABLE_ENTITY` deprecation warnings remain as tracked technical debt.
- **Sprint 9R Readiness:** **READY** for full regression, final release gate verification, and selective local checkpointing.
