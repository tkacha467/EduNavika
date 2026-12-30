# KI-08 Stitch UI Integration Contract

**Version:** `1.0.0`  
**Design Direction:** Clean Minimalism, Bento Grid Layout, Soft Flat UI, GSEB / JEE / NEET Standard 11–12 context, reduced-motion support (`prefers-reduced-motion: reduce`), responsive breakpoints (mobile / tablet / desktop).  
**Safety Invariant:** Never render `forgetting_forecast_global.probability = null` as `0%`; display explicit `NOT_READY` / `HEURISTIC_ONLY` provenance badges.

---

## 1. Student Dashboard Bento Grid

| Bento Card | Endpoint | Key Response Fields | Loading / Empty / Error / Unavailable States |
| :--- | :--- | :--- | :--- |
| **Knowledge Overview & Subject Mastery** | `GET /api/v1/students/me/learning-profile` | `topics[]`, `observed_behaviour.accuracy_percent`, `estimated_mastery.mastery_level`, `retention_risk`, `forgetting_forecast_global` | Skeleton cards; `topic_count === 0` empty state ("Complete 1 practice session"); API error banner; `status="NOT_READY"` badge for ML forecast |
| **Study Capacity & Revision Queue** | `GET /api/v1/adaptive/revision-plan/{student_id}?daily_budget_minutes={m}&horizon_days={d}` | `daily_budget_minutes`, `allocated_study_minutes`, `unallocated_study_minutes`, `deferred_count`, `revisions[]` (`scheduling_status`, `estimated_duration_minutes`, `reason_codes`, `deferred_reason`) | Budget slider/input (`0–720` min); `total_revisions === 0` empty state; `DEFERRED` badge with `deferred_reason`; `POST /api/v1/adaptive/revision-plan/{student_id}/status` for completion |
| **Weekly Revision Calendar** | `GET /api/v1/adaptive/revision-plan/{student_id}?daily_budget_minutes={m}&horizon_days=7` & `GET /api/v1/longitudinal/schedule` | `scheduled_date`, `urgency_tier` (`TODAY`, `THIS_WEEK`, `UPCOMING`), `priority` | 7-day strip; empty day chips; UTC-to-local date display |
| **Adaptive Practice & MCQ** | `POST /api/v1/students/me/adaptive-mcq/next`, `POST /api/v1/students/me/adaptive-mcq/submit` | `selection_token`, question stem/options, server-scored feedback | Loading spinner; `404` no eligible items message; idempotent submit lock |
| **Examination Progress & Copilot** | `GET /api/v1/exams/*`, `GET /api/v1/competitive/*`, `POST /api/v1/retrieval/*` | Exam readiness, PYQ coverage, grounded textbook citations | Empty state when no exam selected; grounded-only provenance tag |

---

## 2. Teacher Dashboard Bento Grid (Role: `TEACHER` / `ADMIN` Only)

| Bento Card | Endpoint | Key Response Fields | Authorization & States |
| :--- | :--- | :--- | :--- |
| **Assigned Cohorts & Overview** | `GET /api/v1/teacher/my-cohorts`, `GET /api/v1/teacher/cohorts/{section_id}/analytics` | Cohort summary, section analytics | `get_current_teacher` + section ownership check (`403` on unauthorized cohort) |
| **Student Roster & Weaknesses** | `GET /api/v1/teacher/cohorts/{section_id}/students` | Paginated student list, empirical accuracy/weakness flags | Empty cohort state; no psychological labels |
| **Authorized Student Detail** | `GET /api/v1/teacher/cohorts/{section_id}/students/{student_id}/intelligence` | Topic-level performance, overdue revisions, repeated mistakes | Strictly scoped to teacher's assigned section; unvalidated ML forecasts excluded |
| **Intervention Actions** | `POST /api/v1/teacher/interventions`, `GET /api/v1/teacher/cohorts/{section_id}/interventions`, `POST /api/v1/teacher/interventions/{action_id}/cancel` | Action type, status, audit trail | Idempotent cancel & audit logging |
