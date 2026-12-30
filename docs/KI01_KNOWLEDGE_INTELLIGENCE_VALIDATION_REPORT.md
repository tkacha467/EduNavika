# KI-01 Knowledge Intelligence Validation Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation` (branched from `feat/pr05-macos-integration` @ `e318c79`)  
**Scope:** Validation of EduNavika's existing Knowledge Intelligence, Forgetting Detection, Adaptive Revision, and Research ML Prediction subsystems (`KI-01`)  
**Final Verdict:** **ENGINE VERIFIED — RESEARCH DATA REQUIRED**

---

## 1. Existing System Architecture

EduNavika separates **production heuristic intelligence** from **research-only ML forecasting** behind explicit fail-closed boundaries:

- **Event & Telemetry Layer (`backend/app/models/adaptive_models.py`):**
  - `LearningEvent` (append-only, `idempotency_key` unique constraint, `timestamp`, `correctness`, `response_time_ms`, `hint_used`, `event_type`).
  - `TopicPerformance`, `ForgettingSignal`, `RevisionPlan`, `TeacherAction`.
- **Heuristic Production Engine (`HEURISTIC_ONLY` default):**
  - `KnowledgeModelService` (`backend/app/services/knowledge_model.py`): computes `TopicKnowledgeProfile` (4-tier mastery `UNASSESSED`/`NOVICE`/`DEVELOPING`/`PROFICIENT`/`MASTERED`, 4+ attempt `PerformanceTrend`, `RetentionRiskLevel`).
  - `LongitudinalDecayDetector` (`backend/app/domain/decay_engine/detector.py`): detects operational decay signals from prior vs. post-delay accuracy and latency ratio.
  - `SpacedRepetitionScheduler` (`backend/app/domain/decay_engine/scheduler.py`): deterministic baseline intervals `[1, 3, 7, 14, 30]` days and signal-driven urgency scheduling.
  - `RevisionPlannerService` (`backend/app/services/revision_planner.py`): offline deterministic `RevisionPlanResponse` generator.
  - `StudentLearningProfileService` (`backend/app/services/student_learning_profile_service.py`): unified read-only profile returning explicit `forgetting_forecast_global={"status": "NOT_READY", "probability": None, "reason": "NO_SCIENTIFICALLY_TRAINED_MODEL"}`.
- **Research Prediction & Decision Layer (Gated / Fail-Closed):**
  - `PointInTimeFeatureExtractor` (`backend/app/domain/prediction/extractor.py`): causal point-in-time feature extraction filtering `timestamp <= cutoff_timestamp`.
  - `ResearchInferenceService` (`backend/app/domain/prediction/research_inference_service.py`): SHA-256-verified `.joblib` loader (`RESEARCH_MODEL_REGISTRY`), input validation, history sufficiency (`prior_skill_attempts >= 2`, `prior_skill_correct >= 1`), OOD bounds (`[1.0, 2160.0]` hours for Model B), and fail-closed `MODEL_UNAVAILABLE` when `joblib`/research packages are absent.
  - `AdaptiveRevisionDecisionEngine` (`backend/app/domain/prediction/adaptive_revision_engine.py`): supports `HEURISTIC_ONLY`, `RESEARCH_SHADOW`, `RESEARCH_SIMULATION`, and `MODEL_UNAVAILABLE`; evaluates multi-horizon curves (`[1, 6, 24, 72, 168, 336, 720]` hours) without artificial monotonic smoothing.
  - `research_adaptive.py` (`backend/app/api/v1/endpoints/research_adaptive.py`): disabled by default (`ENABLE_RESEARCH_ADAPTIVE_API = False`) and restricted to `ADMIN` / `REVIEWER` roles.

---

## 2. Research Objective

The Personal Knowledge Decay Predictor aims to estimate **short- to medium-horizon forgetting risk** for an individual learner-topic pair and translate that risk into **personalized, evidence-backed revision timing and priority** without presenting uncalibrated or synthetic estimates as validated clinical/cognitive truth.

---

## 3. Prediction Target Validity

