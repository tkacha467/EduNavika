# KI-03 Temporal Target and Dataset Qualification Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation`  
**Scope:** Model A & Model B target qualification, Model B dataset reconstruction from raw ASSISTments 2012–2013 archive, strengthened Model A evaluation with learner-clustered bootstrap, formal retention contract, and EduNavika longitudinal readiness (`KI-03`)  
**Final Verdict:** **RECONSTRUCTION VERIFIED — TARGET LIMITATIONS REMAIN**

---

## 1. Model A Exact Prediction Objective

- **Target Variable:** Binary `target_incorrect = 1 - correct` on the next sequential interaction for the same learner and `external_skill_id` (`data/research/splits/test_learner_grouped.csv`, `n = 39,939`, positive prevalence `0.2965`).
- **Observation Window & Cutoff:** All prior same-skill and global interactions strictly preceding the target `order_id` (`prior_skill_attempts >= 2`, `prior_skill_correct >= 1`).
- **Feature Schema:** 13 behavioral/recency features (`MODEL_A_FEATURES` in `backend/app/domain/prediction/research_inference_service.py`).
- **Outcome Timing:** Sequential `order_id` only; **no wall-clock timestamps or elapsed-time horizon**.
- **Scientific Meaning:** Predicts **next-item observational unsuccessful response** (`P(incorrect_t | history_<t)`), **not** time-dependent knowledge forgetting or retention decay.

---

## 2. Model B Exact Prediction Objective

- **Target Variable:** Binary `target_incorrect = 1 - correct` on a delayed same-skill follow-up interaction satisfying `elapsed_hours_since_last_skill >= 1.0`, `prior_skill_correct >= 1`, and valid `end_time >= start_time` (`temporal_retention_adapter.py`).
- **Feature Schema:** 20 causal features (`MODEL_B_ALL_FEATURES`, schema `1.0.0`): 14 behavior (`B0`) + 6 elapsed-time (`B1`) features.
- **Outcome Timing:** Variable elapsed time `elapsed_hours_since_last_skill` in `[1.0, 2160.0]` hours (90 days).
- **Task Separation:** Assessment-time retrospective prediction (`Task B1`: given observed `elapsed_hours` at follow-up) vs. prospective revision scheduling (`Task B2`, currently `RESEARCH_PENDING`).

---

## 3. Raw Dataset Provenance

- **Model A:** `data/research/raw/assistments_2009_2010_skill_builder_corrected_collapsed.csv` (`64,412,812` bytes, SHA-256 `162ef8d2d28bcbfea6591a282994062bd8d5eaa00636544292a0d268dca6e5da`), splits in `data/research/splits/` (`train=183,006`, `val=42,469`, `test=39,939`).
- **Model B:** `data/research/raw/assistments_2012_2013_with_predictions.zip` (`576,365,408` bytes, SHA-256 `7bb18f932f97e63c2eb34bb869c44cd4f46f4adec4d7fe02298578dbba572445`, CC BY 4.0, Figshare DOI `10.6084/m9.figshare.25310431`), containing `2012-2013-data-with-predictions-4-final.csv` (`3,009,494,391` bytes). Verified `118 GiB` free on `/Volumes/D-Drive`; streamed safely in-memory without modifying the archive.

---

## 4. Dataset Reconstruction Results (Model B)

Streaming `2012-2013-data-with-predictions-4-final.csv` through `build_causal_temporal_features()` in `backend/app/domain/prediction/temporal_retention_adapter.py`:

