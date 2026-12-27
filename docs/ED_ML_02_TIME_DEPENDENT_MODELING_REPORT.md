# ED-ML-02 Time-Dependent Knowledge Decay & Advanced Tabular Modeling Report

**Project:** EduNavika (`D:\EduNavika`, branch `feat/longitudinal-assessment-engine`, commit `6d7915d`)  
**Environment:** Python `3.11.9` (`.venv`), `scikit-learn==1.9.1`, `scipy==1.17.1`, `joblib==1.6.0`, `xgboost==3.2.0`, `lightgbm==4.7.0` (`pip check` exit `0`)

---

## 1. Provenance, Licensing & Raw Timestamp Audit (Model B)
- **Dataset:** `data/research/raw/assistments_2012_2013_with_predictions.zip` (`576,365,408` bytes, `SHA-256: 7bb18f932f97e63c2eb34bb869c44cd4f46f4adec4d7fe02298578dbba572445`), Figshare DOI `10.6084/m9.figshare.25310431`, **CC BY 4.0** license.
- **Full Audit:** `6,123,270` raw rows (`46,674` learners, `0` duplicate/multi-skill `problem_log_id` rows, `0` missing/invalid timestamps, `727` negative durations excluded, `279,263` overlapping learner events handled via causal `end_time` min-heap).
- **Delayed Target (`elapsed_hours >= 1.0`, `prior_skill_correct >= 1`):** `400,325` eligible rows (`119,220` incorrect, prevalence `0.2978`).
- **Protocol B (Unseen-Learner Split, 0 overlap):** Train `279,331` (`11,559` learners), Val `57,338` (`2,482` learners), Test `63,656` (`2,502` learners, prevalence `0.3006`).

---

## 2. Retention Analysis & Confounding Across Time Bins (Workstream G)
Observed incorrect rate across `2,105,016` follow-up rows (`>= 0h`):
- `<1h`: `n=1,704,691`, incorrect `0.2590` (low prior acc `<0.6`: `0.3850`)
- `1-6h`: `n=12,552`, incorrect `0.3168` (`0.4409`)
- `6-24h`: `n=25,016`, incorrect `0.3291` (`0.4354`)
- `1-3d`: `n=35,744`, incorrect `0.3245` (`0.4569`)
- `3-7d`: `n=61,603`, incorrect `0.3110` (`0.4813`)
- `7-14d`: `n=77,075`, incorrect `0.2953` (`0.4952`)
- `14-30d`: `n=93,734`, incorrect `0.2857` (`0.4974`)
- `>30d`: `n=94,601`, incorrect `0.2824` (`0.4459`)

Raw aggregate incorrect rate declines after `6-24h` because high-prior-accuracy learners dominate long follow-up intervals; within low-prior-accuracy learners (`<0.6`), incorrect rate rises from `0.3850` (`<1h`) to `0.4974` (`14-30d`).

---

## 3. Model B Evaluation, Memory Baselines & Time-Feature Ablation (Protocol B Test, `n=63,656`)

| Model / Experiment | ROC-AUC (95% CI) | AP | Brier | Log Loss |
| :--- | :--- | :--- | :--- | :--- |
| Prevalence Baseline | `0.5000` | `0.3006` | `0.2103` | `0.6114` |
| Historical Accuracy | `0.6538` (`0.6462–0.6614`) | `0.4452` | `0.2095` | `1.0763` |
| Exponential Retention ($\lambda=0.000131$) | `0.6515` (`0.6442–0.6585`) | `0.4452` | `0.2059` | `0.6184` |
| Half-Life Retention ($h=5246.89\text{h}$) | `0.6515` (`0.6441–0.6584`) | `0.4450` | `0.2059` | `0.6184` |
| Power-Law Retention ($\alpha=0.2707, \beta=0.0269$) | `0.6549` (`0.6475–0.6624`) | `0.4529` | `0.2032` | `0.5981` |
| B0 Behavior-Only (LR) | `0.6887` (`0.6810–0.6957`) | `0.4779` | `0.1908` | `0.5646` |
| B1 Time-Only (LR) | `0.5667` (`0.5607–0.5733`) | `0.3685` | `0.2075` | `0.6052` |
| B2 Behavior + Time (LR) | `0.6910` (`0.6836–0.6979`) | `0.4832` | `0.1902` | `0.5631` |
| B2 Behavior + Time (`LGBMClassifier` RF mode*) | `0.6915` (`0.6847–0.6980`) | `0.4847` | `0.1904` | `0.5642` |
| **B2 LightGBM** (`num_leaves=31, lr=0.05`) | `0.6993` (`0.6926–0.7056`) | `0.4939` | `0.1881` | `0.5575` |
| **B2 XGBoost** (`max_depth=6, lr=0.05`) | **`0.6998`** (`0.6929–0.7061`) | **`0.4951`** | **`0.1880`** | **`0.5570`** |

*Note: `sklearn.ensemble._hist_gradient_boosting._binning` was blocked by Windows Application Control in this session, so RF mode used `LGBMClassifier(boosting_type="rf")`.*
- **Paired Time-Feature Ablation (`B2 - B0`, 100-sample learner-clustered bootstrap):**
  - LR: `ΔROC-AUC = +0.0024` [`0.0016, 0.0033`], `ΔAP = +0.0054` [`0.0038, 0.0070`], `ΔBrier = -0.0007`
  - RF: `ΔROC-AUC = +0.0014` [`0.0009, 0.0020`], `ΔAP = +0.0032` [`0.0017, 0.0045`], `ΔBrier = -0.0004`
- **Global Calendar Holdout (`>= 2013-04-01`, `n=124,383`):** LightGBM achieved `ROC-AUC = 0.6911`, `AP = 0.5041`, `Brier = 0.1945`, `Log Loss = 0.5725`.

---

## 4. Model A Advanced Comparison (Frozen ED-ML-01 Splits)
- **Protocol B (`n=39,939`):** LightGBM `ROC-AUC = 0.6913` (`0.6779–0.7018`), `AP = 0.5110`, `Brier = 0.1859`, `Log Loss = 0.5548`; XGBoost `ROC-AUC = 0.6888`, `AP = 0.5073`, `Brier = 0.1865`, `Log Loss = 0.5562` (vs ED-ML-01 RF `0.6909` and LR `0.6735`).

---

## 5. Verification & Database Protection
- **Isolated Research Tests:** `11 passed, 0 failed` (`test_ed_ml_02_temporal_retention.py`, `test_ed_core_02_research_pipeline.py` with `--noconftest`). `conftest.py`-dependent API/DB tests hit a Windows Application Control block on `pymupdf._extra`.
- **Protected Databases:** `edunavika.db` `SHA-256` unchanged (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`); `data/edunavika_runtime.db` `SHA-256` unchanged (`ee75e6aa414411403ee0f8f199a2860d97c2df369acbab29bb33097fe083a12b`), `integrity_check = ok`, `0` FK violations, `106` chapters, `624` topics, `0` MCQs, `0` `learning_contents`.