| Concept | Current System Status | Ground Truth / Evidence |
| :--- | :--- | :--- |
| **Probability of incorrect future response (`target_incorrect`)** | **Implemented in Research Models A & B** | Trained on external ASSISTments 2009–2010 (Model A, sequential) and 2012–2013 (Model B, delayed `>= 1h` within `<= 2160h`). |
| **Latent cognitive knowledge retention / decay** | **Not directly observed** | `ResearchInferenceService` explicitly warns: *"Predicts observational unsuccessful-response probability, not latent cognitive forgetting."* |
| **Time until forgetting-risk threshold (`experimental_crossing_hours`)** | **Experimental simulation only** | Computed in `AdaptiveRevisionDecisionEngine` by sweeping `DEFAULT_SUPPORTED_HORIZONS_HOURS` under a no-intervening-practice assumption. Unconstrained GBDTs can exhibit non-monotonicity (`non_monotonic_detected` flag preserved). |
| **Revision urgency (`RevisionPriority`)** | **Production heuristic** | Deterministic rules in `SpacedRepetitionScheduler` and `RevisionPlannerService` (`URGENT`, `HIGH`, `MEDIUM`, `LOW`). |

**Dataset Gap:** Zero consented longitudinal EduNavika Std 11–12 learner observations exist in the repository; existing ML models are external-domain (ASSISTments) research artifacts only.

---

## 4. Feature Inventory

`PointInTimeFeatureExtractor.extract()` (`extractor.py`) and `temporal_retention_adapter.py` (`MODEL_B_ALL_FEATURES`, 20 features) compute:

- **Recency & Gaps:** `delta_t_topic_days`, `delta_t_topic_seconds`, `delta_t_success_days`, `delta_t_global_days`; Model B adds `elapsed_hours_since_last_skill`, `log1p_elapsed_hours_since_last_skill`, `elapsed_hours_since_last_skill_correct`, `log1p_elapsed_hours_since_last_skill_correct`, `prior_mean_gap_hours` (`-1.0` sentinel if `None`), `prior_gap_std_hours`.
- **Volume & Frequency:** `cumulative_topic_attempts`, `cumulative_topic_exposures`, `cumulative_topic_correct_count`, `cumulative_revision_count`, `cumulative_practice_count`, `cumulative_mcq_attempt_count`, `cumulative_global_attempts`, `prior_skill_practice_frequency_per_day`.
- **Accuracy & Trends:** `cumulative_topic_accuracy` (0–100%), `cumulative_global_accuracy` (0–100%), `ewma_topic_accuracy` (`ewma_alpha=0.3`), `prior_skill_consecutive_correct`.
- **Response Time (Latency):** `mean_response_time_ms`, `median_response_time_ms`, `last_response_time_ms`, `latency_trend_ratio`, `latency_is_missing` (winsorized at `max_latency_ms=180000`, sentinel `-1.0` + `prior_rt_is_missing` in Model B).
- **Hints & Interference:** `cumulative_hint_count`, `hint_rate`, `last_attempt_hint_used`, `hint_data_is_missing`, `intervening_event_count`, `intervening_distinct_topics_count`, `intervening_evaluative_count`, `is_same_item_as_last_skill`.
- **Static Curriculum Context:** `grade_level`, `subject_code`, `chapter_number`, `topic_order`, `curriculum_context_is_missing`.

---

## 5. Data Leakage Assessment

- **Point-in-Time Cutoff Guard:** `PointInTimeFeatureExtractor.extract()` strictly filters `_ensure_utc(e.timestamp) <= cutoff_utc` and sorts deterministically by `(_ensure_utc(e.timestamp), _ensure_utc(e.created_at), str(e.id or ""))`. `extract_from_db()` queries only `LearningEvent` (never live `TopicPerformance`).
- **Causal Model B Guard:** `check_model_b_compatibility()` rejects any `LearnerTopicState` where `last_completed_at > prediction_cutoff_at` or `last_success_at > prediction_cutoff_at`.
- **Excluded Precomputed Columns:** `temporal_retention_adapter.py` defines `EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS` to prevent target/future-window leakage.
- **Assessment:** No point-in-time data leakage was found in `PointInTimeFeatureExtractor` or `AdaptiveRevisionDecisionEngine`.

