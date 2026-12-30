# KI-05 Temporal Retention Modeling Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation`  
**Scope:** Governance correction, temporal estimand qualification, interval & mastery cohort analysis, controlled exploratory horizon-conditioned modeling in `.venv-research`, horizon sweep diagnostics, and internal research inference contract (`KI-05`)  
**Final Verdict:** **EXPLORATORY TEMPORAL MODEL VERIFIED**

---

## 1. Corrected Model Governance Assessment

Updated `data/research/manifests/model_acceptance_register_v1.json` and `docs/research/MODEL_CARDS_V1.md`:
- **`model_a_lightgbm_v1`:** **LEVEL 3** (sequential only; no wall-clock horizon).
- **`model_b_lightgbm_v1`:** Corrected from `LEVEL 4` to **LEVEL 3** — learner-disjoint splitting and a single-cohort calendar holdout on ASSISTments 2012–2013 (`2013-04-01`) do not establish independent future-cohort external validation.
- **`model_b_xgboost_v1`:** Corrected from `LEVEL 4` to **LEVEL 3** — evaluated on learner-disjoint split only.
- All three remain `production_approved: false`.

---

## 2. Formal Prediction Target

`P(Y_{t0 + H} = 1 | F_{t0}, H)` where `Y_{t0 + H} = 1` indicates an unsuccessful same-skill follow-up response (`target_incorrect = 1 - correct`) at proposed future assessment horizon `H` (`[1.0, 2160.0]` hours), conditioned strictly on causal history `F_{t0}` available at cutoff `t0`.

---

## 3. Temporal Feature Availability Audit

- **Causal Past (`<= t0`):** `MODEL_B_BEHAVIOR_FEATURES` (14) + `prior_mean_gap_hours`, `prior_gap_std_hours` are strictly computed before `t0`.
- **Horizon-Conditioned Inputs (`t0 -> t0 + H`):** Under the explicit no-intervening-practice assumption (`_build_model_b_features_at_horizon()` in `adaptive_revision_engine.py`), `elapsed_hours_since_last_skill` and `elapsed_hours_since_last_skill_correct` are parameterized by proposed horizon `H`.
- **Separation:** Observed historical gaps (`prior_mean_gap_hours`), proposed assessment horizon `H`, realized future interval, intervening practice, and observed outcome are kept strictly distinct. Realized future intervals are never treated as known predictors at `t0`.

---

## 4. Horizon Support Analysis (`dev = train + val`, `n = 336,669`)

| Interval Bucket | Rows | Learners | Skills | Prevalence | Same-Item % | Mean Prior Acc | Mean Hint Rate | Mean Intervening |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `1h–24h` | `31,608` | `7,105` | `166` | `0.3229` | `1.61%` | `0.6672` | `0.4995` | `11.29` |
| `24h–72h (1–3d)` | `30,016` | `6,860` | `168` | `0.3258` | `2.42%` | `0.6768` | `0.4778` | `13.28` |
| `72h–168h (3–7d)` | `51,767` | `7,715` | `171` | `0.3105` | `1.75%` | `0.7157` | `0.3809` | `15.56` |
| `168h–336h (7–14d)` | `64,617` | `7,678` | `180` | `0.2951` | `1.31%` | `0.7566` | `0.3173` | `24.13` |
| `336h–720h (14–30d)` | `78,749` | `7,790` | `182` | `0.2844` | `2.10%` | `0.7773` | `0.2751` | `38.40` |
| `720h+ (30d+)` | `79,912` | `7,740` | `170` | `0.2823` | `2.16%` | `0.7944` | `0.2273` | `87.36` |

**Key Confounding Finding:** Raw failure prevalence declines slightly at longer intervals (`0.3229` -> `0.2823`) because stronger learners (`mean_prior_acc` `0.6672` -> `0.7944`, `mean_hint_rate` `0.4995` -> `0.2273`) return weeks later with extensive intervening practice (`87.36` attempts), whereas struggling learners are remediated sooner.

---

## 5. Mastery Eligibility Comparison (`dev`, `n = 336,669`)

| Cohort Definition | Rows | Learners | Prevalence | Median Elapsed (h) | p75 Elapsed (h) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `prior_correct >= 1` (baseline) | `336,669` | `14,041` | `0.2973` | `326.61` | `692.48` |
| `prior_correct >= 2` | `296,935` | `13,011` | `0.2908` | `314.59` | `672.07` |
| `consec_correct >= 2` | `223,899` | `11,881` | `0.2499` | `345.16` | `739.99` |
| `same_item_followup` | `6,368` | `2,655` | `0.2233` | `384.14` | `830.14` |
| `att >= 5 & acc >= 0.8` | `90,371` | `7,660` | `0.1789` | `360.27` | `782.76` |

