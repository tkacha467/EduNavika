# EI-4B — Controlled Batch Drafting & Academic Reviewer QA Integration

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Bounded, idempotent, cancellable `DRAFT` MCQ batch generation integrated with the existing `AcademicReviewService` API and Reviewer UI (no bulk live LLM generation, no new dependencies, no Alembic migrations, no production DB writes, no auto-approval, no commit/push).

> **Academic Integrity Boundary:** Every generated question is persisted strictly as `status="DRAFT"` with `formal_assessment_eligible=False`. `VALIDATION_FAILED` items are **hard-blocked** from approval (both formal research and practice-only) until corrected, revalidated, and explicitly approved by an authorized human `REVIEWER`/`ADMIN`.

## 1. Implementation Summary

### New Files
- [batch_drafting_service.py](file:///D:/EduNavika/backend/app/services/batch_drafting_service.py)
  - Reuses `TextbookRAGService` (`from_learning_contents`, `retrieve`, `is_academically_eligible_chunk`, `DIFFICULTY_LEVELS`), `QuestionQualityValidator.validate_scientific_quality(...)`, `CurriculumMappingRegistry` alias resolution, stem Jaccard duplicate screening from `ContentAuthoringFactory`, and `AcademicReviewService.mcq_content_fingerprint`.
  - **Batch lifecycle states:** `QUEUED`, `RUNNING`, `COMPLETED`, `PARTIAL_FAILURE`, `FAILED`, `CANCELLED`.
  - **Controls:** configurable `standard_grade`, `subject_code`, `chapter_id`, `topic_id`, `intended_difficulty`, `question_count` (`1..25`), `language`, `edition`, `idempotency_key`, bounded `max_retries` (`0..2`), mid-run and queued cancellation, progress counters, and exact SHA-256 + semantic Jaccard duplicate prevention.
  - **Zero-migration persistence:** stores `generation_batch_id`, `generation_model`, `generation_version`, `intended_difficulty`, `difficulty_is_empirically_calibrated=False`, textbook `citation`, `source_fingerprint`, `math_check_expression`, `validation_outcome`, `validation_warnings`, `validation_errors`, `validation_checks`, and `review_history` inside `QuestionHistory.generation_metadata`.
- [test_ei4b_batch_drafting_reviewer.py](file:///D:/EduNavika/backend/tests/test_ei4b_batch_drafting_reviewer.py)
  - Unit, API, RBAC, idempotency, cancellation, partial-failure, retry, duplicate prevention, fingerprint conflict (`409`), `VALIDATION_FAILED` approval block (`422`), revalidation, audit history, and student-content isolation tests.
- [browser_e2e_ei4b_reviewer_qa.py](file:///D:/EduNavika/backend/tests/browser_e2e_ei4b_reviewer_qa.py)
  - Playwright E2E workflow on a disposable `TEST_ONLY` database with mocked LLM responses verifying `/#/teacher/review`, `#mcqQaSection`, all 4 filters, disabled `Approve` buttons on `VALIDATION_FAILED`, and enabled `Approve` buttons on `VALIDATION_PASSED`.

### Modified Files
- [academic_review_service.py](file:///D:/EduNavika/backend/app/services/academic_review_service.py)
  - Extended `list_mcq_review_queue(...)` with filters for `subject_id`, `chapter_id`, `difficulty`, `validation_outcome`, and `batch_id`, enriching items with full EI-4A/EI-4B metadata and `review_history`.
  - Added `revalidate_mcq_question(...)` to apply optional edits, re-run EI-4A scientific validation, reset to `DRAFT` / `formal_assessment_eligible=False`, update `QuestionHistory` hash & metadata, and append a `REVALIDATED` audit entry.
  - Updated `submit_mcq_review_decision(...)` to **hard-block** `APPROVE` whenever scientific validation returns `VALIDATION_FAILED` (even when `formal_assessment_eligible=False`), preserve `expected_content_fingerprint` conflict checks (`409`), and append every decision to `review_history`.
- [academic_review.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/academic_review.py)
  - Extended `GET /api/v1/academic-review/mcq-queue` with `subject_id`, `chapter_id`, `difficulty`, `validation_outcome`, and `batch_id` query parameters.
  - Added reviewer-only endpoints (`REVIEWER` or `ADMIN` required):
    - `POST /api/v1/academic-review/mcq/{question_id}/revalidate`
    - `POST /api/v1/academic-review/mcq/batches`
    - `GET /api/v1/academic-review/mcq/batches/{batch_id}`
    - `POST /api/v1/academic-review/mcq/batches/{batch_id}/cancel`
- [AcademicContentReviewPanel.ts](file:///D:/EduNavika/frontend/src/features/teacher/AcademicContentReviewPanel.ts)
  - Added `#mcqSubjectFilter`, `#mcqChapterFilter`, `#mcqDifficultyFilter`, and `#mcqOutcomeFilter`.
  - Displays `validation_outcome` badge, batch ID, intended difficulty, model, textbook citation & source fingerprint, validation errors/warnings.
  - Disables `Approve` buttons when `validation_outcome === 'VALIDATION_FAILED'` and adds a **Revalidate** action button.

## 2. Verification Evidence

- **Focused pytest** (`.venv\Scripts\python.exe -m pytest backend/tests/test_ei4b_batch_drafting_reviewer.py backend/tests/test_ei4a_scientific_validation.py backend/tests/test_ei2_textbook_rag.py --tb=short -v`):
  - **16 passed, 0 failed, 8 warnings** in `6.08s` (exit code `0`).
- **Playwright Reviewer QA E2E** (`.venv\Scripts\python.exe backend/tests/browser_e2e_ei4b_reviewer_qa.py`):
  - **`EI-4B PLAYWRIGHT REVIEWER QA E2E: PASS`** in `16s` (exit code `0`).
  - Screenshots captured in `data/processed/reports/ei4b_e2e_screenshots/`:
    - `ei4b_reviewer_validation_failed.png`
    - `ei4b_reviewer_validation_passed.png`
- **Ruff** across all EI-4B backend/test files:
  - **`All checks passed!`** (exit code `0`).
- **Frontend TypeScript** (`npm --prefix frontend run typecheck`):
  - **0 errors** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged).

## 3. Remaining Blockers / Limitations

- Batch lifecycle state (`_batches` and `_idempotency_index`) is currently stored in an **in-process thread-safe registry** to avoid adding a schema migration in EI-4B; durable cross-worker/restart batch tracking will require a dedicated table in a future migration-authorized phase.
- The HTTP `POST /api/v1/academic-review/mcq/batches` endpoint creates and tracks `QUEUED` batch records without auto-launching bulk live LLM generation; live execution remains explicitly opt-in via `BatchDraftingService.run_batch(..., llm_runner=...)`.
- One existing deprecation warning (`HTTP_422_UNPROCESSABLE_ENTITY` vs `HTTP_422_UNPROCESSABLE_CONTENT` in Starlette) appears alongside the 7 pre-existing FastAPI/SwigPy warnings.
- Reviewer UI `Revalidate` button triggers revalidation of the persisted item; an inline field-editing modal inside the MCQ panel is deferred to a follow-up UI polish pass.
