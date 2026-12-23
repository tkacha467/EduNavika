# EI-5C — Student Learning Telemetry Integrity & Profile Verification

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Audit event producers, fix missing hint telemetry handling without fabricating values, enforce point-in-time mastery consistency, verify server-controlled correctness & duplicate protection, and run a bounded Playwright student practice -> `LearningEvent` -> `StudentLearningProfile` workflow on a disposable `TEST_ONLY` database. No persistent runtime writes, migrations, model training, fabricated scores, new dependencies, full regression, commit, or push.

## 1. Confirmed Defects Found & Fixed

1. **Missing DB `MCQQuestion` server-side scoring (`backend/app/api/v1/endpoints/attempts.py`)**
   - **Defect:** `POST /api/v1/attempts` checked only the hardcoded `CANONICAL_CURRICULUM_BANK` dictionary. Submitting a valid option for a database `MCQQuestion` fell back to `payload.is_correct` (`None`), erroneously scoring it `is_correct=False`, `score=0.0`.
   - **Fix:** Added a database fallback lookup against `MCQQuestion`, enforcing `db_q.topic_id == topic.id` (`400` on mismatch) and computing `is_correct` and `score` server-side from `db_q.correct_option`.

2. **Fabricated zero hints in `EventRecorderService`, `ChapterExamService`, and `LongitudinalAssessmentService`**
   - **Defect:**
     - `EventRecorderService.record_event(...)` defaulted `hint_used: bool = False`, coercing unknown `None` to `False`.
     - `chapter_exam_service.py` omitted both `hint_used` and `idempotency_key` when recording chapter-exam `LearningEvent` rows.
     - `longitudinal_service.py` hardcoded `hint_used=False` on formal R1–R5 rounds that do not collect hint telemetry.
   - **Fix:** Changed `hint_used` to `Optional[bool] = None`, setting `event_metadata["hint_telemetry_available"] = False` when `hint_used is None` (and `True` when explicitly provided), without needing a schema migration. Updated `chapter_exam_service.py` (`hint_used=None`, `idempotency_key=f"chapter_exam:{sess.id}:{qid}"`) and `longitudinal_service.py` (`hint_used=None`).

3. **Future/backfilled leakage in `estimated_mastery` (`student_learning_profile_service.py`)**
   - **Defect:** `StudentLearningProfileService` delegated `estimated_mastery` to `KnowledgeModelService.calculate_topic_profile(...)`, which reads mutable `TopicPerformance` and all `LearningEvent` rows without an `as_of` cutoff.
   - **Fix:** Computed point-in-time `mastery_level`, `retention_risk`, and `trend_label` directly from `causal_events` (`timestamp <= cutoff` and `created_at <= cutoff`) using the exact `KnowledgeModelService` deterministic thresholds.

4. **ORM attribute mismatches in `StudentLearningProfileService._build_longitudinal_state(...)`**
   - **Defect:** Referenced nonexistent `cycle.protocol_version` (instead of `cycle.protocol.version`) and nonexistent `ex.exposed_at` (instead of `ex.occurred_at`).
   - **Fix:** Updated both references to match `longitudinal_models.py`.

## 2. Verification Evidence

- **Focused pytest** (`.venv\Scripts\python.exe -m pytest backend/tests/test_ei5c_telemetry_integrity.py backend/tests/test_ei5b_student_learning_profile.py --tb=short -v`):
  - **5 passed, 0 failed, 4 warnings** (see final run output below).
  - Covers: unknown (`hint_used=None`) vs explicit zero (`hint_used=False`) hint telemetry, `idempotency_key` deduplication, point-in-time `estimated_mastery` isolation (`5` correct before cutoff + `5` wrong after + `1` backfilled -> `MASTERED` / `LOW` / `100.0%` / `future_events_excluded_count=6`), `LongitudinalCycle` `R3->R4` display-only delta & `INTERVENTION_ASSISTED` classification, `POST /api/v1/attempts` server-side DB MCQ scoring -> `GET /api/v1/students/me/learning-profile`, frozen 39-feature contract (`FEATURE_SPEC_VERSION == "1.0.0"`, `len(MODEL_FEATURE_COLUMNS) == 39`), cross-student isolation, and curriculum authorization (`403` / `401`).
- **Playwright Browser Telemetry Workflow** (`.venv\Scripts\python.exe backend/tests/browser_e2e_ei5c_telemetry.py`):
  - **`EI-5C BROWSER TELEMETRY WORKFLOW: PASS`** in `15s` (exit code `0`).
  - Output: `{"evaluative_events_count": 1, "accuracy_percent": 100, "forgetting_forecast": "NOT_READY"}`.
- **Ruff:** All EI-5C edited/new files clean (`attempts.py` contains 9 pre-existing unused imports outside EI-5C scope, intentionally left untouched).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**).

## 3. Remaining Limitations

- `LearningEvent.hint_used` remains `default=False` at the SQLAlchemy column level (no migration in EI-5C); producers must pass `hint_used=None` (or use `EventRecorderService.record_event` which now sets `event_metadata["hint_telemetry_available"] = False`).
- `attempts.py` has 9 pre-existing unused imports (outside EI-5C scope).
- `data/edunavika_runtime.db` remains untouched with `0` rows across telemetry tables; `forgetting_forecast` remains **`NOT_READY`**.
