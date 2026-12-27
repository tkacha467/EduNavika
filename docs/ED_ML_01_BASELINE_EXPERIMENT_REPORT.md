# ED-ML-01 Baseline Experiment Report

**Project:** EduNavika (`D:\EduNavika`, branch `feat/longitudinal-assessment-engine`, commit `6d7915d`)  
**Phase:** ED-ML-01 — Leakage-Safe Machine Learning Baselines & Time-Based Knowledge Decay Data Acquisition  
**Environment:** Python `3.11.9` (`.venv`), `scikit-learn==1.9.1`, `scipy==1.17.1`, `joblib==1.6.0` (`pip check` clean)

---

## 1. Executive Summary
- **Model A (Sequential Unsuccessful-Response Prediction):** Trained and evaluated leakage-safe `LogisticRegression` (`C=0.01`) and `RandomForestClassifier` (`max_depth=14`, `n_estimators=100`) against `PrevalenceBaseline` and `HistoricalAccuracyBaseline` on `assistments_2009_2010_skill_builder_corrected_collapsed.csv`.
- **Primary Model Selection:** `random_forest_protocol_b.joblib` achieved the strongest unseen-learner generalization on Protocol B (`ROC-AUC = 0.6909` [95% CI: `0.6792–0.7047`], `PR-AUC = 0.5102` [95% CI: `0.4815–0.5374`], `Brier = 0.1860`, `Log Loss = 0.5550`), outperforming Logistic Regression (`ROC-AUC = 0.6735`, `PR-AUC = 0.4800`, `Brier = 0.1903`, `Log Loss = 0.5655`) and Historical Accuracy (`ROC-AUC = 0.6514`, `PR-AUC = 0.4410`, `Brier = 0.2114`, `Log Loss = 0.9641`).
- **Model B (Time-Based Knowledge Decay):** Strictly separated from Model A. Acquired and audited `assistments_2012_2013_with_predictions.zip` (`576,365,408` bytes, `SHA-256: 7bb18f932f97e63c2eb34bb869c44cd4f46f4adec4d7fe02298578dbba572445`) containing `2012-2013-data-with-predictions-4-final.csv` with verified wall-clock `start_time` and `end_time` columns. Model B training has **not** started and awaits a separately approved protocol.

---

## 2. Dataset Semantics & Feature Leakage Audit (Model A)
- **Dataset:** `data/research/raw/assistments_2009_2010_skill_builder_corrected_collapsed.csv` (`SHA-256: 162ef8d2d28bcbfea6591a282994062bd8d5eaa00636544292a0d268dca6e5da`)
- **Atomicity:** `346,860` raw rows = `346,860` unique `(user_id, order_id)` pairs (`0` multi-skill expanded pairs).
- **Eligible Subset:** `265,414` prior-acquisition eligible rows across `3,850` learners (`367` of `4,217` raw learners excluded for lacking prior acquisition).
- **Feature Allowlist (13 pre-cutoff features):** `prior_skill_attempts`, `prior_skill_correct`, `prior_skill_incorrect`, `prior_skill_accuracy`, `prior_skill_accuracy_is_missing`, `prior_skill_ewma_accuracy`, `prior_skill_hint_count`, `prior_skill_hint_rate`, `prior_mean_response_time_ms`, `prior_rt_is_missing`, `steps_since_last_skill_practice`, `prior_global_attempts`, `prior_global_accuracy`.
- **Leakage Controls:** All current-attempt outcomes/telemetry (`correct`, `target_incorrect`, `ms_first_response`, `hint_count`, `attempt_count`, `bottom_hint`, `first_action`, `overlap_time`) excluded; imputation and scaling fit inside `sklearn.pipeline.Pipeline` on training data only; no wall-clock time features fabricated from `order_id`.

---

## 3. Model A Evaluation Results

### 3.1 Protocol B (Primary — Unseen-Learner Grouped Split, 0 Learner Overlap)
`Train = 183,006` (`prevalence = 0.3179`), `Val = 42,469`, `Test = 39,939` (`prevalence = 0.2965`).

| Model | ROC-AUC (95% CI) | PR-AUC / AP (95% CI) | Brier | Log Loss | Acc (@0.5) | F1 (@val-tuned) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Prevalence Baseline | `0.5000` | `0.2965` | `0.2090` | `0.6089` | `0.7035` | `0.0000` |
| Historical Accuracy | `0.6514` | `0.4410` | `0.2114` | `0.9641` | `0.6682` | `0.4903` (@0.275) |
| Logistic Regression (`C=0.01`) | `0.6735` (`0.6624–0.6859`) | `0.4800` (`0.4549–0.5094`) | `0.1903` | `0.5655` | `0.7242` | `0.4987` (@0.250) |
| Random Forest (`depth=14`) | **`0.6909`** (`0.6792–0.7047`) | **`0.5102`** (`0.4815–0.5374`) | **`0.1860`** | **`0.5550`** | **`0.7311`** | **`0.5112`** (@0.250) |

