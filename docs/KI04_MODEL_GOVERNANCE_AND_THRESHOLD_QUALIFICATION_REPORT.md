# KI-04 Model Governance and Threshold Qualification Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation` (HEAD `e318c79`)  
**Scope:** Historical Model B partition recovery, reproducible dataset lineage, baseline & validation-threshold qualification, calibration/resource benchmarking, 7-level model acceptance gates, and model cards (`KI-04`)  
**Final Verdict:** **RESEARCH GOVERNANCE VERIFIED**

---

## 1. Historical Model B Split Recovery Outcome

- **Recovered 100% via Repo Pseudonymization Convention:** Applying `_pseudonymize(raw_user_id) = sha256(f"assistments_2012_2013::{raw_user_id}")[:16]` (matching `external_research_adapter.py` + `SOURCE_DATASET_ID = "assistments_2012_2013"`) before `assign_learner_split()` reproduced the **exact** historical split counts and learner counts in `data/research/reports/ed_ml_02_split_manifest.json`:
  - `train`: `279,331` rows (`11,559` learners)
  - `val`: `57,338` rows (`2,482` learners)
  - `test`: `63,656` rows (`2,502` learners, `prevalence = 0.3006`)
- **Reproduced Model B Metrics (`n = 63,656` unseen learners):**
  - `model_b_xgboost_v1`: `ROC-AUC=0.6998`, `AP=0.4951`, `Brier=0.1880`, `LogLoss=0.5570` (exact 4-decimal match to `ed_ml_02_model_b_metrics.json`).
  - `model_b_lightgbm_v1`: `ROC-AUC=0.6993`, `AP=0.4938`, `Brier=0.1881`, `LogLoss=0.5575`.
  - `model_b_rf`: `ROC-AUC=0.6915`, `AP=0.4848`, `Brier=0.1904`, `LogLoss=0.5642`.
  - `model_b_lr`: `ROC-AUC=0.6910`, `AP=0.4823`, `Brier=0.1903`, `LogLoss=0.5632`.

---

## 2. Dataset Lineage & Reproducibility Findings

- Created versioned lineage manifest at `data/research/manifests/research_dataset_lineage_v1.json` recording source archive SHA-256s, licenses, adapter schema versions, pseudonymization, deterministic `blake2b` split rules, row/learner counts, environment versions (`Python 3.11.18`, `darwin-arm64`), and registered model SHA-256s.
- Added automated lineage and split-reproducibility tests in `backend/tests/test_ki04_governance_and_lineage.py`.

---

## 3. Baseline Comparison Results (Model A `test_learner_grouped.csv`, `n = 39,939`, `prev = 0.2965`)

| Model / Baseline | Acc | BalAcc | Prec | Rec | F1 | Spec | ROC-AUC | PR-AUC | Brier | LogLoss |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Majority Class | 0.7035 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | N/A | N/A | N/A | N/A |
| Train Prevalence | 0.7035 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.5000 | 0.2965 | 0.2090 | 0.6089 |
| Prior Skill Acc (Learner) | 0.6682 | 0.5952 | 0.4374 | 0.4159 | 0.4264 | 0.7745 | 0.6514 | 0.4410 | 0.2114 | 1.6386 |
| Train Skill Prevalence | 0.7042 | 0.5156 | 0.5107 | 0.0524 | 0.0951 | 0.9788 | 0.6255 | 0.3866 | 0.2004 | 0.5881 |
| `ed_ml_01_lr` | 0.7242 | — | 0.5975 | 0.2137 | 0.3149 | — | 0.6735 | 0.4800 | 0.1903 | — |
| `ed_ml_01_rf` | 0.7311 | 0.5852 | 0.6290 | 0.2267 | 0.3333 | 0.9437 | 0.6909 | 0.5102 | 0.1860 | 0.5550 |
| `ed_ml_02_xgb` | 0.7302 | — | 0.6246 | 0.2259 | 0.3318 | — | 0.6888 | 0.5073 | 0.1865 | — |
| `ed_ml_02_lgb` | 0.7305 | 0.5831 | 0.6295 | 0.2210 | 0.3272 | 0.9452 | 0.6913 | 0.5110 | 0.1859 | 0.5548 |

---

## 4. Decision Threshold Analysis (Validation-Only `val_learner_grouped.csv`, `n = 42,469`, `prev = 0.2862`)

Evaluated `model_a_lightgbm_v1` on validation data only (zero test-set threshold tuning):