| Metric | Reconstructed Value | Historical `ed_ml_02_target_validation.json` | Match? |
| :--- | ---: | ---: | :--- |
| Raw CSV rows | `6,123,270` | `6,123,270` | Exact |
| Missing `skill_id` excluded | `3,411,457` | `3,411,457` | Exact |
| Non-binary `correct` excluded | `211` | — | — |
| Negative duration (`end_time < start_time`) excluded | `376` | — | — |
| Valid timestamped skill events | `2,711,226` | — | — |
| `all_followup_with_prior_correct` | `2,105,016` | `2,105,016` | **Exact** |
| `delayed_eligible_rows` (`>= 1.0h`) | `400,325` | `400,325` | **Exact** |
| `same_item_rows` | `7,533` | `7,533` | **Exact** |
| `multi_correct_ge2_rows` | `353,390` | `353,390` | **Exact** |
| `consec_correct_ge2_rows` | `266,355` | `266,355` | **Exact** |

---

## 5. Historical Split Reproducibility

- **Model A Splits:** Stored directly in `data/research/splits/` with `0` learner overlap (`train=2,676`, `val=556`, `test=618` learners). **100% reproducible.**
- **Model B Splits:**
  - Feature matrix (`400,325` rows) is **100% reproducible** via `temporal_retention_adapter.py`.
  - However, `assign_learner_split(raw_user_id)` yielded `train=283,566` (`11,640` learners), `val=58,106` (`2,405` learners), `test=58,653` (`2,498` learners), whereas `ed_ml_02_split_manifest.json` recorded `train=279,331`, `val=57,338`, `test=63,656` (because the historical script used a prefixed/salted `learner_research_id` string before `blake2b` hashing, and the exact prefix string is not preserved in `ed_ml_02_split_manifest.json`).
  - Therefore, our `58,653`-row split evaluation below is labeled a **re-hashed 70/15/15 learner-grouped evaluation**, **not** an exact reproduction of the untouched `63,656`-row historical holdout.

---

## 6. Target Validity (Model B)

- **What it measures:** `P(incorrect on observed delayed follow-up | causal history, elapsed_hours >= 1h)`.
- **Key Scientific Limitations:**
  1. **Selection Bias & Right-Censoring:** Only learners who *chose* to return to the same `skill_id` after `>= 1h` appear (`400,325` of `2,105,016` follow-ups). Learners who dropped out or mastered elsewhere are unobserved (right-censored).
  2. **Mastery Not Established:** `prior_skill_correct >= 1` is a weak acquisition criterion (1 lucky guess qualifies).
  3. **Intervening Practice & Item Heterogeneity:** `98.1%` (`392,792 / 400,325`) are different items (`is_same_item_as_last_skill == 0`) with unmodeled item difficulty; an incorrect answer may reflect **higher item difficulty or carelessness** rather than **forgetting**.
  4. **Variable Observational Horizon:** `elapsed_hours` is an observed outcome of learner behavior, not a randomized/scheduled delay.

---

## 7. Data Leakage Findings

- **Model A:** `0` learner overlap between `train`, `val`, and `test`.
- **Model B:** Causal min-heap (`prior_end_epoch <= current_start_epoch`) prevents overlapping-event leakage (`279,263` overlapping events handled). `EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS` excludes affect columns and post-cutoff features.
- **Note on Re-Hashed Split:** Evaluating the saved Model B `.joblib` artifacts on the re-hashed `58,653`-row split likely includes learners seen during historical training (`~70%` overlap), which is why those numbers are reported strictly as a **consistency check**, not an unbiased holdout estimate.

---

## 8. Model B Evaluation on Re-Hashed 58,653-Row Split (Non-Untouched Consistency Check)

*(Test prevalence = `0.2914`; `n = 58,653`; threshold = `0.50`)*

| Model | Acc | Prec | Rec | F1 | ROC-AUC | PR-AUC | Brier | Log Loss | ECE (10) | Batch Infer |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `model_b_lr` | 0.7188 | 0.5583 | 0.1677 | 0.2580 | 0.6774 | 0.4544 | 0.1901 | 0.5658 | 0.0961 | 17.20 ms |
| `model_b_rf` | 0.7212 | 0.5664 | 0.1848 | 0.2787 | 0.6826 | 0.4664 | 0.1888 | 0.5609 | 0.0132 | 159.34 ms |
| `model_b_xgb` | 0.7275 | 0.6039 | 0.1880 | 0.2867 | 0.7016 | 0.4941 | 0.1841 | 0.5483 | 0.0216 | 31.94 ms |
| `model_b_lgb` | 0.7254 | 0.5944 | 0.1811 | 0.2777 | 0.6964 | 0.4856 | 0.1853 | 0.5513 | 0.0206 | 131.25 ms |

