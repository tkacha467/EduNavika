# EI-5A — Student Learning Behaviour & Feature Architecture Audit

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Read-only research and architecture audit establishing the scientific foundation for personalized student intelligence.
**Status:** **`ARCHITECTURE_COMPLETE / SCIENTIFIC_ML_TRAINING: NOT_READY`**

> **Strict Read-Only Boundaries:** No model training, synthetic performance claims, database migrations, runtime DB writes, new dependencies, full regression, commit, or push were performed. Automated or heuristic scores are **never** fabricated when evidence is insufficient.

---

## 1. Three-Layer Epistemic Separation (Mandatory)

To prevent conflating raw observations with uncalibrated heuristics or future trained models, EduNavika enforces three strictly separated layers:

| Layer | Name | Grounding | Allowed Output When Evidence Missing |
|---|---|---|---|
| **Layer 1** | **Observed Behaviour** | Immutable `learning_events`, `answers`, `competitive_assessment_responses`, `longitudinal_round_records`, `intervention_exposures` | `None` / `count=0` / `is_missing=True` |
| **Layer 2** | **Estimated Mastery & Heuristics** | Deterministic rules in `KnowledgeModelService`, `RevisionPlannerService`, `LearningNavigatorService` | `MasteryLevel.UNASSESSED`, `PerformanceTrend.INSUFFICIENT_DATA`, `RetentionRiskLevel.UNASSESSED`, `learning_pace=None`, `current_difficulty=None` |
| **Layer 3** | **Scientifically Trained Forgetting Predictions** | Phase F `LongitudinalFeatureExtractor` (`MODEL_FEATURE_COLUMNS`, 39 features) + `ScientificTrainingGate` | **`NOT_READY`** (`probability=None`, never fabricated) |

---

## 2. Audit of Existing Services & Runtime Data Availability