| Threshold | Acc | BalAcc | Prec | Rec (Sens) | F1 | FPR | FNR | Predicted Workload |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.20` | 0.5108 | 0.6083 | 0.3511 | 0.8363 | 0.4946 | 0.6197 | 0.1637 | `68.17%` |
| `0.25` | 0.6144 | 0.6357 | 0.3990 | 0.6856 | 0.5044 | 0.4141 | 0.3144 | `49.18%` |
| `0.30` | 0.6766 | 0.6405 | 0.4477 | 0.5560 | 0.4960 | 0.2750 | 0.4440 | `35.55%` |
| `0.35` | 0.7085 | 0.6291 | 0.4899 | 0.4432 | 0.4654 | 0.1851 | 0.5568 | `25.90%` |
| `0.40` | 0.7259 | 0.6140 | 0.5320 | 0.3524 | 0.4240 | 0.1243 | 0.6476 | `18.96%` |
| `0.50` | 0.7351 | 0.5764 | 0.6112 | 0.2052 | 0.3073 | 0.0524 | 0.7948 | `9.61%` |

- **Interpretation:** Threshold `0.50` misses `79.48%` of at-risk events (`FNR=0.7948`), whereas `0.20` triggers `68.17%` revision workload (`FPR=61.97%`). Without real intervention outcome/cost evidence, no optimal threshold is claimed; `predicted_probability`, `classification_threshold`, `revision_intervention_threshold`, and `RevisionPriority` remain strictly separated.

---

## 5. Calibration & Uncertainty Assessment

- **Model A (`n = 39,939`):** LightGBM achieved `ECE10=0.0071` vs. RF `ECE10=0.0255` (`LogLoss 0.5548` vs. `0.5550`).
- **500 Learner-Clustered Bootstraps (`seed=42`):** `Delta ROC-AUC (LGB - RF) = +0.0004` (`95% CI [-0.0013, 0.0018]`); `Delta Brier = -0.0001` (`95% CI [-0.0004, 0.0002]`). Discrimination difference is not statistically significant, though LightGBM is better calibrated.

---

## 6. Model Resource Benchmarks (Apple M5 `arm64`, `.venv-research`, 200 single-sample + 10k batch after 10 warm-ups)

| Artifact | Size (Bytes) | Load (ms) | Peak Load Mem (KB) | Single p50 (ms) | Single p95 (ms) | Batch 10k (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `ed_ml_01_rf` | `30,513,266` | 427.10 | 37,167.8 | 14.306 | 16.170 | 27.10 |
| `model_a_lightgbm_v1` | `699,244` | 3.44 | 1,377.2 | 0.304 | 0.457 | 17.26 |
| `model_b_lightgbm_v1` | `704,940` | 5.26 | 1,388.3 | 0.585 | 1.855 | 28.36 |
| `model_b_xgboost_v1` | `918,777` | 98.04 | 3,064.0 | 0.174 | 0.266 | 6.68 |

Verified `ed_ml_01_rf` is `43.64x` larger than `model_a_lightgbm_v1` (`30,513,266 / 699,244`).

---

## 7. Model Acceptance Levels (`data/research/manifests/model_acceptance_register_v1.json`)

- `model_a_lightgbm_v1`: **LEVEL 3** (Historical benchmark verified; lacks wall-clock horizon, Level 5–7).
- `model_b_lightgbm_v1`: **LEVEL 4** (Independent temporal/unseen-learner validation on ASSISTments; lacks Level 5–7).
- `model_b_xgboost_v1`: **LEVEL 4** (Independent temporal/unseen-learner validation on ASSISTments; lacks Level 5–7).
- **Production Approved:** `False` for all 3 models.

---

## 8. Research Model Cards

Published in `docs/research/MODEL_CARDS_V1.md` covering `model_a_lightgbm_v1`, `model_b_lightgbm_v1`, and `model_b_xgboost_v1`.

---

## 9. Scientific Limitations

1. External ASSISTments population (US middle-school math) vs. Indian Std 11–12 STEM learners.
2. Observational follow-up selection bias and right-censoring in Model B (`98.1%` different-item follow-ups with unmodeled difficulty).
3. Zero consented longitudinal EduNavika observations (`LEVEL 5` blocked until pilot launch).

---

## 10. Actual Regression Results

- `.venv-research/bin/pytest backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py backend/tests/test_ed_adapt_01_engine_and_api.py backend/tests/test_ed_ml_02_temporal_retention.py -v`: **29 passed, 0 failed, 0 skipped**.
- `.venv/bin/pytest -m "not local_corpus and not local_database and not local_model" backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py -v`: **15 passed, 0 failed**.
- `.venv/bin/pip check`: `No broken requirements found.`
- `settings.ENABLE_RESEARCH_ADAPTIVE_API`: `False`.

---

## 11. Protected Database Verification

All four protected database SHA-256 checksums verified unchanged:
- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 12. Modified / Created File Inventory (KI-04)

- `data/research/manifests/research_dataset_lineage_v1.json` (new)
- `data/research/manifests/model_acceptance_register_v1.json` (new)
- `docs/research/MODEL_CARDS_V1.md` (new)
- `backend/tests/test_ki04_governance_and_lineage.py` (new)
- `docs/KI04_MODEL_GOVERNANCE_AND_THRESHOLD_QUALIFICATION_REPORT.md` (new)

---

## 13. Recommended KI-05 Implementation Plan

1. **P0 — Longitudinal Telemetry Dry-Run:** Validate `LongitudinalCycle` (`R1`–`R5`) -> `MODEL_FEATURE_COLUMNS` (39 features) export on disposable DBs in `.venv-research`.
2. **P1 — Monotonic Discrete-Time Survival Prototype:** Build and unit-test a monotonic discrete-time survival baseline over `[24h, 72h, 168h, 336h, 720h]` horizons so forgetting curves cannot invert.
3. **P2 — Pilot Readiness Gate:** Prepare `ED-PILOT-02` institutional sign-off package without exposing unvalidated ML predictions to students.
