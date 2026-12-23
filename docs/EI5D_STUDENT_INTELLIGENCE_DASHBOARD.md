# EI-5D — Student Intelligence Dashboard Integration

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Hardened server-side MCQ scoring fallback in `POST /api/v1/attempts`, integrated `GET /api/v1/students/me/learning-profile` into the existing student dashboard (`StudentViews.ts`), verified empty & populated profiles via Playwright E2E, and preserved strict epistemic separation (`Observed` vs `Heuristic Estimate` vs `Forgetting ML: NOT_READY`). No runtime writes, migrations, model training, new dependencies, full regression, commit, or push.

## 1. Security Pre-Check Defect Fixes (`attempts.py`)

Before UI integration, the EI-5C `MCQQuestion` scoring fallback in [attempts.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/attempts.py) was audited and hardened:
- **Unknown `mcq_id`:** previously fell through to client-provided `is_correct`/`score`; now raises **`404 Not Found`**.
- **Unpublished / `DRAFT` / `REJECTED` question:** now raises **`403 Forbidden`** unless `status == QuestionStatus.APPROVED`.
- **Unauthorized curriculum topic:** now validates `RecommendationEngineService.is_eligible_curriculum_topic(db, student, topic)` and raises **`403 Forbidden`** if outside the student's standard.
- **Topic mismatch:** raises **`400 Bad Request`**.
- **Client spoofing:** server-side scoring always overrides client-provided `is_correct`/`score`.

## 2. Frontend Dashboard Integration

- **[LearningProfileCard.ts](file:///D:/EduNavika/frontend/src/features/student/LearningProfileCard.ts)** (new, modular component):
  - Integrates `GET /api/v1/students/me/learning-profile` with `#lpSubjectFilter` and `#lpTopicFilter`.
  - Clearly distinguishes:
    - **Observed telemetry:** accuracy, recent accuracy, EWMA, trend, avg response time, practice gap & consistency CV, hint telemetry (`Unknown` vs explicit count/rate), repeated mistakes & resolution rate, and observed-only accessible SVG bar chart (`role="img"`, `aria-label`, never rendered when no evaluative events exist).
    - **Heuristic estimate:** topic-level mastery badge & retention risk with explicit `"Topic-level estimate only (concept mastery not inferred)"` note, plus `Due Revisions` count reused from existing `revisionPlanState.data`.
    - **Longitudinal R1–R5 progress:** round pills (`R1`–`R5`), display-only `R3 → R4` delta, and `UNASSISTED` / `INTERVENTION_ASSISTED` classification.
    - **Scientific prediction:** explicit **`Forgetting ML: NOT_READY`** badge (`probability=null`, never fabricated).
  - Includes loading state (`role="status"`), empty/insufficient-evidence state, error state with Retry (`#btnLpRetry`), subtle CSS hover transitions, `@media (prefers-reduced-motion: reduce)` support, and epoch-guarded `resetLearningProfileCache()` for account-switch isolation.
- **[StudentViews.ts](file:///D:/EduNavika/frontend/src/features/student/StudentViews.ts)**:
  - Mounted `renderLearningProfileCard(dueCount)` inside `studentDashboard()`, wired `loadLearningProfile()` and `bindLearningProfileEvents()`, and connected `resetLearningProfileCache()` inside `clearStudentViewsExamCache()`.

## 3. Verification Evidence

- **Focused backend pytest** ([test_ei5d_scoring_guards.py](file:///D:/EduNavika/backend/tests/test_ei5d_scoring_guards.py) + [test_ei5c_telemetry_integrity.py](file:///D:/EduNavika/backend/tests/test_ei5c_telemetry_integrity.py)):
  - **4 passed, 0 failed, 4 warnings** in `4.80s` (exit code `0`).
- **Frontend TypeScript** (`npm --prefix frontend run typecheck`):
  - **0 errors** (exit code `0`).
- **Frontend Vitest** ([ei5dLearningProfileCard.test.ts](file:///D:/EduNavika/frontend/src/tests/ei5dLearningProfileCard.test.ts) + `sprint6dDashboardAndNav.test.ts`):
  - **2 test files passed, 9 passed (9)** in `1.37s` (exit code `0`).
- **Playwright Student Dashboard E2E** ([browser_e2e_ei5d_dashboard.py](file:///D:/EduNavika/backend/tests/browser_e2e_ei5d_dashboard.py)):
  - **`EI-5D PLAYWRIGHT STUDENT DASHBOARD E2E: PASS`** in `14s` (exit code `0`).
  - Screenshots saved in `data/processed/reports/ei5d_e2e_screenshots/`: `ei5d_empty_profile.png`, `ei5d_populated_profile.png`.
- **Ruff** on `test_ei5d_scoring_guards.py` and `browser_e2e_ei5d_dashboard.py`: **`All checks passed!`** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**).

## 4. Remaining Limitations

- `data/edunavika_runtime.db` remains untouched with `0` rows across telemetry tables; `Forgetting ML` remains **`NOT_READY`**.
- Concept-level mastery is not inferred from topic-level evidence.
- `attempts.py` retains 9 pre-existing unused imports outside EI-5D scope.
