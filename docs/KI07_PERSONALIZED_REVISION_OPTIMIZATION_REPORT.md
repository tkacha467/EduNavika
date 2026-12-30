# KI-07 Personalized Revision Optimization Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation`  
**KI-06 Checkpoint Commit:** `22278d5`  
**Scope:** Existing revision architecture audit, capacity-constrained greedy heuristic planner, prospective 18-feature calibration check, synthetic workload simulation, 20-scenario regression validation, and KI-08 dashboard contracts (`KI-07`)  
**Final Verdict:** **HEURISTIC REVISION PLANNER VERIFIED — ML RESEARCH REQUIRED**

---

## 1. Existing Revision Architecture

- **Production Services (`HEURISTIC_ONLY`):**
  - `KnowledgeModelService` (`backend/app/services/knowledge_model.py`) computes empirical `TopicKnowledgeProfile`.
  - `LongitudinalDecayDetector` (`backend/app/domain/decay_engine/detector.py`) and `SpacedRepetitionScheduler` (`backend/app/domain/decay_engine/scheduler.py`) detect decay signals and schedule `[1, 3, 7, 14, 30]`-day maintenance.
  - `RevisionPlannerService` (`backend/app/services/revision_planner.py`) synthesizes `TopicKnowledgeProfile`, `RevisionPlan`, and `TopicPerformance` into `RevisionPlanResponse`.
- **Research Isolation:** `AdaptiveRevisionDecisionEngine` (`backend/app/domain/prediction/adaptive_revision_engine.py`) and `/api/v1/research-adaptive/*` (`ENABLE_RESEARCH_ADAPTIVE_API=False`) remain gated off from students.

---

## 2. Scheduling Problem Formulation

- **Objective:** Allocate eligible revision activities across `d in 0..horizon_days-1` within daily study capacity `B_d` (`daily_budget_minutes`) while prioritizing higher urgency, overdue tasks, and student-selected goals.
- **Decision Variables:** `x_{i,d} in {0, 1}` (assign topic `i` to day `d`), or `DEFERRED` if capacity is exhausted.
- **Hard Constraints:** `sum_i dur_i * x_{i,d} <= B_d` per day `d`; `sum_d x_{i,d} <= 1` (no duplicate topics); active Std 11–12 curriculum scope; valid student ownership; UTC-normalized timestamps.
- **Soft Constraints & Tie-Breaking:** Deterministic sort key `(-priority_weight, -is_overdue, -is_goal, days_until_due, accuracy, topic_id)`.
- **Separation:** Knowledge mastery, heuristic urgency, delayed-response failure probability, expected revision benefit (unmeasured without intervention trials), and estimated duration (`duration_is_estimated=True`) are kept strictly distinct.

---

## 3. Candidate Eligibility & 4. Constraint Definitions

- **Eligible Candidates:** Topics in active Standard 11–12 scope (`RecommendationEngineService.is_eligible_curriculum_topic`) with prior attempts or pending `RevisionPlan` rows.
- **Duration Defaults (Heuristic):** `FOUNDATIONAL_PRACTICE=25m`, `GUIDED_PRACTICE=20m`, `APPLICATION_PRACTICE=15m`, `CHALLENGE_PRACTICE=15m` (overridable via `topic_duration_overrides`).
- **Missing / Zero Inputs:** `daily_budget_minutes=None` preserves unconstrained behavior (`heuristic_unconstrained_v1`); `daily_budget_minutes=0` marks all candidates `DEFERRED` with `STUDY_BUDGET_ZERO`.

---

## 5. Scheduling Algorithm Comparison

| Approach | Complexity | Determinism | Explainability | Budget Adherence | Selected? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Existing Unconstrained Spaced Repetition | `O(N log N)` | Yes | High | No | Baseline (`budget=None`) |
| Priority-Only Greedy (Unconstrained) | `O(N log N)` | Yes | High | No | No |
| **Capacity-Constrained Greedy (`KI-07`)** | **`O(N log N + N * H)`** | **Yes** | **High** | **Yes** | **Selected (Production)** |
| 0/1 Knapsack / DP | `O(N * B)` | Yes | Moderate (can skip URGENT for 2 LOWs) | Yes | Rejected (pedagogically unintuitive) |

---

## 6. Implemented Production Scheduling Policy

Extended `backend/app/schemas/revision_plan.py` and `backend/app/services/revision_planner.py` additively:
- `RevisionPlannerService.get_capacity_constrained_revision_plan(...)` (`policy_version="heuristic_capacity_greedy_v1"`, `plan_provenance="HEURISTIC_ONLY"`).
- Additive fields on `RevisionPlanItem`: `estimated_duration_minutes`, `duration_is_estimated`, `scheduling_status` (`SCHEDULED`/`DEFERRED`), `deferred_reason`, `reason_codes`.
- Additive fields on `RevisionPlanResponse`: `daily_budget_minutes`, `allocated_study_minutes`, `unallocated_study_minutes`, `deferred_count`, `plan_provenance`, `policy_version`.
- Feedback helper: `RevisionPlannerService.record_revision_outcome(db, student_id, topic_id, completed, now)` for idempotent completion / missed-session escalation.