---

## 6. Existing ML Model Inventory

All 8 `.joblib` artifacts in `data/research/models/` were SHA-256 verified on disk:

| Artifact Path | Size (B) | SHA-256 | Registry ID |
| :--- | ---: | :--- | :--- |
| `data/research/models/ed_ml_01/logistic_regression_protocol_b.joblib` | 1,965 | `d5a66c09e87766cb3c1970bfe484122dff58cd6f4dba12736ceb1c3e6d40941d` | Unregistered |
| `data/research/models/ed_ml_01/random_forest_protocol_b.joblib` | 30,513,266 | `d88e1ec7647ef4fd47498768043fd8ec425ef73f55bb315e0e1adbe653c0ecc0` | Unregistered |
| `data/research/models/ed_ml_02/model_a_lightgbm_protocol_b.joblib` | 699,244 | `4bf55b91bf4690209e905d5d0659eecebde3518be11acee11400281eae2ae66c` | `model_a_lightgbm_v1` |
| `data/research/models/ed_ml_02/model_a_xgboost_protocol_b.joblib` | 848,490 | `346094b6b368bfe37473b4188053eb469048ac272be8a38d46d575eb7f540efb` | Unregistered |
| `data/research/models/ed_ml_02/model_b_lightgbm_b2.joblib` | 704,940 | `760805a7efdbf027a0e204a8b8f9931c0d0fa970b656162520a4fe21448fd668` | `model_b_lightgbm_v1` |
| `data/research/models/ed_ml_02/model_b_logistic_regression_b2.joblib` | 2,221 | `0ad0a8d476bad32e24890da577f3a3d55e1efae93eb4f085361f4f11cb4c7bef` | Unregistered |
| `data/research/models/ed_ml_02/model_b_random_forest_b2.joblib` | 687,182 | `0be0e80c8f697005258e07035e1a7b05f1dbc8812eae967723963c30b87b5d0b` | Unregistered |
| `data/research/models/ed_ml_02/model_b_xgboost_b2.joblib` | 918,777 | `190c11674f21b383dec9f9d96f2ef54d2544e1bbb04ddec3d64eb0a53294368a` | `model_b_xgboost_v1` |

**Core `.venv` Serialization Status:** `ResearchInferenceService._load_verified_model()` returns `None` (`MODEL_UNAVAILABLE`) for all 3 registered models in the core `.venv` because `joblib`, `scikit-learn`, `xgboost`, and `lightgbm` (`requirements-research.txt`) are intentionally isolated out of the core runtime environment.

---

## 7. Actual Evaluation Evidence (From Frozen Research Reports)

From `data/research/reports/ed_ml_02_model_b_metrics.json` (`protocol_b_unseen_learner_test`, `test_n=63656`, `prevalence=0.3006`), `ed_ml_03_calibration_results.json`, `ed_ml_03_uncertainty_validation.json`, and `ed_ml_03_inference_benchmark.json`:

| Model / Baseline | ROC-AUC | PR-AUC (AP) | Brier | Log Loss | ECE | p50 Latency |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Prevalence Baseline | 0.5000 | 0.3006 | 0.2103 | 0.6114 | — | — |
| Historical Accuracy | 0.6538 | 0.4452 | 0.2095 | 1.0763 | — | — |
| Exponential Retention | 0.6515 | 0.4452 | 0.2059 | 0.6184 | — | — |
| Half-Life Retention (`5246.89h`) | 0.6515 | 0.4450 | 0.2059 | 0.6184 | — | — |
| Power-Law Retention | 0.6549 | 0.4529 | 0.2032 | 0.5981 | — | — |
| Logistic Regression (Model B) | 0.6910 | 0.4832 | 0.1902 | 0.5631 | 0.0129 | 1.931 ms |
| Random Forest (`lgbm_rf`, Model B) | 0.6915 | 0.4847 | 0.1904 | 0.5642 | — | — |
| LightGBM (Model B) | 0.6993 | 0.4939 | 0.1881 | 0.5575 | — | — |
| **XGBoost (Model B Champion)** | **0.6998** | **0.4951** | **0.1880** | **0.5570** | **0.0042** | **0.162 ms** |

