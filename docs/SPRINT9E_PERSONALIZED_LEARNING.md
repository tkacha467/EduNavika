# Sprint 9E — Personalized Learning Experience & Student Intelligence

## 1. Unified Learning Intelligence (`LearningNavigatorService`)
- Extended `LearningNavigatorService.recommend_pathway()` without creating a duplicate recommendation engine:
  - Integrates `RevisionPlan` due items, `MistakeNotebook` unresolved chapter mistakes, `CompetitiveAssessmentSession` errors (`COMPETITIVE_MISTAKE_REVIEW`), weak concepts (`LEARN_CONCEPT`), 7-day `LearningEvent` practice consistency (`CONSISTENCY_PRACTICE`), `TeacherAction` interventions, and `CurriculumPromotionService` approved-content readiness.
  - Every action includes `estimated_workload_minutes`, `reason`, `supporting_evidence`, and `completion_criteria`.
  - Unassessed students receive `INSUFFICIENT_EVIDENCE` (never misclassified as weak); unapproved chapters receive `INSUFFICIENT_CONTENT`.

## 2. Personalized Daily & Weekly Study Planner
- Added `LearningNavigatorService.build_study_plan()` and `reschedule_revision_task()`, exposed via `GET /api/v1/exams/study-planner` and `POST /api/v1/exams/study-planner/reschedule`.
- Bounds daily budget (`15–180` minutes), avoids punitive streak mechanics (`punitive_streaks_enabled: false`), avoids fabricated productivity scores (`fabricated_productivity_scores: false`), and enforces strict student ownership on rescheduling.

## 3. Intelligence Integrity & Premium Student Dashboard
- Enhanced `studentDashboard()` in `frontend/src/features/student/StudentViews.ts` with `#student-study-planner-card` (daily budget selector `30/60/90 min`, workload-bounded tasks, 7-day observed activity, and `studentViewsEpoch` account-switch isolation).
- Explicitly separates `observed_performance`, `deterministic_recommendations`, and `scientific_ml_predictions: "NOT_READY"` — zero fabricated forgetting probabilities, learning rates, ranks, or knowledge-health percentages.