---

## 7. Research Scheduling Isolation & 8. Prospective Model Calibration Status

- Inspected `xgb_prospective_18_ki06` (`data/research/experiments/ki06_v1/xgb_prospective_18_ki06.joblib`) using **5-fold learner-grouped OOF on `val` (`n = 57,338`)** (without reusing the assessment-time calibrator):
  - **Uncalibrated:** `ROC-AUC=0.6937`, `Brier=0.1864`, `LogLoss=0.5539`, `ECE10=0.0115`, `MCE10=0.0552`.
  - **Sigmoid (Platt) OOF:** `ROC-AUC=0.6936`, `Brier=0.1864`, `LogLoss=0.5539`, `ECE10=0.0099`, `MCE10=0.0259`.
- Kept strictly isolated from student-facing production recommendations (`ENABLE_RESEARCH_ADAPTIVE_API=False`).

---

## 9. Synthetic Workload Comparison (`data/research/experiments/ki07_v1/ki07_simulation_results.json`)

6 synthetic topics (`accs=[15%, 25%, 40%, 55%, 75%, 90%]`, `45m` daily budget):
- **Unconstrained Existing:** `6` items, `150` scheduled min, `0` deferred, `budget_adherent_45m=False`, `28.07 ms`.
- **Capacity-Constrained (`45m`):** `6` items, `1` scheduled (`25` min), `5` deferred, `budget_adherent_45m=True`, `0` duplicates, `10.55 ms`.

*(Engineering/constraint verification only; does not claim real-world learning improvement.)*

---

## 10. Scheduling Explanation Contract

Machine-readable `reason_codes` derived strictly from empirical decision evidence:
`REVISION_OVERDUE`, `LOW_RECENT_ACCURACY`, `HIGH_RETENTION_URGENCY`, `SCHEDULED_MAINTENANCE_DUE`, `STUDENT_GOAL_TOPIC`, `INSUFFICIENT_STUDY_BUDGET`, `STUDY_BUDGET_ZERO`.

---

## 11. Student Dashboard API Contract (Ready for KI-08)

- **Revision Queue & Calendar:** `GET /api/v1/students/{id}/revision-plan`, `GET /api/v1/revision/plans` (additive `RevisionPlanResponse` fields for budget, scheduled/deferred items, `reason_codes`).
- **Mastery & Forecast Status:** `GET /api/v1/students/me/learning-profile` (`forgetting_forecast_global.status = "NOT_READY"`, `probability = None`).
- **UI States:** Handle `total_revisions == 0` empty state, `DEFERRED` badge with `deferred_reason`, and `NOT_READY` research forecast state without rendering `0%` forgetting risk.

---

## 12. Longitudinal Research Requirements

Recording `RevisionPlan` recommendations + `LearningEvent` completions + `LongitudinalCycle` (`R1`–`R5`) delayed recall outcomes with `ResearchPseudonym` and IRB/guardian sign-off (`ResearchApprovalRecord`) is required before claiming intervention effectiveness.

---

## 13. Actual Regression Results

- `.venv/bin/pytest -m "not local_corpus and not local_database and not local_model" backend/tests/test_ki07_revision_optimization.py backend/tests/test_ki06_calibration_and_contracts.py backend/tests/test_ki05_temporal_modeling.py backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py -v`: **28 passed, 0 failed**.
- `.venv-research/bin/pytest backend/tests/test_ki07_revision_optimization.py backend/tests/test_ki06_calibration_and_contracts.py backend/tests/test_ki05_temporal_modeling.py backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py backend/tests/test_ed_adapt_01_engine_and_api.py backend/tests/test_ed_ml_02_temporal_retention.py -v`: **42 passed, 0 failed, 0 skipped**.
- `.venv/bin/pip check`: `No broken requirements found.`

---

## 14. Protected Database Verification

All four protected database SHA-256 checksums verified unchanged:
- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 15. Modified / Created File Inventory (KI-07)

- `backend/app/schemas/revision_plan.py` (modified, additive fields)
- `backend/app/services/revision_planner.py` (modified, capacity-constrained greedy planner + `record_revision_outcome`)
- `backend/tests/test_ki07_revision_optimization.py` (new, 20-scenario coverage)
- `docs/KI07_PERSONALIZED_REVISION_OPTIMIZATION_REPORT.md` (new)
- `data/research/experiments/ki07_v1/` (gitignored experiment outputs)

---

## 16. KI-06 Checkpoint Commit Hash

- `22278d5` — `feat(research): complete KI-06 calibration, explainability, and prospective contract`

---

## 17. Recommended KI-08 Implementation Plan

1. Integrate Student Dashboard / Stitch UI against `StudentLearningProfileService`, `RevisionPlanResponse` (capacity-constrained queue, deferred items, `reason_codes`), and explicit `NOT_READY` forecast indicators.
2. Expose optional `daily_budget_minutes` and `horizon_days` query parameters on the student revision-plan API endpoint when UI integration begins.
