# KI-02 ML Reproducibility and Data Readiness Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation`  
**Scope:** Isolated ML research environment setup, 8-artifact provenance & deserialization verification, Model A metric reproduction, dataset readiness, and production safety verification (`KI-02`)  
**Final Verdict:** **MODEL REPRODUCIBILITY VERIFIED — REAL DATA REQUIRED**

---

## 1. Research Environment Setup

- **Location:** `/Volumes/D-Drive/Developer/EduNavika/.venv-research` (added `.venv-research/` to `.gitignore`).
- **Interpreter:** Python `3.11.18` (Apple Silicon `arm64`, macOS).
- **Production `.venv` Isolation:** `.venv` was **not modified**; `.venv/bin/pip check` reported `No broken requirements found.`
- **Research `.venv-research` Verification:** Installed `requirements.txt`, `requirements-research.txt`, and `pandas`; `.venv-research/bin/pip check` reported `No broken requirements found.`

---

## 2. Exact Dependency Versions (`.venv-research`)

| Package | Installed Version | Wheel Architecture |
| :--- | :--- | :--- |
| `numpy` | `1.26.4` | `macosx_11_0_arm64` |
| `pandas` | `3.0.6` | `macosx_11_0_arm64` |
| `scipy` | `1.17.1` | `macosx_14_0_arm64` |
| `scikit-learn` | `1.9.1` | `macosx_12_0_arm64` |
| `joblib` | `1.6.0` | `py3-none-any` |
| `xgboost` | `3.2.0` | `macosx_12_0_arm64` |
| `lightgbm` | `4.7.0` | `macosx_12_0_arm64` |
| `pytest` | `9.2.0` | `py3-none-any` |

---

## 3. Eight-Model Artifact Inventory

All 8 `.joblib` artifacts deserialized cleanly in `.venv-research` with **0 warnings**:

| Relative Path | Size (B) | SHA-256 | Algorithm / Type | Features | Dataset | Target | Registry Status |
| :--- | ---: | :--- | :--- | ---: | :--- | :--- | :--- |
| `data/research/models/ed_ml_01/logistic_regression_protocol_b.joblib` | 1,965 | `d5a66c09e87766cb3c1970bfe484122dff58cd6f4dba12736ceb1c3e6d40941d` | `Pipeline` (LogReg) | 13 (`MODEL_A`) | ASSISTments 2009–10 | `target_incorrect` (seq) | Unregistered |
| `data/research/models/ed_ml_01/random_forest_protocol_b.joblib` | 30,513,266 | `d88e1ec7647ef4fd47498768043fd8ec425ef73f55bb315e0e1adbe653c0ecc0` | `Pipeline` (RF) | 13 (`MODEL_A`) | ASSISTments 2009–10 | `target_incorrect` (seq) | Unregistered |
| `data/research/models/ed_ml_02/model_a_lightgbm_protocol_b.joblib` | 699,244 | `4bf55b91bf4690209e905d5d0659eecebde3518be11acee11400281eae2ae66c` | `LGBMClassifier` | 13 (`MODEL_A`) | ASSISTments 2009–10 | `target_incorrect` (seq) | `model_a_lightgbm_v1` |
| `data/research/models/ed_ml_02/model_a_xgboost_protocol_b.joblib` | 848,490 | `346094b6b368bfe37473b4188053eb469048ac272be8a38d46d575eb7f540efb` | `XGBClassifier` | 13 (`MODEL_A`) | ASSISTments 2009–10 | `target_incorrect` (seq) | Unregistered |
| `data/research/models/ed_ml_02/model_b_lightgbm_b2.joblib` | 704,940 | `760805a7efdbf027a0e204a8b8f9931c0d0fa970b656162520a4fe21448fd668` | `LGBMClassifier` | 20 (`MODEL_B`) | ASSISTments 2012–13 | `target_incorrect` (`>=1h`) | `model_b_lightgbm_v1` |
| `data/research/models/ed_ml_02/model_b_logistic_regression_b2.joblib` | 2,221 | `0ad0a8d476bad32e24890da577f3a3d55e1efae93eb4f085361f4f11cb4c7bef` | `Pipeline` (LogReg) | 20 (`MODEL_B`) | ASSISTments 2012–13 | `target_incorrect` (`>=1h`) | Unregistered |
| `data/research/models/ed_ml_02/model_b_random_forest_b2.joblib` | 687,182 | `0be0e80c8f697005258e07035e1a7b05f1dbc8812eae967723963c30b87b5d0b` | `Pipeline` (LGBM RF) | 20 (`MODEL_B`) | ASSISTments 2012–13 | `target_incorrect` (`>=1h`) | Unregistered |
| `data/research/models/ed_ml_02/model_b_xgboost_b2.joblib` | 918,777 | `190c11674f21b383dec9f9d96f2ef54d2544e1bbb04ddec3d64eb0a53294368a` | `XGBClassifier` | 20 (`MODEL_B`) | ASSISTments 2012–13 | `target_incorrect` (`>=1h`) | `model_b_xgboost_v1` |

