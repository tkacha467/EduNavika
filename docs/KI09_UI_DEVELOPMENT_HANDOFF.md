# KI-09 UI Development Handoff (UI-01 Ready)

**Date:** 2026-12-30  
**Companion Contract:** `docs/KI08_STITCH_UI_INTEGRATION_CONTRACT.md`  
**Backend Baseline:** `feat/knowledge-intelligence-validation`

---

## 1. Verified Backend Contracts Ready for UI-01

- **Student Learning Overview & Mastery:** `GET /api/v1/students/me/learning-profile` (`topics[]`, `observed_behaviour`, `estimated_mastery`, `forgetting_forecast_global.status = "NOT_READY"`).
- **Study Capacity & Revision Queue / Calendar:** `GET /api/v1/adaptive/revision-plan/{student_id}?daily_budget_minutes={0..720}&horizon_days={1..30}` (`daily_budget_minutes`, `allocated_study_minutes`, `unallocated_study_minutes`, `deferred_count`, `revisions[]` with `scheduling_status`, `estimated_duration_minutes`, `deferred_reason`, `reason_codes`, `plan_provenance="HEURISTIC_ONLY"`).
- **Revision Completion & Missed Feedback:** `POST /api/v1/adaptive/revision-plan/{student_id}/status` (`{"topic_id": "...", "completed": true|false}`) + `POST /api/v1/adaptive/revision-outcome`.
- **Adaptive Practice:** `POST /api/v1/students/me/adaptive-mcq/next`, `POST /api/v1/students/me/adaptive-mcq/submit`.
- **Teacher Intelligence (`TEACHER` / `ADMIN` only):** `GET /api/v1/teacher/my-cohorts`, `GET /api/v1/teacher/cohorts/{section_id}/analytics`, `GET /api/v1/teacher/cohorts/{section_id}/students`, `GET /api/v1/teacher/cohorts/{section_id}/students/{student_id}/intelligence`, `POST /api/v1/teacher/interventions`.

---

## 2. Hard UI Guardrails for UI-01

1. Never render `forgetting_forecast_global.probability = null` as `0%` forgetting risk; show explicit `NOT_READY` badge.
2. Never fabricate Knowledge Health or Learning Consistency percentages; use `estimated_mastery.mastery_level` and `observed_behaviour.accuracy_percent`.
3. Teachers cannot call student mutation endpoints (`/adaptive/revision-plan/{id}/status` returns `403`); teacher views read from `/teacher/cohorts/*`.
4. Respect `prefers-reduced-motion: reduce` and display `DEFERRED` badge + `deferred_reason` when daily budget is exceeded.
