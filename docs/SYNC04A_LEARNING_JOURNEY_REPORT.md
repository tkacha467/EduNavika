# EduNavika — SYNC-04A Research-Critical Learning Journey Report

**Fixture Classification:** **`SYNTHETIC_TEST_FIXTURE_ONLY`** (isolated temp SQLite DB upgraded through all 25 Alembic revisions to `p1q2r3s4t5u6`; never presented as real learner history or ML training accuracy).

## 1. End-to-End Trace

| Step | Action | HTTP / Result |
|---|---|---|
| 1 | Register disposable Student A & Student B (`Std 11`) | `201`, `201` |
| 2 | Fetch curriculum hierarchy (`GET /api/v1/curriculum/hierarchy`) | `200` |
| 3 | Submit practice outcome (`POST /api/v1/adaptive/complete-assessment`) | `200` (created `revision_plan_id`, `research_eligible: false`, honest `telemetry_trust` flag) |
| 4 | Fetch progress (`GET /api/v1/adaptive/progress/{id_a}`) | `200` |
| 5 | Fetch revision plan (`GET /api/v1/adaptive/revision-plan/{id_a}`) | `200` (`HEURISTIC_OR_COLD_START`) |
| 6 | Cross-student IDOR (Student B reading Student A progress & revision plan) | `403`, `403` |
| 7 | Simulated backend restart (`engine.dispose()` + fresh read-only SQLite connection) | `users: 2`, `revision_plans: 1`, `mcq_questions: 2`, `learning_contents: 1` persisted intact |

## 2. Prediction Classification & Honesty

- **Active runtime mode:** `HEURISTIC_OR_COLD_START` (deterministic fallback).
- **Research ML prediction:** **NOT ACTIVE** (`requirements-research.txt` deferred; no prospective accuracy claimed).
- **Evidence artifact:** `artifacts/sync04a_validation/sync04a_journey_cbt_results.json`.