---

## 4. Model Provenance & Trust Status

- All 3 registered artifacts match `RESEARCH_MODEL_REGISTRY` SHA-256 digests verbatim in `ResearchInferenceService._load_verified_model()`.
- Provenance traces to `ED-ML-01`, `ED-ML-02`, and `ED-ML-03` reports under `data/research/reports/` and `data/research/manifests/dataset_acquisition_manifest.json`.
- **Trust Status:** Trusted for **offline research reproducibility only**; **NOT validated** on Indian Std 11–12 learners.

---

## 5. Dataset Availability

- **ASSISTments 2009–2010 (`data/research/splits/`):**
  - `train_learner_grouped.csv`: `183,006` rows, `2,676` learners, `136` skills.
  - `val_learner_grouped.csv`: `42,469` rows, `556` learners.
  - `test_learner_grouped.csv`: `39,939` rows, `618` learners, `123` skills (`target_incorrect` prevalence `0.2965`, `1` row with `prior_rt_is_missing == 1`).
  - Student-disjointness verified: `overlap_tr_te = 0`, `overlap_va_te = 0`.
  - **Limitation:** No wall-clock inter-attempt timestamps; sequential `order_id` only.
- **ASSISTments 2012–2013 (`data/research/raw/assistments_2012_2013_with_predictions.zip`, 550 MB):**
  - `ed_ml_02_split_manifest.json` records `400,325` delayed (`>= 1h`) eligible rows (`train=279,331`, `val=57,338`, `test=63,656`; `overlap_train_test=0`, `overlap_val_test=0`).
  - Preprocessed Model B split CSVs are not stored in `data/research/splits/`.
- **EduNavika Real Learner Data:** **0** consented longitudinal Std 11–12 learner observations exist.

---

## 6. Prediction Target Assessment

- **Model A:** Sequential `target_incorrect = 1 - correct` on next interaction (no elapsed-time horizon; cannot measure forgetting).
- **Model B:** Delayed `target_incorrect = 1 - correct` on same-skill follow-up with `elapsed_hours >= 1.0` (capped at `2160.0` hours) and `prior_skill_correct >= 1`.
- **Distinction:** `probability_incorrect` is an **observational unsuccessful-response probability** conditioned on an observed follow-up attempt, which is not equivalent to latent cognitive forgetting, retention probability without selection bias, or calibrated time-to-threshold (`experimental_crossing_hours`).

---

## 7. Existing Model Loading Results (`.venv-research`)

- `ResearchInferenceService._load_verified_model()` succeeded for all 3 registered models:
  - `model_a_lightgbm_v1` -> `LGBMClassifier` (`loaded=True`)
  - `model_b_lightgbm_v1` -> `LGBMClassifier` (`loaded=True`)
  - `model_b_xgboost_v1` -> `XGBClassifier` (`loaded=True`)
- Direct `joblib.load()` succeeded for all 8 artifacts with `0` deprecation/version warnings.

---

## 8. Previously Deselected Test Results (`.venv-research`)

Executed `.venv-research/bin/pytest backend/tests/test_ed_adapt_01_engine_and_api.py backend/tests/test_ki01_knowledge_intelligence_validation.py -v`:
- **17 passed, 0 failed, 0 skipped** (all 3 previously deselected `@pytest.mark.local_model` tests in `test_ed_adapt_01_engine_and_api.py` passed, plus all 12 `test_ki01_knowledge_intelligence_validation.py` tests).

---

## 9. Reproduced Evaluation Metrics

### Model A — Live Reproduction on `data/research/splits/test_learner_grouped.csv` (`n = 39,939`)