- **Uncertainty & Calibration:** Split conformal prediction (`alpha=0.1`, `q90_threshold=0.7138`) achieved `observed_test_coverage=0.9047` with `average_set_size=1.4815`; 5-member bootstrap ensemble `std_mean=0.015` (`p95=0.0326`).
- **Model A (`assistments_2009_2010`, `265,414` rows):** `model_a_lightgbm_v1` achieved Protocol B `ROC-AUC=0.6913`, `AP=0.5110`, `Brier=0.1859`, `Log Loss=0.5548`, `0.327 ms` p50 latency.

---

## 8. Rule-Based Versus ML-Based Functionality

- **Production Active (Rule-Based / Heuristic):** `KnowledgeModelService`, `LongitudinalDecayDetector`, `SpacedRepetitionScheduler`, `RevisionPlannerService`, `StudentLearningProfileService`, `AdaptiveMCQSelectorService`.
- **Research Only (ML-Based, Gated & Fail-Closed):** `ResearchInferenceService` + `AdaptiveRevisionDecisionEngine` (`RESEARCH_SHADOW` / `RESEARCH_SIMULATION`) + `/api/v1/research-adaptive/*` (`ENABLE_RESEARCH_ADAPTIVE_API=False`).

---

## 9. Synthetic Behavioral Test Results

Created `backend/tests/test_ki01_knowledge_intelligence_validation.py` covering 12 synthetic learner scenarios against isolated in-memory SQLite fixtures:

| Scenario | Result | Key Verified Invariant |
| :--- | :--- | :--- |
| 1. New learner (2 events) | PASSED | `50.0%` accuracy, `INSUFFICIENT_DATA` trend, `NOVICE` mastery |
| 2. Consistently high performance (10/10) | PASSED | `100.0%` accuracy, `MASTERED`, `RetentionRiskLevel.LOW` |
| 3. Declining recent accuracy (5T then 4F) | PASSED | `ewma_topic_accuracy < cumulative_topic_accuracy`, `DECLINING` trend |
| 4. Long practice gaps (30d gap + 2.5x latency) | PASSED | `LongitudinalDecayDetector` emits `DecaySignalDraft`, `URGENT`/`HIGH` schedule |
| 5. Frequent successful revision (6 events) | PASSED | `LOW` priority maintenance, `>=14d` interval, `revision_count=None` guarded |
| 6. Repeated mistakes (5F) | PASSED | `has_prior_topic_success=False`, `delta_t_success_days=None`, `HIGH` risk |
| 7. Missing response time (`None`) | PASSED | `latency_is_missing=True`, `mean`/`median`/`trend` all `None` |
| 8. Excessive hint usage (5/5 hints) | PASSED | `hint_rate=1.0`, `last_attempt_hint_used=True` |
| 9. Multiple independent skills | PASSED | `intervening_event_count=3`, `intervening_distinct_topics_count=2` |
| 10. Out-of-order & future-cutoff events | PASSED | Identical features regardless of input order; future events excluded |
| 11. Duplicate / same-timestamp events | PASSED | Deterministic tie-breaking by `created_at` and `id` |
| 12. Cold-start & fail-closed research engine | PASSED | `UNASSESSED`, `INSUFFICIENT_HISTORY`, fail-closed `MODEL_UNAVAILABLE` |

**Regression Suite Execution:**
- `.venv/bin/pytest -m "not local_corpus and not local_database and not local_model" backend/tests/test_ki01_knowledge_intelligence_validation.py backend/tests/test_ed_adapt_01*.py backend/tests/test_pr04*.py backend/tests/test_learning_event_telemetry.py -v` -> **29 passed, 3 deselected, 0 failed** (the 3 deselected tests in `test_ed_adapt_01_engine_and_api.py` require `requirements-research.txt`).

---

## 10. Dashboard Integration Contracts (Readiness for UI / Stitch)

Verified existing endpoints for frontend/Stitch integration (no UI changes made in `KI-01`):