---

## 9. Strengthened Model A Evaluation (`test_learner_grouped.csv`, `n = 39,939`)

- **Prevalence:** `0.2965` (`11,841` incorrect, `28,098` correct).
- **Baselines (`t = 0.50`):**
  - Majority class: `Acc=0.7035`, `ROC-AUC=0.5000`, `PR-AUC=0.2965`, `Brier=0.2090`.
  - Historical accuracy: `Acc=0.6682`, `Prec=0.4374`, `Rec=0.4159`, `F1=0.4264`, `ROC-AUC=0.6514`, `PR-AUC=0.4410`, `Brier=0.2114`, `ECE10=0.1324`.
- **Random Forest (`ed_ml_01_rf`) vs. LightGBM (`ed_ml_02_lgb`) at `t = 0.50`:**
  - `RF`: `Acc=0.7311`, `Prec=0.6290`, `Rec=0.2267`, `Spec=0.9437`, `BalAcc=0.5852`, `F1=0.3333`, `ROC-AUC=0.6909`, `PR-AUC=0.5102`, `Brier=0.1860`, `LogLoss=0.5550`, `ECE10=0.0255`.
  - `LightGBM`: `Acc=0.7305`, `Prec=0.6295`, `Rec=0.2210`, `Spec=0.9452`, `BalAcc=0.5831`, `F1=0.3272`, `ROC-AUC=0.6913`, `PR-AUC=0.5110`, `Brier=0.1859`, `LogLoss=0.5548`, `ECE10=0.0071`.
- **Calibration Bins (LightGBM, 10 uniform bins `[count, mean_pred, mean_obs]`):**
  - `[0]: (436, 0.0915, 0.1101)`, `[1]: (11116, 0.1587, 0.1572)`, `[2]: (13665, 0.2453, 0.2473)`, `[3]: (6698, 0.3448, 0.3504)`, `[4]: (3867, 0.4466, 0.4401)`, `[5]: (2142, 0.5456, 0.5486)`, `[6]: (1096, 0.6428, 0.6432)`, `[7]: (509, 0.7451, 0.7544)`, `[8]: (381, 0.8432, 0.8556)`, `[9]: (29, 0.9188, 0.9310)`.
- **Strata by `prior_skill_attempts`:**
  - `2–3` (`n=6,343`, `prev=0.2401`): LGB `ROC-AUC=0.6541`, RF `0.6518`
  - `4–9` (`n=11,908`, `prev=0.2717`): LGB `ROC-AUC=0.6878`, RF `0.6872`
  - `10+` (`n=18,797`, `prev=0.3445`): LGB `ROC-AUC=0.6972`, RF `0.6969`

---

## 10. Confidence Intervals and Paired Model Comparisons (500 Learner-Clustered Bootstraps, `seed=42`)

- `LightGBM ROC-AUC 95% CI`: `[0.6787, 0.7038]`
- `LightGBM Brier 95% CI`: `[0.1799, 0.1922]`
- `Delta ROC-AUC (LightGBM - RF)`: mean `+0.0004`, **95% CI `[-0.0013, 0.0018]`**
- `Delta Brier (LightGBM - RF)`: mean `-0.0001`, **95% CI `[-0.0004, 0.0002]`**
- **Interpretation:** LightGBM's discrimination gain over Random Forest is **not statistically significant** (CI spans zero) and **practically negligible**, though LightGBM provides superior 10-bin calibration (`ECE 0.0071` vs `0.0255`) and a `43x` smaller artifact (`699 KB` vs `30.5 MB`).