Even `prior_correct >= 2` does not guarantee complete mastery, and `same_item_followup` represents only `1.89%` (`6,368 / 336,669`) of delayed observations.

---

## 6. Alternative Temporal Model Assessment

- **Horizon-Conditioned Binary Classification (Selected for KI-05):** Directly models `P(Y_{t0+H}=1 | F_{t0}, H)` with available data; requires no unidentifiable latent forgetting times.
- **Discrete-Time Survival Analysis:** Deferred to KI-06+ on consented scheduled `R1`–`R5` checkpoints where censoring and interval boundaries are well-defined.
- **Parametric Retention Curves (Power-Law / Half-Life):** Inferior discrimination on ASSISTments (`ROC-AUC ~0.6549`, `Brier ~0.2032`) vs. tabular baselines.
- **Heuristic Spaced Repetition:** Remains the safe production default (`HEURISTIC_ONLY`).

---

## 7. Versioned Experiment Protocol (`ki05_v1`)

- **Script & Output:** `data/research/experiments/ki05_v1/run_ki05_experiment.py` -> `data/research/experiments/ki05_v1/ki05_experiment_metrics.json` (gitignored; historical `data/research/models/` untouched).
- **Splits:** `train=279,331`, `val=57,338`, `test=63,656` (strictly learner-disjoint; `test` labeled **EXPLORATORY** because it was inspected in KI-03/KI-04).
- **Seed & Threads:** `random_state=42`, `n_jobs=4` (bounded for Apple M5 16 GB).

---

## 8. Actual Baseline & Model Results (Exploratory Test `n = 63,656`, `prev = 0.3006`)

| Model | Val AUC | Test AUC | PR-AUC | Acc | BalAcc | F1 | Brier | LogLoss | ECE10 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `train_prevalence` | 0.5000 | 0.5000 | 0.3006 | 0.6994 | 0.5000 | 0.0000 | 0.2103 | 0.6114 | 0.0023 |
| `train_skill_baseline` | 0.6206 | 0.6146 | — | — | — | — | 0.2027 | — | 0.0291 |
| `logreg_linear_ki05` | 0.6846 | 0.6901 | 0.4828 | 0.7144 | 0.5633 | 0.2796 | 0.1904 | 0.5636 | 0.0569 |
| `logreg_nonlinear_ki05` | 0.6849 | 0.6904 | 0.4834 | 0.7145 | 0.5635 | 0.2801 | 0.1903 | 0.5634 | 0.0555 |
| `rf_ki05` | 0.6829 | 0.6892 | 0.4803 | 0.7135 | 0.5658 | 0.2906 | 0.1910 | 0.5657 | 0.0150 |
| `lgb_ki05` | 0.6947 | 0.6991 | 0.4936 | 0.7164 | 0.5695 | 0.2989 | 0.1882 | 0.5576 | 0.0119 |
| `xgb_ki05` | **0.6953** | **0.6994** | **0.4932** | **0.7168** | **0.5706** | **0.3021** | **0.1881** | **0.5574** | **0.0109** |

- **200-Iter Learner-Clustered Bootstrap (`xgb_ki05` vs. `logreg_nonlinear_ki05`):** `mean_delta_roc_auc = +0.0092`, `95% CI [0.0075, 0.0110]`.

---

## 9. Horizon-Specific Performance (`test_exploratory`, `n = 63,656`)

| Bucket | `n` | `logreg_nonlinear_ki05` AUC / Brier | `xgb_ki05` AUC / Brier |
| :--- | ---: | ---: | ---: |
| `1h–24h` | `5,960` | `0.6546` / `0.2091` | `0.6588` / `0.2073` |
| `24h–72h` | `5,728` | `0.6747` / `0.1990` | `0.6821` / `0.1973` |
| `72h–168h` | `9,836` | `0.6929` / `0.1936` | `0.6992` / `0.1922` |
| `168h–336h` | `12,458` | `0.7051` / `0.1855` | `0.7090` / `0.1841` |
| `336h–720h` | `14,985` | `0.6937` / `0.1870` | `0.7036` / `0.1845` |
| `720h+` | `14,689` | `0.6897` / `0.1845` | `0.7055` / `0.1813` |

---

## 10. Calibration, Uncertainty & Horizon Sweep Behavior

