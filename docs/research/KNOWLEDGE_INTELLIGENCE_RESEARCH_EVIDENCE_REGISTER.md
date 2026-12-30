# Knowledge Intelligence Research Evidence Register (KI-01 through KI-09)

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation`  
**Status:** **ENGINEERING ACCEPTED — RESEARCH VALIDATION REQUIRED**

---

## 1. Evidence Classification Matrix

| Capability / Claim | Status | Supporting Evidence | Missing / Blocking Evidence |
| :--- | :--- | :--- | :--- |
| Point-in-time feature extraction (`PointInTimeFeatureExtractor`, `temporal_retention_adapter.py`) | **Engineering Verified** | Causal min-heap (`prior_end <= current_start`), cutoff filter, 35+ unit tests | — |
| Model A (`model_a_lightgbm_v1`) | **Historical Benchmark Reproduced (LEVEL 3)** | `n=39,939` unseen learners (`ROC-AUC=0.6913`, `Brier=0.1859`, `ECE10=0.0071`) | Wall-clock horizon, Std 11–12 data |
| Model B (`model_b_xgboost_v1`, `model_b_lightgbm_v1`) | **Historical Benchmark Reproduced (LEVEL 3)** | `n=63,656` unseen learners (`XGB ROC-AUC=0.6998`, `Brier=0.1880`) | Independent future-cohort external validation, Std 11–12 data |
| Exploratory `ki05_v1` & Prospective `18f` (`ki06_v1`) | **Exploratory Research Verified** | `xgb_prospective_18_ki06` `val ROC-AUC=0.6937`, Platt OOF `ECE10=0.0099` | Untouched confirmatory cohort |
| Real Std 11–12 retention / forgetting curve | **Target-Population Validation Unavailable** | `0` consented longitudinal EduNavika observations | Prospective `ED-PILOT-02` study |
| Revision intervention effectiveness | **Intervention Effectiveness Unavailable** | Heuristic planner & simulation verified for constraints only | Randomized / controlled revision outcome trial |
| Production ML deployment | **Production ML Approval Unavailable** | `ENABLE_RESEARCH_ADAPTIVE_API=False`, `forgetting_forecast_global.status="NOT_READY"` | `LEVEL 5–7` evidence |

---

## 2. Longitudinal Std 11–12 Research Protocol (Proposed — Not Initiated)

- **Research Questions:** (1) Does prospective `P(Y_{t0+H}=1 | F_{t0}, H)` predict delayed recall failure on Std 11–12 Science topics better than historical accuracy and heuristic spaced repetition? (2) Does capacity-constrained spaced revision improve delayed recall (`R4`/`R5`) without increasing study burden?
- **Outcomes:** Primary: binary delayed recall failure (`R4` at scheduled interval `H in {1d, 3d, 7d, 14d, 30d}`); Secondary: `R5` consolidation delta, revision adherence, study time.
- **Design & Governance:** `R1` diagnostic -> `R2` practice -> `R3` baseline mastery -> randomized/scheduled `R4` & `R5` with comparable human-reviewed item difficulty (`AcademicReviewService`), recorded intervening practice, explicit right-censoring (`r4_observation_validity`), learner-grouped evaluation (`ResearchPseudonym`), IRB/guardian consent + minor assent (`ResearchApprovalRecord`, `docs/research/PILOT_CONSENT_AND_ASSENT_FORMS.md`). Sample size to be determined via formal cluster-adjusted power analysis prior to enrollment.

---

## 3. Reproducibility Package

- **Environment:** Python `3.11.18` (`.venv-research`, `requirements.txt` + `requirements-research.txt` + `pandas`: `numpy==1.26.4`, `pandas==3.0.6`, `scipy==1.17.1`, `scikit-learn==1.9.1`, `joblib==1.6.0`, `xgboost==3.2.0`, `lightgbm==4.7.0`).
- **Datasets:** ASSISTments 2009–2010 (`sha256: 162ef8d2...`), ASSISTments 2012–2013 (`sha256: 7bb18f93...`, CC BY 4.0, Figshare DOI `10.6084/m9.figshare.25310431`).
- **Pseudonymization & Split:** `sha256(f"{SOURCE_DATASET_ID}::{raw_user_id}")[:16]` -> `blake2b(..., digest_size=4) % 100` (`<70 train`, `<85 val`, `>=85 test`), `random_state=42`.
- **Verification Command:** `.venv-research/bin/pytest backend/tests/test_ki*.py backend/tests/test_ed_adapt_01_engine_and_api.py backend/tests/test_ed_ml_02_temporal_retention.py -v`
