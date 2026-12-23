# EI-4C — Durable Batch Processing & Academic Reviewer Workflow

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**New Alembic Migration:** `m9b0c1d2e3f4` (revises `l8a9b0c1d2e3`, reversible, SQLite & PostgreSQL portable)
**Scope:** Replaces the EI-4B in-memory batch registry with durable SQLAlchemy persistence, atomic job claiming, interrupted-job lease recovery, explicit execution authorization (live LLM disabled by default), and complete academic reviewer batch/edit/revalidate UI. No Redis/Celery, no bulk live generation, no runtime DB migration, no automatic approvals, no full regression, no commit/push.

## 1. Implementation Summary

### Database Model & Migration
- [assessment_models.py](file:///D:/EduNavika/backend/app/models/assessment_models.py) & [__init__.py](file:///D:/EduNavika/backend/app/models/__init__.py):
  - Added `MCQDraftBatch` (`mcq_draft_batches`) storing `idempotency_key` (unique), `status`, `created_by_user_id`, curriculum/config columns, `max_retries`, `retry_count`, `cancel_requested`, `claimed_by`, `claimed_at`, `lease_expires_at`, `execution_authorized`, `authorized_by_user_id`, `authorized_at`, progress counters, `created_question_ids`, `errors`, `failure_reason`, `started_at`, `finished_at`.
- [m9b0c1d2e3f4_ei4c_mcq_draft_batches.py](file:///D:/EduNavika/backend/alembic/versions/m9b0c1d2e3f4_ei4c_mcq_draft_batches.py):
  - Portable SQLite/PostgreSQL DDL using `sa.text("false")` server defaults, explicit foreign keys, unique constraint on `idempotency_key`, and full `downgrade()`.

### Service & API
- [batch_drafting_service.py](file:///D:/EduNavika/backend/app/services/batch_drafting_service.py):
  - Removed in-memory `_batches` / `_idempotency_index` completely; all state lives in `mcq_draft_batches`.
  - **Atomic claiming:** `claim_batch(batch_id, worker_id, lease_seconds)` performs a conditional `UPDATE ... WHERE status='QUEUED' AND cancel_requested=false`.
  - **Interrupted-job recovery:** `recover_interrupted_batches(now)` re-queues expired `RUNNING` batches while `retry_count < max_retries` or marks `FAILED` with `LEASE_EXPIRED_MAX_RETRIES_EXCEEDED`.
  - **Restart-safe deduplication:** commits per persisted slot and skips any slot whose `generation_version` already exists in `mcq_questions`, alongside SHA-256 and semantic Jaccard duplicate checks.
  - **Explicit authorization & live LLM guard:** `authorize_batch_execution(batch_id, authorized_by)` records reviewer approval for execution; `EDUNAVIKA_ALLOW_LIVE_BATCH_LLM` defaults to `"false"`.
- [academic_review.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/academic_review.py):
  - Updated batch endpoints (`POST /mcq/batches`, `GET /mcq/batches`, `GET /mcq/batches/{batch_id}`, `POST /mcq/batches/{batch_id}/authorize`, `POST /mcq/batches/{batch_id}/cancel`) to use the durable DB-backed service with strict `REVIEWER`/`ADMIN` RBAC.

### Academic Reviewer UI
- [AcademicContentReviewPanel.ts](file:///D:/EduNavika/frontend/src/features/teacher/AcademicContentReviewPanel.ts):
  - Added **Durable MCQ Generation Batches (`#mcqBatchSection`)** to queue batches, inspect persisted progress, authorize, and cancel batches.
  - Added **Inline Correction & Revalidation** editor (stem, options A–D, correct key, explanation, optional `math_check_expression`, review notes) wired to `POST /academic-review/mcq/{id}/revalidate`.
  - Renders persisted **`review_history` Audit History** and keeps `Approve` disabled on `VALIDATION_FAILED` items.

## 2. Verification Evidence

- **Focused pytest** ([test_ei4c_durable_batches.py](file:///D:/EduNavika/backend/tests/test_ei4c_durable_batches.py) + [test_ei4b_batch_drafting_reviewer.py](file:///D:/EduNavika/backend/tests/test_ei4b_batch_drafting_reviewer.py)):
  - **7 passed, 0 failed, 14 warnings** in `14.24s` (exit code `0`).
  - Verified: reversible migration (`l8a9b0c1d2e3 -> m9b0c1d2e3f4 -> l8a9b0c1d2e3 -> m9b0c1d2e3f4`), restart recovery & slot dedup, retry exhaustion, concurrent atomic claiming (2 racing threads, exactly 1 winner), idempotency, cancellation, explicit authorization (`live_llm_enabled=False`), RBAC (`STUDENT -> 403`), inline correction/revalidate, stale fingerprint (`409`), and approval audit history.
- **Ruff** across all EI-4C backend/migration/test files:
  - **`All checks passed!`** (exit code `0`).
- **Frontend TypeScript** (`npm --prefix frontend run typecheck`):
  - **0 errors** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged).

## 3. Remaining Limitations

- Migration `m9b0c1d2e3f4` has **not** been applied to the persistent runtime database (`data/edunavika_runtime.db`) or PostgreSQL test DB yet — controlled backup + clone-test + upgrade is deferred to an explicitly authorized step.
- Live LLM batch execution remains disabled by default (`EDUNAVIKA_ALLOW_LIVE_BATCH_LLM=false`); no background worker loop is started automatically.
- Pre-existing warnings remain (FastAPI `on_event`, SwigPy, Alembic `path_separator`, Starlette `HTTP_422_UNPROCESSABLE_ENTITY`).