---

## 11. Formal Retention Prediction Contract

Define: `P(Y_{t0 + H} = 1 | F_{t0}, H, item_difficulty_meta)` where `Y_{t0 + H} = 1` indicates delayed recall failure on a scheduled, difficulty-controlled assessment at horizon `H in {24h, 72h, 168h, 336h, 720h}`:
- **Cutoff `t0`:** Completion timestamp of baseline acquisition/checkpoint round (`R3.submitted_at`).
- **Minimum Evidence:** `prior_skill_attempts >= 2`, `prior_skill_correct >= 1` (cold-start returns `INSUFFICIENT_HISTORY` and defers to `SpacedRepetitionScheduler`).
- **Missing Follow-Up:** Explicit censoring / `r4_observation_validity` status (`VALID`, `MISSED_WINDOW`, `CONTAMINATED_INTERVENING_PRACTICE`).
- **Horizon & Time-to-Threshold:** Do **not** compute `days_until_forgetting` via ad-hoc probability-to-days formulas; only report threshold-crossing horizons if using a calibrated monotonic survival/hazard model trained on scheduled follow-up intervals.

---

## 12. EduNavika Longitudinal Data Collection Gaps

Inspecting `backend/app/domain/prediction/longitudinal_contracts.py` (`MODEL_FEATURE_COLUMNS`, 39 features), `backend/app/api/v1/endpoints/longitudinal.py` (`R1`–`R5` cycles), and `docs/research/PILOT_CONSENT_AND_ASSENT_FORMS.md`:

| Capability | Existing Status | Gap |
| :--- | :--- | :--- |
| Baseline mastery (`R1`/`R3`), delayed checkpoints (`R4`/`R5`), `LearningEvent` hints/RT | **Implemented** | **0 enrolled consented participants** |
| Item difficulty metadata (`r3_difficulty_*_frac`) | **Contracted in schema** | Item difficulty calibration sparse/null in active curriculum |
| Consent, assent & `ResearchApprovalRecord` | **Implemented & drafted** | Awaiting IRB/institutional sign-off (`DRAFT_FOR_INSTITUTIONAL_REVIEW`) |
| `ResearchPseudonym` export pipeline | **Implemented** | Needs end-to-end validation with real pilot cohort |

---

## 13. Scientific Limitations

1. Both Model A and Model B are trained on external US middle-school math (ASSISTments), not Indian Std 11–12 STEM learners.
2. Model B suffers from observational follow-up selection bias and unmodeled item difficulty.
3. Exact historical Model B `63,656`-row split hash key is undocumented in `ed_ml_02_split_manifest.json` (though the `400,325`-row feature matrix is 100% reproducible).

---

## 14. Production Integration Restrictions & Protected DB Verification

- `settings.ENABLE_RESEARCH_ADAPTIVE_API` verified `False`.
- `StudentLearningProfileService.build_profile()` returns `forgetting_forecast_global.status = "NOT_READY"`, `probability = None`.
- Production `.venv/bin/pip check` passed (`No broken requirements found.`).
- All 4 protected DB SHA-256 checksums verified unchanged:
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 15. Recommended KI-04 Implementation Plan

1. **P0 — Scheduled Pilot Telemetry Dry-Run:** Validate `LongitudinalCycle` (`R1`–`R5`) -> `MODEL_FEATURE_COLUMNS` (39 features) export on synthetic/disposable DBs in `.venv-research`, including right-censoring and missing-RT flags.
2. **P1 — Monotonic Discrete-Time Survival / Hazard Prototype:** Implement a monotonic discrete-time survival baseline (e.g., logistic hazard over horizon bins `[24h, 72h, 168h, 336h, 720h]`) ready for consented pilot data so horizon curves cannot invert.
3. **P2 — Institutional Pilot Launch Gate:** Obtain IRB/guardian consent sign-off (`ResearchApprovalRecord`) before collecting Std 11–12 delayed recall observations.