Sweeping proposed horizons `[1, 6, 24, 72, 168, 336, 720]`h on a fixed learner profile (`prior_skill_attempts=6`, `prior_skill_correct=5`, `ewma=0.8`):
- **`logreg_linear_ki05`:** `0.1722 -> 0.1850 -> 0.1987 -> 0.2106 -> 0.2201 -> 0.2278 -> 0.2357` (strictly monotonic).
- **`logreg_nonlinear_ki05`:** `0.1960 -> 0.1972 -> 0.2028 -> 0.2110 -> 0.2195 -> 0.2274 -> 0.2362` (strictly monotonic).
- **`lgb_ki05`:** `0.1712 -> 0.1734 -> 0.1691 -> 0.1719 -> 0.1711 -> 0.1750 -> 0.1881` (non-monotonic dips at `24h` & `168h`).
- **`xgb_ki05`:** `0.1776 -> 0.1826 -> 0.1851 -> 0.1856 -> 0.1815 -> 0.1999 -> 0.1995` (non-monotonic dips at `168h` & `720h`).

Because unconstrained trees fit observational selection confounding, we do **not** force artificial monotonicity onto trees without prospective no-intervention data.

---

## 11. Resource Benchmarks (`ki05_v1`, Apple M5 `arm64`, `.venv-research`)

| Model | Train (s) | Test 63.6k Batch Infer (ms) | Artifact Size (B) |
| :--- | ---: | ---: | ---: |
| `logreg_linear_ki05` | `0.303` | `3.58` | `1,917` |
| `logreg_nonlinear_ki05` | `0.495` | `3.29` | `1,981` |
| `rf_ki05` | `2.244` | `155.45` | `694,212` |
| `lgb_ki05` | `1.670` | `140.05` | `704,708` |
| `xgb_ki05` | `1.588` | `42.48` | `918,671` |

---

## 12. Research Inference Contract

Implemented `backend/app/domain/prediction/horizon_research_contract.py` (`HORIZON_CONTRACT_VERSION="1.0.0"`, `SUPPORTED_HORIZON_RANGE_HOURS=(1.0, 2160.0)`) with `HorizonRiskRequest`, `HorizonRiskResponse`, `HorizonPredictionStatus`, and `validate_horizon_risk_request()` enforcing fail-closed rejection of future timestamps, out-of-range horizons, and cold-start learners without exposing estimated days until forgetting.

---

## 13. Actual Regression Results

- `.venv-research/bin/pytest backend/tests/test_ki05_temporal_modeling.py backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py backend/tests/test_ed_adapt_01_engine_and_api.py backend/tests/test_ed_ml_02_temporal_retention.py -v`: **33 passed, 0 failed, 0 skipped**.
- `.venv/bin/pytest -m "not local_corpus and not local_database and not local_model" backend/tests/test_ki05_temporal_modeling.py backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py -v`: **19 passed, 0 failed**.
- `.venv/bin/pip check`: `No broken requirements found.`

---

## 14. Protected Database Verification

All four protected database SHA-256 checksums verified unchanged:
- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 15. Proposed KI-06 Implementation

1. Wire `LongitudinalCycle` (`R1`–`R5`) export to `MODEL_FEATURE_COLUMNS` (39 features) and validate end-to-end on synthetic/disposable DBs.
2. Implement a monotonic discrete-time survival baseline for scheduled `R4`/`R5` checkpoints in `.venv-research`.
3. Prepare `ED-PILOT-02` institutional sign-off for consented Std 11–12 delayed-recall data collection.

---

## 16. KI-01 through KI-05 Git Checkpoint Plan (Do Not Auto-Commit)

1. `fix(ki): guard nullable revision_count and add KI-01..KI-05 regression suites`
   - `backend/app/domain/decay_engine/scheduler.py`
   - `backend/app/domain/prediction/horizon_research_contract.py`
   - `backend/tests/test_ki01_knowledge_intelligence_validation.py`
   - `backend/tests/test_ki04_governance_and_lineage.py`
   - `backend/tests/test_ki05_temporal_modeling.py`
2. `docs(research): add KI-01..KI-05 governance, lineage, model cards, and reports`
   - `.gitignore` (`.venv-research/`, `data/research/experiments/`)
   - `data/research/manifests/research_dataset_lineage_v1.json`
   - `data/research/manifests/model_acceptance_register_v1.json`
   - `docs/research/MODEL_CARDS_V1.md`
   - `docs/KI01_KNOWLEDGE_INTELLIGENCE_VALIDATION_REPORT.md` .. `docs/KI05_TEMPORAL_RETENTION_MODELING_REPORT.md`
3. Keep `DATA-SYNC-01` uncommitted files (`backend/tests/test_phase_ce2_batch2_batch3_pilot.py`, `docs/DATA_SYNC_01_CURRICULUM_CONTINUITY_REPORT.md`, etc.) separate.
