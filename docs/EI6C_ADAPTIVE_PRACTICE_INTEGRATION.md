# EI-6C — Secure Adaptive Practice Lifecycle Integration

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Policy Version:** `ei6b-adaptive-v1.0`
**Schema Migration Required:** **None** (stateless HMAC-SHA256 signed `selection_token` reuses existing `SECRET_KEY` and `EventRecorderService.idempotency_key` — 100% restart-safe and multi-worker safe).
**Scope:** End-to-end adaptive practice selection, signed token binding, server-scored idempotent submission, active formal/CBT/competitive exam blocking, UI integration, and full Playwright lifecycle E2E. No runtime writes, automatic approvals, model training, new dependencies, full regression, commit, or push.

## 1. Implementation Summary

- **Signed Token Binding & Server-Scored Submission** ([adaptive_mcq_selector_service.py](file:///D:/EduNavika/backend/app/services/adaptive_mcq_selector_service.py), [students.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/students.py)):
  - `POST /api/v1/students/me/adaptive-mcq/next` now returns a **HMAC-SHA256 signed, expiring `selection_token`** (30-min TTL) binding `student_id`, `topic_id`, `question_id`, content fingerprint (`qver`), `verified_difficulty`, `selection_mode`, `is_exploration_stretch`, `policy_version`, and unique `jti`.
  - `POST /api/v1/students/me/adaptive-mcq/submit` verifies signature (constant-time `hmac.compare_digest`), expiry, `student_id` match (`403` on cross-student reuse), question approval (`APPROVED`/`PUBLISHED`), content fingerprint (`409` on stale/edited question), and scores strictly server-side from `q.correct_option`. **Never** trusts client-supplied difficulty, exploration status, or correctness.
  - Persists verified `difficulty`, `selection_mode`, `is_exploration_stretch`, `policy_version`, `question_id`, and `question_fingerprint` through `EventRecorderService.record_event(...)` with `idempotency_key=f"adaptive_mcq:{jti}"`. Duplicate submissions return `duplicate_submission=True` with **zero** extra `LearningEvent` rows.
- **Active Formal Examination Restrictions** (`_check_active_formal_exam`):
  - Blocks both selection and submission while the student has an `IN_PROGRESS` formal longitudinal round (`R1`, `R3`, `R4`, `R5`) **or** an `IN_PROGRESS` `CompetitiveAssessmentSession` (chapter CBT / competitive exam).
- **Frontend UI Integration & Event-Delegation Fix**:
  - Created [AdaptivePracticeCard.ts](file:///D:/EduNavika/frontend/src/features/student/AdaptivePracticeCard.ts) displaying adaptive difficulty badge, `Not empirically calibrated` note, `selection_mode`, explainable `human_readable_reason`, server-verified feedback, and honest `INSUFFICIENT_QUESTION_BANK` states.
  - Mounted inside [LearningProfileCard.ts](file:///D:/EduNavika/frontend/src/features/student/LearningProfileCard.ts) and wired `bindLearningProfileEvents` in [router.ts](file:///D:/EduNavika/frontend/src/routes/router.ts).
  - **Defect caught & fixed by Playwright:** sibling dashboard card refreshes replaced `root.innerHTML`, dropping direct `btn.onclick` handlers. Switched `AdaptivePracticeCard.ts` to **document-level event delegation**.

## 2. Verification Evidence

- **Focused backend pytest** ([test_ei6c_adaptive_lifecycle.py](file:///D:/EduNavika/backend/tests/test_ei6c_adaptive_lifecycle.py) + [test_ei6b_adaptive_mcq_selector.py](file:///D:/EduNavika/backend/tests/test_ei6b_adaptive_mcq_selector.py)):
  - **6 passed, 0 failed, 5 warnings** in `7.23s` (exit code `0`).
  - Covers: tampered token (`422`), cross-student reuse (`403`), server-scored submission, duplicate idempotency (`0` extra `LearningEvent`), stale question version (`409`), active CBT exam blocking selection & submission (`403`), bounded `1-in-5` exploration cap with stable repeated requests, and all EI-6B policy & isolation tests.
- **Playwright Full Adaptive Lifecycle E2E** ([browser_e2e_ei6c_adaptive.py](file:///D:/EduNavika/backend/tests/browser_e2e_ei6c_adaptive.py)):
  - **`EI-6C PLAYWRIGHT ADAPTIVE LIFECYCLE E2E: PASS`** in `14s` (`200 /adaptive-mcq/next` → `200 /adaptive-mcq/submit` → feedback `Correct!` → updated profile `100.0%` → next selection).
  - Screenshot saved in `data/processed/reports/ei6c_e2e_screenshots/ei6c_adaptive_feedback_and_profile.png`.
- **Ruff** across all EI-6C Python files: **`All checks passed!`** (exit code `0`).
- **Frontend TypeScript** (`npm --prefix frontend run typecheck`): **0 errors** (exit code `0`).
- **Frontend Vitest** (`ei5dLearningProfileCard.test.ts` + `sprint6dDashboardAndNav.test.ts`): **2 files passed, 9 passed (9)** in `1.12s` (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**).

## 3. Remaining Limitations

- All `146` `mcq_questions` in `data/edunavika_runtime.db` remain `DRAFT` (`0` approved); live adaptive practice honestly returns `INSUFFICIENT_QUESTION_BANK` until human academic reviewers approve items.
- Item difficulty remains intended metadata (`is_empirically_calibrated=False`); `forgetting_forecast` remains **`NOT_READY`**.
- `selection_token` idempotency relies on `EventRecorderService`'s `idempotency_key` metadata scan within `(student_id, topic_id, event_type)`. For very large event histories (`10k+` rows/topic), a future migration could index `idempotency_key` directly.
