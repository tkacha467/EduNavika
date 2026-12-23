# EI-5B — Unified Student Learning Profile Engine

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Read-only `StudentLearningProfileService` and `GET /api/v1/students/me/learning-profile` composing existing `KnowledgeModelService`, `RecommendationEngineService`, longitudinal causal rules, and mistake/answer telemetry without duplicating intelligence engines or mutating the database. No runtime writes, migrations, model training, fabricated probabilities, new dependencies, full regression, commit, or push.

## 1. Implementation Summary

### New Files
- [student_learning_profile_service.py](file:///D:/EduNavika/backend/app/services/student_learning_profile_service.py)
  - Strictly read-only aggregator returning **five separated components** per topic:
    1. **`observed_behaviour`:** `accuracy_percent`, `recent_accuracy_percent`, `ewma_accuracy`, `accuracy_trend`, winsorized latency (`mean`/`median`/`std`, `latency_winsorized_count`, `latency_cap_ms=180000`), `mean_practice_gap_days`, `practice_consistency_cv`, hint telemetry (`hint_telemetry_available`, `hint_count`, `hint_rate` — distinguishing missing SQL `NULL`/metadata-flagged telemetry from explicit `0` hints), plus **`repeated_mistake_count`** and **`mistake_resolution_rate`** deduplicated against `LearningEvent.attempt_id`.
    2. **`evidence_status`:** provisional `skill_evidence_tier` (`NO_EVIDENCE` / `LOW` / `MODERATE` / `SUFFICIENT`, `tier_is_provisional_sample_count=True`), event counts, `unlinked_answer_rows_count`, `future_events_excluded_count`, observation window timestamps, `cutoff_utc`, and explicit `missing_data_indicators`.
    3. **`estimated_mastery`:** reuses `KnowledgeModelService.calculate_topic_profile(...)` (`mastery_level`, `retention_risk`, `trend_label`, `learning_pace=None`, `current_difficulty=None`, `concept_mastery_status="NOT_INFERRED_FROM_TOPIC_LEVEL"`).
    4. **`longitudinal_state`:** R1–R5 completed round summaries, display-only `r3_to_r4_retention_delta_observed` (`DISPLAY_ONLY_NOT_A_PREDICTOR`), `intervening_practice_count`, `intervening_revision_count`, and `retention_classification` (`UNASSISTED` / `INTERVENTION_ASSISTED` / `NOT_OBSERVED`).
    5. **`forgetting_forecast`:** `{"status": "NOT_READY", "probability": None, "reason": "NO_SCIENTIFICALLY_TRAINED_MODEL"}`.
  - Preserves the frozen 39-feature research contract (`FEATURE_SPEC_VERSION == "1.0.0"`, `len(MODEL_FEATURE_COLUMNS) == 39`).
- [students.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/students.py) & [router.py](file:///D:/EduNavika/backend/app/api/v1/router.py)
  - Exposes **`GET /api/v1/students/me/learning-profile`** with optional `subject_id` and `topic_id` filters, `get_current_student` self-isolation (no arbitrary `student_id` param), and curriculum authorization (`403` for out-of-standard topics/subjects, `401` unauthenticated).
- [test_ei5b_student_learning_profile.py](file:///D:/EduNavika/backend/tests/test_ei5b_student_learning_profile.py)
  - Covers empty history, sparse history, missing hint telemetry (true SQL `NULL`) vs explicit `0` hints, sufficient observations (`>= 5` events), extreme latency winsorization (`250,000 ms` -> capped at `180,000 ms`), repeated mistakes & resolution without duplicate counting, future & backfilled event exclusion, frozen 39-feature contract, cross-student isolation, and curriculum authorization (`403` / `401`).

## 2. Verification Evidence

- **Focused pytest** (`.venv\Scripts\python.exe -m pytest backend/tests/test_ei5b_student_learning_profile.py --tb=short -v`):
  - **2 passed, 0 failed, 4 warnings** in `4.57s` (exit code `0`).
- **Ruff** across `student_learning_profile_service.py`, `students.py`, `router.py`, `test_ei5b_student_learning_profile.py`:
  - **`All checks passed!`** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**).

## 3. Remaining Limitations & Technical Discovery

- **ORM `hint_used` default caveat:** `LearningEvent.hint_used` declares `default=False` in `adaptive_models.py`, so Python-side callers omitting `hint_used` get `False` rather than SQL `NULL` unless explicitly flagged via `event_metadata={"hint_telemetry_available": False}` or updated to `NULL`. `StudentLearningProfileService` handles both SQL `NULL` and the metadata flag cleanly.
- **No concept-level mastery yet:** Profile remains topic-scoped (`concept_mastery_status="NOT_INFERRED_FROM_TOPIC_LEVEL"`).
- **Zero real runtime telemetry:** `data/edunavika_runtime.db` currently has `0` rows across all 13 telemetry tables; `forgetting_forecast.status` remains **`NOT_READY`**.
- **Pre-existing warnings:** 4 FastAPI `@app.on_event` deprecation warnings.
