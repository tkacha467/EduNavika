# EduNavika — ML-READY-01 Prospective Research Validation Report

**Date:** 2027-01-01  
**Branch:** `feat/knowledge-decay-research-readiness`  
**Worktree:** `/Volumes/D-Drive/Developer/EduNavika-ml-ready`  
**Baseline:** `7cbf707` (`feat/edunavika-ui-integration`, `FREEZE-01`)  
**Verdict:** **`RESEARCH VALIDATION FRAMEWORK READY WITH LIMITATIONS`** *(Prospective validation framework, leakage guards, and governance gates verified; `0` consented longitudinal EduNavika Std 11–12 learner observations exist, so `LEVEL 5–7` scientific validation remains blocked pending prospective data collection.)*

---

## 1. Reconciliation of Existing Research Datasets, Models & Limitations

Per `data/research/manifests/research_dataset_lineage_v1.json`, `data/research/manifests/model_acceptance_register_v1.json`, and `docs/research/MODEL_CARDS_V1.md`:

| Model ID | Dataset & Split (Learner-Disjoint) | Target | Verified Metrics | Highest Level | Key Limitations |
|---|---|---|---|---|---|
| `model_a_lightgbm_v1` | ASSISTments 2009–2010 (`test=39,939`, `618` unseen learners) | Sequential `1 - correct` (`prior_skill_attempts >= 2`, `prior_skill_correct >= 1`) | `ROC-AUC=0.6913`, `PR-AUC=0.5110`, `Brier=0.1859`, `ECE10=0.0071` | **LEVEL 3** | No wall-clock elapsed time; US middle-school math; `+0.0004` AUC vs RF non-significant |
| `model_b_lightgbm_v1` | ASSISTments 2012–2013 (`test=63,656`, `2,502` unseen learners) | Delayed `1 - correct` (`elapsed_hours in [1.0, 2160.0]`, `prior_skill_correct >= 1`) | `ROC-AUC=0.6993`, `AP=0.4938`, `Brier=0.1881`, `LogLoss=0.5575` | **LEVEL 3** | Observational return bias; `98.1%` different-item follow-ups; non-monotonic horizon curves |
| `model_b_xgboost_v1` | ASSISTments 2012–2013 (`test=63,656`, `2,502` unseen learners) | Same as `model_b_lightgbm_v1` | `ROC-AUC=0.6998`, `AP=0.4951`, `Brier=0.1880`, `LogLoss=0.5570` | **LEVEL 3** | Observational confounding (`mean_intervening` grows `~10–13` → `~74–91` at `30d+`); `81.5%` non-monotonic profiles in `xgb_ki05` |

- Production remains locked to **`HEURISTIC_ONLY`** with `ENABLE_RESEARCH_ADAPTIVE_API=False`.

---

## 2. Prospective Feature Availability & Leakage Audit

- **Assessment-Time (`ASSESSMENT_TIME`, 20 features):** All 20 `MODEL_B_ALL_FEATURES` are observable right before a known assessment (`t0 = t_assess - epsilon`), including `intervening_other_attempts` and `is_same_item_as_last_skill`.
- **Prospective Horizon (`PROSPECTIVE_HORIZON`, 18 features):** At `t0 = last_completed_at`, post-`t0` context (`intervening_other_attempts`, `is_same_item_as_last_skill`) is **not observable**.
  - `horizon_research_contract.py` (`v1.1.0`) and `prospective_validation.py` explicitly reject both post-cutoff features (`INVALID_FEATURES`) and all `EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS`.
  - `PointInTimeFeatureExtractor` enforces `timestamp <= cutoff_timestamp` and `temporal_retention_adapter.py` enforces `prior_end <= current_start` via causal min-heap.
  - Cross-split learner overlap and chronological train/test inversion are explicitly detected by `audit_prospective_feature_integrity()`.

---

## 3. Longitudinal Evaluation Protocol (EduNavika Std 11–12)

1. **Cohort & Events:** Consented Std 11–12 Science learners (`Physics`, `Chemistry`, `Mathematics`, `Biology`) generating immutable `LearningEvent` records (`R1` diagnostic → `R2` practice → `R3` baseline mastery → scheduled `R4`/`R5` delayed recall assessments at `H in {1d, 3d, 7d, 14d, 30d}`).
2. **Censoring & Missingness:** Explicit state tracking (`OBSERVED`, `RIGHT_CENSORED`, `DROPOUT`, `INTERVENING_PRACTICE`). Unobserved or intervening-practice episodes are excluded from unadjusted accuracy denominators and tracked in `EligibilitySummary` rather than silently dropped.
3. **Validation Split:** Strictly learner-disjoint (`sha256` + `blake2b` grouping via `ResearchPseudonym`) **combined with** chronological temporal holdout (`max(train_ts) <= min(test_ts)`).
4. **Metrics:** Discrimination (`ROC-AUC`), proper scoring (`Brier`, `LogLoss`), calibration (`ECE10`, `MCE10`), subgroup stratification (`subject`, `standard`, `horizon_bucket`, `prior_accuracy_tier`), and revision-policy comparison (`failure_rate_delta`, `adherence_rate_delta`, `mean_minutes_delta`).

