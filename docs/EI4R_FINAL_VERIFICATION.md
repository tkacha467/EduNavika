# EI-4R — Targeted Batch Infrastructure Safety Verification

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Migration Head (disposable only):** `m9b0c1d2e3f4` (revises `l8a9b0c1d2e3`)
**Scope:** Lease renewal & ownership fencing, DB-level slot uniqueness, execution authorization, cancellation during inference, idempotency-key payload conflict detection, Playwright reviewer correction/revalidation/batch UI verification, and disposable runtime clone migration round-trip. No persistent runtime migration, no historical DB modification, no bulk live generation, no new dependencies, no full regression, no commit/push.

## 1. Confirmed Defects Found & Fixed

1. **Missing lease renewal & ownership fencing (`batch_drafting_service.py`)**
   - **Defect:** An expired worker waking from `llm_runner(...)` could still insert a question and overwrite `persisted_count`, `status`, and `claimed_by` after another worker reclaimed the batch.
   - **Fix:** Added `renew_lease(batch_id, worker_id, lease_seconds)` and `_has_active_ownership(...)`, checked before inference, immediately after inference returns, and via an ownership-fenced conditional `UPDATE ... WHERE id=:id AND status='RUNNING' AND claimed_by=:worker_id AND cancel_requested=false AND lease_expires_at>=:now` inside the same transaction as question persistence. Fenced workers roll back and return `fenced_out=True` without mutating batch state.

2. **Missing DB-level slot uniqueness (`assessment_models.py`, `m9b0c1d2e3f4_ei4c_mcq_draft_batches.py`)**
   - **Runtime audit finding:** Disposable clone check revealed `146` existing `mcq_questions` in `data/edunavika_runtime.db` share `(topic_id, generation_version='g10-ref-import:legacy-PUBLISHED')`, so adding a unique constraint on `mcq_questions` would have failed migration.
   - **Fix:** Added dedicated portable table **`mcq_draft_batch_slots`** (`MCQDraftBatchSlot`) with `UniqueConstraint("batch_id", "slot_index", name="uq_mcq_draft_batch_slot")` and FKs to `mcq_draft_batches.id` and `mcq_questions.id`, inserted atomically with `MCQQuestion`, `QuestionHistory`, and batch progress update.

3. **Cancellation during inference (`batch_drafting_service.py`)**
   - **Defect:** `cancel_requested` was only checked before calling `llm_runner(...)`, allowing an in-flight inference cancelled mid-request to persist its output.
   - **Fix:** Added post-inference ownership/cancellation check before any persistence; cancelled in-flight batches roll back cleanly, transition to `CANCELLED`, and persist `0` questions for the cancelled slot.

4. **Idempotency-key payload conflict not checked (`batch_drafting_service.py`, `academic_review.py`)**
   - **Defect:** Reusing an `idempotency_key` with different batch parameters silently returned the original batch.
   - **Fix:** Added `_matches_request(...)` comparing grade, subject, chapter, topic, difficulty, question count, language, and edition; mismatches raise `RuntimeError("IDEMPOTENCY_KEY_PAYLOAD_CONFLICT: ...")` mapped to **`409 Conflict`**.

5. **Execution authorization check (`batch_drafting_service.py`)**
   - **Fix:** Added explicit `require_authorization: bool = False` gate on `execute_batch(...)` raising `PermissionError("BATCH_EXECUTION_NOT_AUTHORIZED: ...")` when `execution_authorized` is `False`.

## 2. Verification Evidence

- **Focused pytest suite** (`.venv\Scripts\python.exe -m pytest backend/tests/test_ei4r_safety_verification.py backend/tests/test_ei4c_durable_batches.py backend/tests/test_ei4b_batch_drafting_reviewer.py --tb=short -v`):
  - **11 passed, 0 failed, 18 warnings** in `22.53s` (exit code `0`).
  - Verified:
    - `test_ei4r_ownership_fencing_blocks_expired_worker` — expired Worker A wakes after Worker B claims & completes; Worker A returns `fenced_out=True`, only Worker B's question & slot row exist.
    - `test_ei4r_db_slot_uniqueness_constraint` — duplicate `(batch_id, slot_index)` raises `IntegrityError`.
    - `test_ei4r_auth_gate_cancel_during_inference_and_idempotency_conflict` — `PermissionError` before authorize, `CANCELLED` with `persisted_count=0` on mid-inference cancel, `409 Conflict` on mismatched idempotency-key payload.
    - `test_ei4r_disposable_runtime_clone_migration_roundtrip` — cloned `data/edunavika_runtime.db` (`l8a9b0c1d2e3`) upgraded to `m9b0c1d2e3f4` (`mcq_draft_batches` + `mcq_draft_batch_slots` present, `PRAGMA integrity_check == 'ok'`, `146` `mcq_questions` and all `users` preserved), downgraded cleanly to `l8a9b0c1d2e3`, and re-upgraded to `m9b0c1d2e3f4` (`ok`).
- **Playwright Reviewer Workflow E2E** (`.venv\Scripts\python.exe backend/tests/browser_e2e_ei4r_reviewer_workflow.py`):
  - **`EI-4R PLAYWRIGHT REVIEWER WORKFLOW E2E: PASS`** in `19s` (exit code `0`).
  - Verified disabled `Approve` on `VALIDATION_FAILED` -> inline edit options & explanation -> **Save & Revalidate** -> `VALIDATION_PASSED`, `Approve` enabled, `REVALIDATED` shown in Audit History -> **Queue Batch** (`QUEUED`) -> **Cancel** (`CANCELLED`).
  - Screenshots saved in `data/processed/reports/ei4r_e2e_screenshots/`: `ei4r_revalidated_passed.png`, `ei4r_batch_cancelled.png`.
- **Ruff** across all EI-4R Python files: **`All checks passed!`** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged).

## 3. Remaining Limitations

- Migration `m9b0c1d2e3f4` has been verified on disposable clones only; persistent `data/edunavika_runtime.db` remains at `l8a9b0c1d2e3` and PostgreSQL has not yet been migrated to `m9b0c1d2e3f4`.
- Live LLM batch execution remains disabled by default (`EDUNAVIKA_ALLOW_LIVE_BATCH_LLM=false`).
- Pre-existing deprecation warnings remain (`@app.on_event`, SwigPy, Alembic `path_separator`, Starlette `HTTP_422_UNPROCESSABLE_ENTITY`).