### 3.2 Protocol A (Temporal Within-Learner Split)
`Train = 184,370` (`prevalence = 0.3021`), `Val = 39,803`, `Test = 41,241` (`prevalence = 0.3241`).

| Model | ROC-AUC (95% CI) | PR-AUC / AP (95% CI) | Brier | Log Loss | Acc (@0.5) | F1 (@val-tuned) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Prevalence Baseline | `0.5000` | `0.3241` | `0.2196` | `0.6311` | `0.6759` | `0.0000` |
| Historical Accuracy | `0.6747` | `0.5020` | `0.2113` | `0.8185` | `0.6650` | `0.5303` (@0.275) |
| Logistic Regression (`C=0.01`) | `0.6965` (`0.6879–0.7042`) | `0.5321` (`0.5142–0.5450`) | `0.1946` | `0.5746` | `0.7128` | `0.5405` (@0.250) |
| Random Forest (`depth=14`) | **`0.7079`** (`0.6985–0.7159`) | **`0.5609`** (`0.5421–0.5740`) | **`0.1909`** | **`0.5657`** | **`0.7176`** | **`0.5495`** (@0.275) |

---

## 4. Calibration, Explainability & Subgroup Analysis (Protocol B)
- **Calibration:** Platt sigmoid scaling on validation logits preserved native probability calibration (`LR: Brier 0.1903 -> 0.1903, Log Loss 0.5655 -> 0.5655`; `RF: Brier 0.1860 -> 0.1860, Log Loss 0.5550 -> 0.5550`). Diagnostic plots saved to `data/research/reports/figures/protocol_b_{roc,pr,calibration}.png`.
- **Top LR Standardized Coefficients:** `prior_skill_ewma_accuracy` (`-0.3954`), `prior_global_accuracy` (`-0.2559`), `prior_skill_incorrect` (`+0.2312`), `prior_skill_hint_rate` (`+0.1574`).
- **Top RF Validation Permutation Importances:** `prior_skill_ewma_accuracy` (`0.0243`), `prior_global_accuracy` (`0.0208`), `prior_skill_accuracy` (`0.01072`), `prior_skill_incorrect` (`0.00677`).
- **Subgroups (Protocol B Test ROC-AUC):**
  - Short skill history (`1–2` attempts, `n=6,078`): `LR = 0.5829`, `RF = 0.6179`
  - Long skill history (`>5` attempts, `n=25,546`): `LR = 0.6881`, `RF = 0.6985`
  - Low prior accuracy (`<0.5`, `n=7,770`): `LR = 0.6435`, `RF = 0.6671`
  - High prior accuracy (`>=0.8`, `n=12,622`): `LR = 0.5584`, `RF = 0.6055`

---

## 5. Timestamped Dataset Acquisition (Model B Preparation)
- Probed Figshare DOI `10.6084/m9.figshare.25310431` (`HTTP 403`), then acquired `assistments_2012_2013_with_predictions.zip` (`576,365,408` bytes, `SHA-256: 7bb18f932f97e63c2eb34bb869c44cd4f46f4adec4d7fe02298578dbba572445`) via the Google Drive mirror.
- Verified `2012-2013-data-with-predictions-4-final.csv` includes wall-clock `start_time` and `end_time` columns.

---

## 6. Verification & Database Protection
- **Targeted Pytest Suite:** `27 passed, 0 failed, 0 skipped` (`test_ed_ml_01_baselines.py`, `test_ed_core_02_research_pipeline.py`, `test_phase_f_longitudinal_dataset.py`, `test_learning_events.py`, `test_learning_event_telemetry.py`, `test_pr03a_product_scope_and_auth.py`, `test_pr03b2a_legacy_scope_isolation.py`, `test_pr03b2d_backend_scope_guards.py`).
- **Dependency Health:** `pip check` exited `0` (`No broken requirements found.`).
- **Protected Databases:** `edunavika.db` `SHA-256` unchanged (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`); `data/edunavika_runtime.db` `integrity_check = ok`, `106` chapters, `624` topics, `0` MCQs, `0` `learning_contents`.