### 2.1 Existing Services (Reuse — Do Not Duplicate)
- **`EventRecorderService`** ([event_recorder.py](file:///D:/EduNavika/backend/app/services/event_recorder.py)): Writes immutable `LearningEvent` rows (`score`, `correctness`, `response_time_ms`, `hint_used`, `attempt_number`, `event_metadata`), normalizes `LEARN`/`REVIEW` (`correctness=None`), updates `TopicPerformance`, and auto-logs `InterventionExposure` for active longitudinal cycles.
- **`KnowledgeModelService`** ([knowledge_model.py](file:///D:/EduNavika/backend/app/services/knowledge_model.py)): Computes `TopicKnowledgeProfile` (`UNASSESSED`/`NOVICE`/`DEVELOPING`/`PROFICIENT`/`MASTERED`), `recent_accuracy` (last 5 evaluative events), `trend` (`>= 4` events, `±15%` split-half), and `retention_risk` from unresolved `ForgettingSignal`. Correctly leaves `learning_pace=None` and `current_difficulty=None`.
- **`RevisionPlannerService`** ([revision_planner.py](file:///D:/EduNavika/backend/app/services/revision_planner.py)): Deterministic offline spaced-repetition scheduler (`[1, 3, 7, 14, 30]`-day intervals), idempotent sync with `RevisionPlan`.
- **`ChapterExamService`**: Tracks timed CBT sessions, deadline vs 15s grace, and independent mistake resolution.
- **`LearningNavigatorService`** ([learning_navigator_service.py](file:///D:/EduNavika/backend/app/services/learning_navigator_service.py)): Unified explainable decision orchestrator (`sprint6c-navigator-v1.0`) combining Mistake Notebook, Concept Performance, Revision Plans, Coverage/Readiness, Teacher Assignments, and Concept Lab.
- **`LongitudinalFeatureExtractor`** ([longitudinal_pipeline.py](file:///D:/EduNavika/backend/app/domain/prediction/longitudinal_pipeline.py)) & **`longitudinal_contracts.py`** ([longitudinal_contracts.py](file:///D:/EduNavika/backend/app/domain/prediction/longitudinal_contracts.py)): **39-feature** strictly causal point-in-time extractor anchored at `t0 = R3.submitted_at`, guarding against backfilled events via `created_at <= t0`, and excluding mutable `TopicPerformance`, `ForgettingSignal`, `RevisionPlan`, and post-`t0` outcomes.

### 2.2 Read-Only Runtime Database Snapshot (`D:\EduNavika\data\edunavika_runtime.db`)
Measured on December 21, 2026 (`mode=ro`):

| Table | Rows | Table | Rows |
|---|---|---|---|
| `learning_events` | `0` | `longitudinal_round_records` | `0` |
| `topic_performances` | `0` | `round_item_assignments` | `0` |
| `forgetting_signals` | `0` | `intervention_exposures` | `0` |
| `revision_plans` | `0` | `competitive_assessment_sessions` | `0` |
| `attempts` | `0` | `competitive_assessment_responses` | `0` |
| `answers` | `0` | `teacher_actions` | `0` |
| `longitudinal_cycles` | `0` | | |

**Key finding:** The persistence and feature-extraction infrastructure is implemented, but **zero real longitudinal or behavioural observations exist yet** in the runtime database. Consequently, `SCIENTIFIC_ML_TRAINING: NOT_READY`.

### 2.3 Behavioural Data Availability Matrix

| Dimension | Schema Status | Current Runtime Rows | Reliability & Known Risks |
|---|---|---|---|
| **Historical accuracy & trends** | Available (`learning_events.correctness`, `answers.is_correct`) | `0` | Reliable once real attempts exist; requires `>= 4` events for split-half trend (`KnowledgeModelService` & `LongitudinalFeatureExtractor`). |
| **Response-time patterns** | Available (`response_time_ms` in `learning_events`/`answers`) | `0` | **Unreliable if unclipped:** tab-switching/idle time creates extreme outliers; pipeline winsorizes at `max_latency_ms = 180,000 ms` and tracks `latency_winsorized_count`. |
| **Practice frequency & time gaps** | Available (`learning_events.timestamp`) | `0` | Reliable server-controlled UTC timestamps; clock-skew/backfill prevented via `created_at <= t0` guard. |
| **Hint usage** | Available (`hint_used` boolean) | `0` | Reliable only when UI explicitly emits hint events; absent telemetry must not be misread as zero-hint mastery. |
| **Repeated mistakes** | Partial (`answers.is_correct`, `competitive_assessment_responses`, `ChapterExamService`) | `0` | Schema tracks wrong answers per question, **not yet unified** across `MCQQuestion` + competitive PYQs by canonical skill/concept tag (`curriculum_concepts`). |
| **Skill-specific mastery** | Partial (`topic_performances` is topic-level, not fine-grained concept/skill) | `0` | **Gap:** no sub-topic skill-level mastery table or `learning_objective` aggregation yet. |
| **Learning consistency** | Derived (`practice_consistency_cv` from inter-event gaps) | `0` | Requires `>= 2` inter-event gaps (`>= 3` events); sparse learners return `None`. |
| **Knowledge stability** | Partially designed (`ForgettingSignal` + `R4`/`R5` longitudinal rounds) | `0` | Heuristic `ForgettingSignal` ≠ calibrated stability; true stability requires observed delayed recall (`R4`/`R5`). |
| **Immediate acquisition & delayed recall** | Available (`longitudinal_round_records` R1–R5) | `0` | Cleanly separated in schema; requires enrolled, consented participants & formally approved items (`0/330` eligible). |

---

## 3. Five-Round Longitudinal Protocol Integration

The existing protocol (`R1`–`R5`) enforces clear causal boundaries between three distinct educational phenomena:

| Round | Role | Prediction Cutoff Relation | Interpretation |
|---|---|---|---|
| **R1** | Diagnostic baseline | `<= t0` (predictor) | Prior knowledge before guided practice. |
| **R2** | Guided practice | `<= t0` (predictor) | Active study effort & intervention exposure (`r2_active_practice_duration_seconds`). |
| **R3** | Immediate acquisition assessment | **`t0 = R3.submitted_at`** | **Immediate learning performance** — anchors all predictor features. |
| **R4** | Delayed recall assessment | **`> t0` (target ONLY)** | **Delayed retention** — primary target (`r4_delayed_recall_failure`, `r4_continuous_score`, `r4_score_delta_from_r3`). |
| **R5** | Long-term consolidation | **`> t0` (target ONLY)** | **Long-term retention** (`r5_consolidation_failure`, `r5_continuous_score`). |

**Distinguishing Intervention-Assisted Improvement from Unassisted Retention:**
- `intervening_practice_count` and `intervening_revision_count` (recorded via `InterventionExposure` between `R3` and `R4`) are kept in **`LongitudinalResearchMetadata`**, **never** in `MODEL_FEATURE_COLUMNS`.
- Delayed outcomes with intervening exposures are explicitly tagged so future evaluation can stratify **unassisted delayed recall** vs **intervention-assisted retention**.
- `r4_potential_exposure_only` vs `r4_confirmed_retrieval` prevents passive page views from masquerading as active retrieval practice.

---

## 4. Complete Feature Dictionary

### 4.1 Audit of Existing 39 `MODEL_FEATURE_COLUMNS` (Reuse Directly — All Causal `<= t0`)

All 39 features live in [longitudinal_contracts.py](file:///D:/EduNavika/backend/app/domain/prediction/longitudinal_contracts.py) and are extracted by `LongitudinalFeatureExtractor.extract_at_r3_cutoff(...)`:

| # | Feature | Mathematical Definition | Source Field(s) | Window | Min Evidence | Missing Strategy | Leakage Risk |
|---|---|---|---|---|---|---|---|
| 1–2 | `r1_diagnostic_accuracy`, `r1_diagnostic_is_missing` | `R1.normalized_score` ∈ `[0,1]` | `longitudinal_round_records` (R1) | `<= t0` | Completed R1 | `None` + bool flag | **None** |
| 3 | `r3_immediate_accuracy` | `R3.normalized_score` ∈ `[0,1]` | `longitudinal_round_records` (R3) | `= t0` | Completed R3 | Exclude row if missing | **None** (anchor) |
| 4–7 | `prior_topic_attempts_count`, `prior_topic_exposures_count`, `prior_topic_practice_count`, `prior_topic_revision_count` | Counts of evaluative / all / practice / revision events for `(student, topic)` | `learning_events` | `<= t0`, `created_at <= t0` | 0 | `0` | **None** (backfill-guarded) |
| 8–9 | `prior_topic_accuracy`, `prior_topic_accuracy_is_missing` | `Σ(correct) / N_eval` | `learning_events.correctness` | `<= t0` | `>= 1` eval event | `None` + bool flag | **None** |
| 10–11 | `prior_ewma_topic_accuracy`, `prior_ewma_accuracy_is_missing` | Exponentially weighted moving average of `correctness` over time-ordered topic events | `learning_events.correctness` | `<= t0` | `>= 1` eval event | `None` + bool flag | **None** |
| 12–13 | `prior_topic_accuracy_trend`, `prior_topic_accuracy_trend_is_missing` | `acc(second_half) - acc(first_half)` | `learning_events.correctness` | `<= t0` | `>= 4` eval events | `None` + bool flag | **None** |
| 14–15 | `prior_topic_hint_count`, `prior_topic_hint_rate` | `Σ(hint_used)`, `hint_count / max(1, N_eval)` | `learning_events.hint_used` | `<= t0` | `>= 1` eval event | `0` / `0.0` | **Low** (verify UI emits hints) |
| 16–18 | `prior_global_attempts_count`, `prior_global_accuracy`, `prior_global_accuracy_is_missing` | Cross-topic evaluative count & mean accuracy | `learning_events.correctness` | `<= t0` | `>= 1` global eval | `None` + bool flag | **None** |
| 19–23 | `mean_response_time_ms`, `median_response_time_ms`, `std_response_time_ms`, `latency_is_missing`, `latency_winsorized_count` | Central tendency, `pstdev`, and count of `response_time_ms > 180,000 ms` | `learning_events.response_time_ms` | `<= t0` | `>= 1` (`>= 2` for std) | `None` + bool flag | **Low** (idle outliers capped) |
| 24–27 | `delta_t_last_practice_days`, `delta_t_last_practice_is_missing`, `delta_t_last_success_days`, `delta_t_last_success_is_missing` | `(t0 - t_last) / 86400s` | `learning_events.timestamp` | `<= t0` | `>= 1` event / success | `None` + bool flag | **None** |
| 28–29 | `mean_practice_gap_days`, `practice_consistency_cv` | `mean(Δt_i)`, `pstdev(Δt_i) / mean(Δt_i)` | `learning_events.timestamp` | `<= t0` | `>= 2` events (`>= 3` for CV) | `None` | **None** |
| 30–31 | `r2_active_practice_duration_seconds`, `r2_active_practice_duration_is_missing` | Active duration reported for R2 | `longitudinal_round_records` (R2) | `<= t0` | Submitted R2 | `None` + bool flag | **None** |
| 32–33 | `r1_max_prior_exposure`, `r3_max_prior_exposure` | Max item prior exposure across R1/R3 items | `round_item_assignments` | `<= t0` | Assigned items | `0` | **None** |
| 34–36 | `r3_difficulty_easy_frac`, `r3_difficulty_medium_frac`, `r3_difficulty_hard_frac` | Fraction of R3 items by snapshot difficulty | `round_item_assignments.content_snapshot_json` | `<= t0` | `>= 1` R3 item | `0.0` | **None** |
| 37–39 | `scheduled_r4_target_delay_hours`, `scheduled_r4_min_delay_hours`, `scheduled_r4_max_delay_hours` | Protocol-scheduled R4 window (NOT realized future delay!) | `assessment_protocols` | Known at `t0` | Protocol bound | `None` | **None** |

### 4.2 Proposed EI-5B Behavioural Profile Extensions (Additive — Outside Frozen 39-Feature Research Contract)

| Proposed Feature | Mathematical Definition | Source Fields | Window | Min Evidence | Missing Strategy | Leakage Risk |
|---|---|---|---|---|---|---|
| `repeated_mistake_count` | Count of `(question_id)` answered incorrectly `>= 2` times on the skill/topic | `answers`, `competitive_assessment_responses` | `<= t_now` | `>= 1` wrong repeat | `0` (only when assessed) | **None** (operational only) |
| `mistake_resolution_rate` | `resolved_wrong_questions / total_ever_wrong_questions` | `answers` / `ChapterExamService` | `<= t_now` | `>= 1` prior wrong | `None` | **None** (operational only) |
| `skill_evidence_tier` | Categorical: `NO_EVIDENCE` (`0`), `LOW` (`1–2`), `MODERATE` (`3–4`), `SUFFICIENT` (`>= 5`) | `learning_events` count | `<= t_now` | `0` | Explicit `NO_EVIDENCE` | **None** |
| `r3_to_r4_retention_delta_observed` | Observed `R4.normalized_score - R3.normalized_score` (display-only, **never** a predictor!) | `longitudinal_round_records` | Completed R3 & R4 | Completed unassisted R4 | `None` | **Post-`t0` (display/target ONLY)** |

> **Critical Invariant:** Do **not** alter `MODEL_FEATURE_COLUMNS` (`FEATURE_SPEC_VERSION = "1.0.0"`) in-place; any future predictor additions require a version bump (`1.1.0`) and fresh leakage audit.

---

## 5. Skill-Specific Student Learning Profile Architecture

```text
Layer 1: Immutable Telemetry (Source of Truth)
  LearningEvent  |  Answer  |  CompetitiveAssessmentResponse  |  LongitudinalRoundRecord  |  InterventionExposure
                                             │
                                             ▼  (point-in-time query, backfill-guarded)
Layer 2: Existing Services (Reused — Zero Duplication)
  ├─ EventRecorderService        -> records atomic events & updates TopicPerformance
  ├─ KnowledgeModelService       -> TopicKnowledgeProfile (UNASSESSED/NOVICE/DEVELOPING/PROFICIENT/MASTERED)
  ├─ ChapterExamService          -> mistake notebook & independent resolution state
  ├─ RevisionPlannerService      -> deterministic [1,3,7,14,30]d RevisionPlan
  └─ LongitudinalFeatureExtractor-> 39 causal features at t0 = R3.submitted_at
                                             │
                                             ▼  (read-only aggregation)
Unified StudentLearningProfile (EI-5B Target — Per Student × Topic/Skill)
  ├─ observed_behaviour:   counts, accuracy, EWMA, trend, winsorized latency, gaps, CV, hint_rate, repeated_mistakes
  ├─ evidence_status:      NO_EVIDENCE | LOW | MODERATE | SUFFICIENT  (never fabricates scores!)
  ├─ estimated_mastery:    KnowledgeModelService tier + retention_risk (deterministic rule-based)
  ├─ longitudinal_state:   R1/R2/R3/R4/R5 status, unassisted vs intervention-assisted tag
  └─ forgetting_forecast:  {status: "NOT_READY", probability: None, reason: "NO_TRAINED_MODEL"}
                                             │
                                             ▼  (future consumers)
  Adaptive MCQ Selection (EI-5B+)   |   LearningNavigatorService   |   Personalized RevisionPlannerService
```

---

## 6. Bounded EI-5B Implementation Plan

1. **Create a read-only `StudentLearningProfileService`** (no DB migration) composing `KnowledgeModelService`, `LongitudinalFeatureExtractor` helper functions, and `ChapterExamService` mistake data into the unified `StudentLearningProfile` response schema.
2. **Expose `GET /api/v1/students/me/learning-profile`** (strict student-self isolation; optional `topic_id` / `subject_id` filters).
3. **Explicitly return `None` + `INSUFFICIENT_EVIDENCE` / `NO_EVIDENCE`** whenever minimum sample thresholds are not met, and keep `forgetting_forecast.status = "NOT_READY"` with `probability = None`.
4. **Add focused unit & isolation tests** covering: zero-activity student, sparse student (`1–3` events), sufficient-evidence student (`>= 5` events), extreme latency winsorization, repeated mistakes vs resolved mistakes, cross-student isolation (`403`/`404`), and `NOT_READY` ML guard.
5. **Do not** train any ML model, fabricate calibrated probabilities, or duplicate existing `KnowledgeModelService` / `LearningNavigatorService` logic.
