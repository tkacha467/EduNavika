# ED-CORE-02 — Real Longitudinal Data Acquisition & Research Readiness Report

- **Generated:** 2026-12-26T06:26:43.881321+00:00
- **Repository:** `D:\EduNavika` (`feat/longitudinal-assessment-engine` @ `6d7915d`)

## 1. Real Dataset Acquisition & Quality Audit
- Acquired **ASSISTments 2009–2010 Skill-Builder** (`data\research\raw\assistments_2009_2010_skill_builder_corrected_collapsed.csv`, `64,412,812` bytes, `SHA-256: 162ef8d2d28bcbfea6591a282994062bd8d5eaa00636544292a0d268dca6e5da`).
- Raw statistics: `346,860` rows, `4,217` learners, `26,688` items, `150` skills, `223,818` correct / `123,042` incorrect, `0` missing skills/RT.

## 2. Point-in-Time Features, Splits & Leakage Validation
- Adapter (`backend/app/domain/prediction/external_research_adapter.py`) retained `346,860` rows (`158` invalid RT flagged), producing `265,414` `prior_acquisition_eligible` rows.
- **Protocol B (Learner-Grouped):** `train=183,006`, `val=42,469`, `test=39,939`, `learner_overlap=0`.
- **Protocol A (Chronological):** `train=184,370`, `val=39,803`, `test=41,241`.
- **Limitation:** ASSISTments 2009–2010 lacks wall-clock UTC timestamps (uses `order_id` step gaps); `delta_t_*` features remain `UNAVAILABLE` until prospective EduNavika data collection.

## 3. Regressions & Protected Databases
- Targeted suite (`ed_core_02_research_pipeline`, `phase_f_longitudinal`, `learning_events`, `pr03*`): **24 passed, 0 failed**; `pip check` clean.
- `edunavika.db` (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`) and `data/edunavika_runtime.db` (`106` chapters, `624` topics, `0` MCQs, `0` `learning_contents`) unchanged.

## 4. Final Verdicts
- **EXISTING_RESEARCH_ARTIFACT_REUSE:** `PASS`
- **EXTERNAL_DATASET_DISCOVERY:** `PASS`
- **DATASET_LICENSE_VERIFICATION:** `PASS`
- **REAL_DATASET_ACQUISITION:** `PASS`
- **RAW_DATA_QUALITY:** `PASS`
- **RESEARCH_TARGET_VALIDITY:** `PARTIAL`
- **TEMPORAL_PREDICTION_DESIGN:** `PARTIAL`
- **FEATURE_CONTRACT_COMPATIBILITY:** `PARTIAL`
- **DATASET_ADAPTER_FUNCTIONALITY:** `PASS`
- **DATA_PREPROCESSING:** `PASS`
- **POINT_IN_TIME_FEATURE_CORRECTNESS:** `PASS`
- **DATA_LEAKAGE_PREVENTION:** `PASS`
- **CHRONOLOGICAL_SPLIT_VALIDITY:** `PASS`
- **LEARNER_GROUPED_SPLIT_VALIDITY:** `PASS`
- **CROSS_DATASET_EVALUATION_READINESS:** `BLOCKED`
- **SAMPLE_SUFFICIENCY:** `PASS`
- **BASELINE_EXPERIMENT_PROTOCOL:** `PASS`
- **EDU_NAVIKA_DOMAIN_VALIDATION_READINESS:** `BLOCKED`
- **REAL_LEARNER_DATA_COLLECTION_READINESS:** `PASS`
- **ML_TRAINING_READINESS:** `PARTIAL`
- **TARGETED_REGRESSION_STATUS:** `PASS`
- **LIVE_DATABASE_PROTECTION:** `PASS`
- **HISTORICAL_DATABASE_PROTECTION:** `PASS`
- **ED_CORE_02_ACCEPTANCE_STATUS:** `PARTIAL`