- **Student Learning Profile & Adaptive MCQ (`backend/app/api/v1/endpoints/students.py`):**
  - `GET /api/v1/students/me/learning-profile` -> returns `forgetting_forecast_global` (`status="NOT_READY"`, `probability=None` until scientifically validated) and per-topic heuristic mastery/trend/decay/longitudinal state.
  - `POST /api/v1/students/me/adaptive-mcq/next` & `POST /api/v1/students/me/adaptive-mcq/submit` -> signed selection token, server-scored.
- **Revision Queue & Calendar (`backend/app/api/v1/endpoints/revision.py`, `backend/app/schemas/revision_plan.py`):**
  - `GET /api/v1/students/{id}/revision-plan` & `GET /api/v1/revision/plans` -> `RevisionPlanResponse` with `due_today_count`, `due_this_week_count`, `upcoming_count`, `urgent_count`, `scheduled_date`, `urgency_tier`, `reason`, `recommended_action`, and textbook provenance.
- **Forgetting Signals & Longitudinal Cycles (`forgetting_signals.py`, `longitudinal.py`, `performance.py`):**
  - `GET /api/v1/students/{id}/forgetting-signals`, `GET /api/v1/longitudinal/schedule`, `GET /api/v1/students/{id}/performance`.
- **Teacher Intervention Insights (`backend/app/api/v1/endpoints/teacher.py`):**
  - `GET /api/v1/teacher/my-cohorts`, `GET /api/v1/teacher/cohorts/{section_id}/analytics`, `GET /api/v1/teacher/cohorts/{section_id}/students`, `GET /api/v1/teacher/cohorts/{section_id}/students/{student_id}/intelligence`, `POST /api/v1/teacher/interventions`.
- **UI State Requirements:** Frontend must handle `status="NOT_READY"` / `UNASSESSED` empty states, display heuristic vs. research provenance badges, and never render `probability=None` as `0%` forgetting risk.

---

## 11. Implementation Defects Corrected

1. **`backend/app/domain/decay_engine/scheduler.py` (`SpacedRepetitionScheduler.schedule_baseline_maintenance`):**
   - **Defect:** `min(topic_perf.revision_count, ...)` raised `TypeError: '<' not supported between instances of 'int' and 'NoneType'` when passed an uncommitted `TopicPerformance` instance where `revision_count` is `None`.
   - **Fix:** Normalized via `rev_count = max(0, int(topic_perf.revision_count or 0))` with regression coverage in `test_ki01_knowledge_intelligence_validation.py::test_05_frequent_successful_revision`.

---

## 12. Protected Database Verification

All four protected database SHA-256 checksums were verified unchanged before and after `KI-01`:

- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 13. Remaining Research Limitations

1. **External-Domain Training Data Only:** Models A and B were trained on ASSISTments (US middle-school math), not Indian Std 11–12 Physics/Chemistry/Maths/Biology learners.
2. **Zero Live Consented Longitudinal Data:** Real-world predictive accuracy, calibration, and forgetting-curve validity on EduNavika students cannot yet be measured.
3. **Unconstrained Horizon Curves:** Multi-horizon GBDT predictions can be non-monotonic across horizons (explicitly flagged via `non_monotonic_detected`).
4. **Core Environment Isolation:** `requirements-research.txt` is not installed in the core `.venv`, keeping runtime inference fail-closed (`MODEL_UNAVAILABLE`).

---

## 14. Prioritized KI-02 Implementation Plan

1. **P0 — Longitudinal Telemetry Collection & Consented Cohort Seeding:** Collect real anonymized Std 11–12 `LearningEvent` sequences across spaced intervals (`>= 1h` to `30d+`) with item-difficulty metadata.
2. **P1 — Domain-Adapted Training & Temporal Cross-Validation:** Train and calibrate EduNavika-specific retention models with student-disjoint and calendar-time holdouts, comparing against power-law/half-life memory baselines.
3. **P2 — Monotonic Horizon / Survival Calibration:** Enforce monotonic hazard or isotonic calibration across revision horizons so `estimated_days_until_risk_threshold` is uniquely defined.
4. **P3 — UI / Stitch Integration:** Wire `StudentLearningProfileService`, `RevisionPlanResponse`, and `TeacherIntelligence` endpoints into the redesigned frontend with explicit `NOT_READY` / confidence indicators.
