# ED-ML-03 Scientific Validation, Explainable AI, Uncertainty & Retention Intelligence Report

**Project:** EduNavika (`D:\EduNavika`, branch `feat/longitudinal-assessment-engine`, commit `6d7915d`)  
**Environment:** Python `3.11.9` (`.venv`), `scikit-learn==1.9.1`, `xgboost==3.2.0`, `lightgbm==4.7.0`, `pymupdf==1.27.2` (`pip check` exit `0`)

---

## 1. Dependency Compatibility & Windows Smart App Control Audit
- **Operational:** `LogisticRegression`, `IsotonicRegression`, `XGBClassifier` (+ native TreeSHAP), `LGBMClassifier` (+ native TreeSHAP & RF mode), `rapidocr_onnxruntime`, `rapid_latex_ocr`, `llama_cpp`.
- **Blocked by Windows Smart App Control (`CodeIntegrity` Event IDs `3033`, `3077`, `3118`):**
  - `pymupdf/_extra.cp311-win_amd64.pyd` (blocks `conftest.py` -> `backend.app.main` -> `pyq_processing_engine` -> `pymupdf`)
  - `sklearn/ensemble/_hist_gradient_boosting/_binning.cp311-win_amd64.pyd` (blocks `sklearn.ensemble.RandomForestClassifier`)
  - `faiss/_swigfaiss.pyd` (`NumpyVectorStore` fallback active)

---

## 2. Independent Reproduction & Paired Model Comparisons (100-sample learner-clustered bootstrap, `seed=42`)
- **PR-AUC Reconciliation:** ED-ML-01 PR-AUC (`0.5110` Model A LightGBM) matches `average_precision_score` (`trapezoidal_pr_auc = 0.5109`).
- **Model A (Protocol B, `n=39,939`):**
  - LightGBM: `ROC-AUC = 0.6913`, `AP = 0.5110`, `Brier = 0.1859`, `Log Loss = 0.5548`
  - XGBoost: `ROC-AUC = 0.6888`, `AP = 0.5073`, `Brier = 0.1865`, `Log Loss = 0.5562`
  - Logistic Regression: `ROC-AUC = 0.6735`, `AP = 0.4800`, `Brier = 0.1903`, `Log Loss = 0.5655`
  - Paired `LightGBM - LR`: `ΔROC-AUC = +0.0178` [`0.0152, 0.0209`]; `LightGBM - XGB`: `ΔROC-AUC = +0.0023` [`-0.0000, 0.0051`].
- **Model B (Protocol B, `n=63,656`):**
  - **XGBoost (`model_b_xgboost_v1`):** `ROC-AUC = 0.6998`, `AP = 0.4951`, `Brier = 0.1880`, `Log Loss = 0.5570` (`0.162 ms` single p50, `5.37 ms` / 10k batch)
  - **LightGBM (`model_b_lightgbm_v1`):** `ROC-AUC = 0.6993`, `AP = 0.4939`, `Brier = 0.1881`, `Log Loss = 0.5575` (`0.357 ms` single p50)
  - **Logistic Regression:** `ROC-AUC = 0.6910`, `AP = 0.4832`, `Brier = 0.1902`, `Log Loss = 0.5631`
  - Paired `XGBoost - LR`: `ΔROC-AUC = +0.0088` [`0.0074, 0.0106`]; `XGBoost - LightGBM`: `ΔROC-AUC = +0.0005` [`-0.0000, 0.0012`].
  - **Memory Baseline Audit:** `exp(-λt)` and `2^(-t/h)` are mathematically identical (`h = ln(2)/λ`). Beta-Binomial smoothed historical accuracy (`m=5`) eliminated raw historical log-loss instability (`1.0763 -> 0.5733`, `ROC-AUC = 0.6689` vs Power-Law `0.6549`).
  - **Time-Feature Ablation (`B2 - B0` LR):** Significant across `short_1_24h` (`+0.0041` [`0.0002, 0.0078`]), `long_ge_24h` (`+0.0025` [`0.0015, 0.0033`]), and `multi_correct_ge2` (`+0.0023` [`0.0014, 0.0031`]).

---

## 3. Calibration, XAI, Confounding & Uncertainty
- **Calibration:** XGBoost native `ECE = 0.0042` (`intercept = 0.0233`, `slope = 1.0326`); LightGBM native `ECE = 0.0050` (Platt `0.0041`, Isotonic `0.0044`). Subgroup LightGBM ECE ranges from `0.0035` (dense `>10`) to `0.0164` (`short_1_24h`).
- **TreeSHAP:** Top global features in both LightGBM and XGBoost are `prior_skill_accuracy`, `prior_global_accuracy`, `prior_mean_response_time_ms`, and `prior_skill_ewma_accuracy`.
- **Confounding:** Adjusted Logistic Regression controlling for `prior_skill_accuracy`, `prior_global_accuracy`, `prior_skill_attempts`, and `is_same_item_as_last_skill` yields a positive coefficient (`+0.0289`) on `log1p_elapsed_hours_since_last_skill`, confirming that the raw aggregate decline after `24h` is selection confounding.
- **Uncertainty:** 5-member LightGBM ensemble `std = 0.0150` (`p95 = 0.0326`); split-conformal (`alpha = 0.10`) achieved `0.9047` Test coverage (`avg set size = 1.4815`).

---

## 4. Isolated Inference Service, Tests & Database Protection
- **Service:** [research_inference_service.py](file:///D:/EduNavika/backend/app/domain/prediction/research_inference_service.py) enforces SHA-256 verification, schema ordering, `INSUFFICIENT_HISTORY`, `OUT_OF_DISTRIBUTION`, and `RESEARCH_ONLY` isolation.
- **Tests:** `15 passed, 0 failed` (`--noconftest`, `test_ed_ml_03_scientific_validation.py`, `test_ed_ml_02_temporal_retention.py`, `test_ed_core_02_research_pipeline.py`); `conftest.py` full-backend tests blocked by AppControl on `pymupdf._extra`.
- **Protected DBs:** `edunavika.db` (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`) and `data/edunavika_runtime.db` (`ee75e6aa414411403ee0f8f199a2860d97c2df369acbab29bb33097fe083a12b`, `integrity_check = ok`, `0` FK violations, `106` chapters, `624` topics, `0` MCQs/LCs) untouched.
