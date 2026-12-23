# EI-6R — Final Adaptive Engine Security & Concurrency Verification

**Date:** December 22, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Policy Version:** `ei6b-adaptive-v1.0`
**Status:** **`ADVERSARIAL_VERIFICATION_PASS`**

> No runtime DB writes, migrations, model training, automatic approvals, new dependencies, full regression, commit, or push were performed.

## 1. Confirmed Defects Found & Fixed

1. **Non-deterministic `jti` allowed mastery inflation across multiple tokens (`adaptive_mcq_selector_service.py`)**
   - **Defect:** Each call to `/next` generated a random `uuid4().hex` `jti`. Calling `/next` repeatedly without submitting issued distinct tokens for the same `(student_id, topic_id, question_id)` state — submitting all of them could insert multiple `LearningEvent` rows and inflate mastery without new learning evidence.
   - **Fix:** `jti` is now deterministically hashed from `policy_version : student_id : topic_id : question_id : eval_count : qver`. Multiple tokens issued at the same evidence state share one `jti` and record at most **1** `LearningEvent`.

2. **Hardcoded fallback signing key (`adaptive_mcq_selector_service.py`)**
   - **Defect:** `sign_selection_token` / `verify_selection_token` fell back to `"edunavika-dev-fallback-key"` if `settings.SECRET_KEY` was empty.
   - **Fix:** Added `_require_signing_key()` failing closed with `RuntimeError("SECRET_KEY_REQUIRED_FOR_SELECTION_TOKEN")`.

3. **Missing post-issuance curriculum & reserved-item re-checks on submission (`adaptive_mcq_selector_service.py`)**
   - **Defect:** `submit_adaptive_mcq(...)` did not re-check `RecommendationEngineService.is_eligible_curriculum_topic(...)` or `LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(...)`.
   - **Fix:** Both guards are now enforced at submission time (`403` on standard change or newly reserved formal item).

4. **Same-process concurrent submission race (`adaptive_mcq_selector_service.py`)**
   - **Fix:** Added an in-process keyed mutex (`_get_submit_lock(idem_key)`) serializing concurrent submissions for the same `idempotency_key` before check-then-insert.

5. **Missing async epoch guard on `AdaptivePracticeCard.ts`**
   - **Defect:** Account switch / logout mid-flight could let a stale `/next` or `/submit` response overwrite the new student's state.
   - **Fix:** Added `adaptiveEpoch` incremented in `resetAdaptivePracticeCardCache()` and checked after every `await request(...)`.

## 2. Verification Evidence

- **Bounded Adversarial Pytest Suite** ([test_ei6r_adaptive_security.py](file:///D:/EduNavika/backend/tests/test_ei6r_adaptive_security.py), [test_ei6c_adaptive_lifecycle.py](file:///D:/EduNavika/backend/tests/test_ei6c_adaptive_lifecycle.py), [test_ei6b_adaptive_mcq_selector.py](file:///D:/EduNavika/backend/tests/test_ei6b_adaptive_mcq_selector.py)):
  - **9 passed, 0 failed, 7 warnings** in `14.47s` (exit code `0`).
  - Verified:
    - Multiple tokens without new evidence share deterministic `jti` → **1** `LearningEvent` created (`2` marked `duplicate_submission=True`).
    - Concurrent submission of same token across 2 racing threads on separate sessions → **1** `LearningEvent`, `[False, True]`, `0` errors.
    - Empty `SECRET_KEY` fails closed (`SECRET_KEY_REQUIRED_FOR_SELECTION_TOKEN`), expired token rejected (`422`), tampered token rejected (`422`), cross-student replay rejected (`403`), approval revocation rejected (`403`), post-issuance standard change rejected (`403`), post-issuance formal longitudinal reservation rejected (`403`), stale question edit rejected (`409`).
    - Active CBT/competitive & longitudinal round blocking, `<= 1 in 5` exploration cap, zero answer leakage, and `INSUFFICIENT_QUESTION_BANK` on `DRAFT`-only pool.
- **Ruff** on `adaptive_mcq_selector_service.py` & `test_ei6r_adaptive_security.py`: **`All checks passed!`** (exit code `0`).
- **Frontend TypeScript** (`npm --prefix frontend run typecheck`): **0 errors** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**).

## 3. Proposed Schema for Cross-Process Durable Atomic Idempotency (Not Implemented Yet)

The in-process keyed lock protects same-process threads only. For **multi-worker / multi-container PostgreSQL deployments**, the following additive Alembic migration is proposed before authorizing production scaling:

```sql
ALTER TABLE learning_events ADD COLUMN idempotency_key VARCHAR(128) NULL;
CREATE UNIQUE INDEX uq_learning_events_idempotency_key
    ON learning_events (idempotency_key);
```

- **Why:** Allows atomic DB-enforced duplicate rejection (`IntegrityError` catch → return existing row) across arbitrary workers and replaces the current JSON metadata scan over `(student_id, topic_id, event_type)`.
- **Compatibility:** Both SQLite and PostgreSQL treat `NULL` values as distinct in unique indexes, so all legacy rows remain untouched.

## 4. Remaining Limitations

- All `146` `mcq_questions` in `data/edunavika_runtime.db` remain `DRAFT` (`0` approved); live adaptive selection returns `INSUFFICIENT_QUESTION_BANK` until human academic reviewers approve items.
- Cross-process DB-level unique `idempotency_key` on `learning_events` awaits owner authorization (proposed above).
- `forgetting_forecast` remains **`NOT_READY`**.