---

## 4. Reusable Research Validation Utilities

Implemented in [`backend/app/domain/prediction/prospective_validation.py`](file:///Volumes/D-Drive/Developer/EduNavika-ml-ready/backend/app/domain/prediction/prospective_validation.py) with zero research-library lock-in (runs in both `.venv` and `.venv-research`):
- `audit_prospective_feature_integrity()` — verifies prospective 18-feature contract, leaky-column exclusion, `feature_ts <= prediction_ts <= assessment_ts`, learner disjointness, and temporal split ordering.
- `evaluate_dataset_eligibility()` — enforces consent, non-synthetic origin, baseline mastery, `[1.0, 2160.0]`h horizon bounds, and explicit censoring accounting.
- `compute_validation_metrics()` / `evaluate_subgroup_performance()` — computes `ROC-AUC`, `Brier`, `LogLoss`, `ECE10`, `MCE10`, and stratified subgroup metrics.
- `compare_revision_policies()` / `evaluate_activation_gate()` — compares heuristic vs. candidate policy outcomes and enforces evidence-based activation gates.

---

## 5. Consent, Pseudonymization, Data Minimization & Retention

- **Consent:** Requires IRB/institutional approval (`ResearchApprovalRecord`), guardian consent, and minor assent (`docs/research/PILOT_CONSENT_AND_ASSENT_FORMS.md`) before any real learner observation is eligible.
- **Pseudonymization:** Deterministic one-way keyed hash (`sha256(f"{SOURCE_DATASET_ID}::{raw_user_id}")[:16]`); PII (`email`, `name`, raw user IDs) never enters research feature tables.
- **Minimization & Retention:** Store only point-in-time behavioral/temporal aggregates, anonymized topic/item IDs, and censoring status; synthetic fixtures are strictly excluded (`is_synthetic=True` → `unconsented_excluded`) and restricted to engineering tests.

---

## 6. Evidence-Based Acceptance Criteria for Future ML Activation

Future progression beyond `HEURISTIC_ONLY` requires **all** of the following via `evaluate_activation_gate()`:
1. **Data Sufficiency (`LEVEL 5`):** Minimum consented, non-synthetic, learner-disjoint + temporally held-out Std 11–12 delayed recall cohort (`>= 200` observed eligible episodes for initial shadow gate; full trial sample size determined by cluster-adjusted power analysis prior to `LEVEL 6`).
2. **Discrimination Improvement:** Candidate `ROC-AUC` strictly exceeds heuristic/historical-accuracy baseline on the untouched temporal + learner-disjoint holdout.
3. **Calibration Bound:** `ECE10 <= 0.03` after OOF Platt/calibrated post-processing.
4. **Subgroup Non-Degradation:** Every evaluated `subject` / `standard` subgroup maintains `ROC-AUC >= 0.60`.
5. **Intervention Value (`LEVEL 6`):** Controlled comparison (`compare_revision_policies`) demonstrates reduced delayed recall failure without increasing study-minute burden.

---

## 7. Scientific Distinction: Recall Failure vs. Latent Decay vs. Causal Effectiveness

- **Predicted Recall Failure (`P(Y_{t0+H} = 1 | F_{t0}, H)`):** Observable probability of an incorrect response on a delayed item at horizon `H`, confounded by item difficulty and observational return behavior.
- **Latent Knowledge Decay:** Unobservable cognitive memory-strength trajectory; cannot be directly equated to raw delayed error rates without controlling item difficulty and intervening practice.
- **Causal Revision Effectiveness:** Counterfactual effect of scheduling a revision (`do(revise)` vs. `do(no_revise)`) on subsequent `R4`/`R5` recall; cannot be inferred from observational logs alone and requires randomized or controlled prospective assignment (`LEVEL 6`).

---

## 8. Test Evidence & Protected Database Checksums

- **`.venv-research` pytest (`15 passed, 0 failed`, `1.91s`):**
  - `backend/tests/test_ml_ready01_prospective_validation.py` (`4` passed)
  - `backend/tests/test_ki04_governance_and_lineage.py` (`3` passed)
  - `backend/tests/test_ki05_temporal_modeling.py` (`4` passed)
  - `backend/tests/test_ki06_calibration_and_contracts.py` (`2` passed)
  - `backend/tests/test_ki09_acceptance_and_security.py` (`2` passed)
- **Core `.venv` pytest (`4 passed, 0 failed`, `0.22s`):**
  - `backend/tests/test_ml_ready01_prospective_validation.py` (`4` passed)
- **Ruff (`backend/app/domain/prediction/prospective_validation.py`, `backend/tests/test_ml_ready01_prospective_validation.py`):** `All checks passed!`.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`