| Model / Baseline | Acc | Prec | Rec | F1 | ROC-AUC | PR-AUC (AP) | Brier | ECE (10-bin) | Confusion Matrix `[[TN,FP],[FN,TP]]` | Batch Infer |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | ---: |
| Majority Baseline | 0.7035 | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 0.2965 | 0.2090 | 0.0215 | `[[28098, 0], [11841, 0]]` | — |
| Historical Acc Baseline | 0.6682 | 0.4374 | 0.4159 | 0.4264 | 0.6514 | 0.4410 | 0.2114 | 0.1324 | `[[21762, 6336], [6916, 4925]]` | — |
| `ed_ml_01_lr` | 0.7242 | 0.5975 | 0.2137 | 0.3149 | 0.6735 | 0.4800 | 0.1903 | 0.0265 | `[[26393, 1705], [9310, 2531]]` | 3.91 ms |
| `ed_ml_01_rf` | 0.7311 | 0.6290 | 0.2267 | 0.3333 | 0.6909 | 0.5102 | 0.1860 | 0.0255 | `[[26515, 1583], [9157, 2684]]` | 81.80 ms |
| `ed_ml_02_xgb` | 0.7302 | 0.6246 | 0.2259 | 0.3318 | 0.6888 | 0.5073 | 0.1865 | 0.0119 | `[[26490, 1608], [9166, 2675]]` | 21.54 ms |
| `ed_ml_02_lgb` | 0.7305 | 0.6295 | 0.2210 | 0.3272 | 0.6913 | 0.5110 | 0.1859 | 0.0071 | `[[26558, 1540], [9224, 2617]]` | 76.85 ms |

Every reproduced `ed_ml_01`/`ed_ml_02` Model A metric matches `data/research/reports/ed_ml_03_metric_reproduction.json` and `ed_ml_02_model_a_comparison.json` to 4 decimal places.

### Model B — Frozen Report Evidence (`n = 63,656` unseen learners)

Preprocessed Model B split CSVs are not stored in `data/research/splits/`; frozen `ed_ml_02_model_b_metrics.json` reports `model_b_xgboost_v1` at `ROC-AUC=0.6998`, `AP=0.4951`, `Brier=0.1880`, `Log Loss=0.5570`, `ECE=0.0042` vs. `power_law_retention` (`ROC-AUC=0.6549`, `Brier=0.2032`) and `logistic_regression` (`ROC-AUC=0.6910`, `Brier=0.1902`).

---

## 10. Leakage and Calibration Assessment

- **Leakage:** `train`/`val`/`test` splits are strictly learner-disjoint (`0` overlap). `PointInTimeFeatureExtractor` and `check_model_b_compatibility()` enforce causal `timestamp <= cutoff` bounds.
- **Calibration:** On Model A (`n=39,939`), `ed_ml_02_lgb` achieves the lowest 10-bin ECE (`0.0071`), followed by `ed_ml_02_xgb` (`0.0119`), `ed_ml_01_rf` (`0.0255`), and `ed_ml_01_lr` (`0.0265`), vs. `historical_acc_baseline` (`0.1324`).

---

## 11. Existing Model Limitations

1. External domain (US middle-school math ASSISTments) vs. Indian Std 11–12 STEM curriculum.
2. Observational follow-up selection bias (learners who return after a gap are not a random sample).
3. Unconstrained GBDT horizon curves can be non-monotonic across `[1h..720h]`.
4. Core `.venv` intentionally excludes research ML packages, keeping runtime inference fail-closed.

---

## 12. Real Learner Data Requirements (Minimum Viable Protocol)

- **Schema:** Existing `LearningEvent` (`student_id` pseudonymized, `topic_id`, `timestamp` UTC, `event_type`, `correctness`, `response_time_ms`, `hint_used`, `idempotency_key`) + `LongitudinalCycle` / `LongitudinalRoundRecord` / `InterventionExposure` (`backend/app/api/v1/endpoints/longitudinal.py`).
- **Assessment Design:** Baseline mastery check (`>= 2` items, `>= 1` correct) followed by scheduled delayed recall probes across `1d`, `3d`, `7d`, `14d`, and `30d` intervals with recorded item difficulty and revision exposure.
- **Governance:** Informed consent/assent (`docs/research/PILOT_CONSENT_AND_ASSENT_FORMS.md`), anonymized `learner_research_id`, missing RT/hint flags preserved (never zero-imputed), evaluated via **student-disjoint** and **calendar-time** holdouts.

---

## 13. Production Integration Restrictions & Protected DB Verification

- `settings.ENABLE_RESEARCH_ADAPTIVE_API` verified `False`.
- `StudentLearningProfileService.build_profile()` returns `forgetting_forecast_global.status = "NOT_READY"`, `probability = None`.
- Production `.venv` verified intact (`.venv/bin/pip check`: `No broken requirements found.`).
- Protected database SHA-256 checksums verified unchanged:
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 14. Recommended KI-03 Stage

Proceed to **KI-03: Consented Longitudinal Telemetry & Domain-Adapted Retention Calibration**:
1. Instrument and validate end-to-end `LongitudinalCycle` (R1–R5) telemetry export into the causal 39-feature / 20-feature research schema.
2. Collect consented Std 11–12 spaced-recall pilot observations (no student-facing ML exposure during collection).
3. Benchmark domain-adapted retention models against power-law/half-life and heuristic baselines using student-disjoint and calendar-time splits.
