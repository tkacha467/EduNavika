# KI-06 Calibration, Explainability, and Uncertainty Report

**Date:** 2026-12-30  
**Branch:** `feat/knowledge-intelligence-validation`  
**Scope:** KI-01..KI-05 checkpoint commits, causal feature availability audit, observational confounding stratification, 5-fold learner-grouped OOF calibration, TreeSHAP & permutation explainability, 200-profile horizon behavior, and research contract extensions (`KI-06`)  
**Final Verdict:** **VERIFIED — TARGET POPULATION VALIDATION REQUIRED**

---

## 1. KI-01 through KI-05 Checkpoint Commit Hashes

Four scoped local checkpoint commits created on `feat/knowledge-intelligence-validation` (no push, no merge, `DATA-SYNC-01` and `data/research/` artifacts excluded):

1. `ae691da` — `fix(ki): guard nullable revision_count and add KI-01 behavioral tests`
2. `371aaa8` — `docs(research): isolate .venv-research and document KI-01 to KI-03`
3. `801ef7b` — `docs(governance): add model cards, lineage tests, and KI-04 report`
4. `3329110` — `feat(research): add horizon research contract and KI-05 temporal modeling report`

---

## 2. Complete Causal Feature Availability Register (`MODEL_B_ALL_FEATURES`, 20 Features)

| Feature Group | Features | Assessment-Time (`t0 = t_assess - ε`) | Prospective (`t0 = last_completed_at`) |
| :--- | :--- | :--- | :--- |
| **Skill History (9)** | `prior_skill_attempts`, `prior_skill_correct`, `prior_skill_incorrect`, `prior_skill_accuracy`, `prior_skill_ewma_accuracy`, `prior_skill_consecutive_correct`, `prior_skill_hint_rate`, `prior_mean_response_time_ms`, `prior_rt_is_missing` | Observable (`<= t0`) | Observable (`<= t0`) |
| **Global & Gap Stats (4)** | `prior_global_attempts`, `prior_global_accuracy`, `prior_mean_gap_hours`, `prior_gap_std_hours` | Observable (`<= t0`) | Observable (`<= t0`) |
| **Frequency (1)** | `prior_skill_practice_frequency_per_day` | Observable (`<= t0`) | Parameterized by `H` under no-practice assumption |
| **Horizon / Elapsed (4)** | `elapsed_hours_since_last_skill`, `log1p_elapsed_hours_since_last_skill`, `elapsed_hours_since_last_skill_correct`, `log1p_elapsed_hours_since_last_skill_correct` | Observed realized gap | Proposed horizon `H` (`[1, 2160]`h) |
| **Post-`t0` Context (2)** | `intervening_other_attempts`, `is_same_item_as_last_skill` | Observable right before `t_assess` | **NOT observable at `t0`** |

---

## 3. Prospective vs. Retrospective Prediction Contract

- **Assessment-Time (`ASSESSMENT_TIME`, 20 features):** Valid when `t0` is immediately before a known upcoming assessment (`ROC-AUC=0.6953`, `Brier=0.1860` on `val`).
- **Prospective Horizon (`PROSPECTIVE_HORIZON`, 18 features):** Excludes `intervening_other_attempts` and `is_same_item_as_last_skill`. Fitted separately (`xgb_prospective_18_ki06` in `data/research/experiments/ki06_v1/`): `ROC-AUC=0.6937`, `Brier=0.1864` on `val` (`-0.0016` AUC difference).

---

## 4. Leakage Findings & Corrections

- No future-outcome leakage found in `PointInTimeFeatureExtractor` or `temporal_retention_adapter.py` (causal min-heap enforces `prior_end <= current_start`).
- Corrected prospective contract enforcement in `horizon_research_contract.py` (`v1.1.0`): `PROSPECTIVE_HORIZON` now **explicitly rejects** `intervening_other_attempts` and `is_same_item_as_last_skill` (`INVALID_FEATURES`).

---

## 5. Observational Confounding Assessment (`dev = train + val`, `n = 336,669`)

Stratifying by `prior_skill_accuracy` reveals Simpson's paradox in the unstratified aggregate:
- **`low (<0.6)`:** `1h–24h` `0.4310` (`n=13,104`) -> `1–7d` `0.4634` (`n=28,055`) -> `7–30d` `0.4855` (`n=33,126`) -> `30d+` `0.4364` (`n=16,479`, `mean_intervening=74.0`).
- **`mid (0.6–0.8)`:** `1h–24h` `0.2922` -> `1–7d` `0.2992` -> `7–30d` `0.3001` -> `30d+` `0.3127` (`mean_intervening=90.8`).
- **`high (>=0.8)`:** `1h–24h` `0.2028` -> `1–7d` `0.1865` -> `7–30d` `0.1846` -> `30d+` `0.2079` (`mean_intervening=90.9`).

Even within accuracy strata, `mean_intervening` grows from `~10–13` (`<24h`) to `~74–91` (`30d+`), confirming observational confounding that precludes causal forgetting claims.

---

## 6. Calibration Protocol & 7. Actual Calibration Results (`val` 5-Fold Learner-Grouped OOF, `n = 57,338`)

| Variant | Brier | LogLoss | ECE10 | MCE10 | Intercept | Slope |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Uncalibrated `xgb_ki05` | `0.1860` | `0.5530` | `0.0108` | `0.0611` | `+0.0256` | `1.0201` |
| **Sigmoid (Platt) OOF** | `0.1861` | `0.5530` | **`0.0089`** | **`0.0316`** | **`-0.0011`** | **`0.9990`** |
| Isotonic OOF | `0.1862` | `0.5540` | `0.0247` | `0.1679` | `-0.0207` | `0.9742` |

Platt (Sigmoid) scaling improves `ECE10` (`0.0108 -> 0.0089`) and `MCE10` (`0.0611 -> 0.0316`), whereas Isotonic overfits OOF bins (`MCE10=0.1679`).

---

## 8. Model Explanation Results (`val` & 6 Representative Profiles)

- **Nonlinear LogReg Top Standardized Coefs:** `prior_global_accuracy` (`-0.3022`), `elapsed_hours_since_last_skill` (`-0.2057`), `elapsed_hours_since_last_skill_correct` (`+0.1664`), `prior_skill_accuracy` (`-0.1589`), `acc_x_log1p_elapsed` (`-0.1544`).
- **XGBoost Permutation Importance (`val`, `n=15,000`, 3 repeats):** `prior_global_accuracy` (`+0.0435` AUC drop), `prior_skill_accuracy` (`+0.0318`), `prior_mean_response_time_ms` (`+0.0156`), `prior_global_attempts` (`+0.0036`).
- **TreeSHAP (`pred_contribs=True`) on 6 Representative Profiles:**
  - `minimal_history_2att`: `prob=0.2492` (`prior_skill_accuracy +0.3041`)
  - `high_mastery`: `prob=0.1442` (`prior_skill_accuracy -0.3965`, `prior_mean_response_time_ms -0.3171`)
  - `low_mastery`: `prob=0.4059` (`prior_skill_accuracy +0.6954`)
  - `long_interval_30d`: `prob=0.1953` (`prior_mean_response_time_ms -0.3090`, `prior_skill_accuracy -0.2693`)
  - `frequent_hints`: `prob=0.2227` (`prior_skill_hint_rate +0.1455`)
  - `declining_recent`: `prob=0.2983` (`prior_skill_accuracy +0.2296`)

---

## 9. Horizon Behavior Analysis (`N = 200` `val` Profiles, `[1..720]`h)

- **`xgb_ki05`:** `18.5%` monotonic, **`81.5%` non-monotonic**, max downward drop = `0.0814`.
- **`logreg_nonlinear_ki05`:** `72.0%` monotonic, `28.0%` non-monotonic, max downward drop = `0.0024`.

---

## 10. Individual Uncertainty Limitations & 11. Abstention Policy

- Learner-clustered bootstrap CIs quantify **population-level metric uncertainty**, **not** individual student prediction intervals.
- Implemented explicit abstention states in `horizon_research_contract.py` (`v1.1.0`): `INSUFFICIENT_HISTORY`, `UNSUPPORTED_HORIZON`, `INVALID_FEATURES`, `MODEL_UNAVAILABLE`, `UNSUPPORTED_FEATURE_DISTRIBUTION`, `TARGET_POPULATION_NOT_VALIDATED`.

---

## 12. Decision Threshold Assessment (`val` OOF)

- At `t=0.50`: `rec=0.1791`, `fnr=0.8209`, `workload=0.0891` (uncalibrated) vs. `rec=0.1885`, `fnr=0.8115` (isotonic OOF).
- At `t=0.30`: `rec=0.6276`, `prec=0.4296`, `workload=0.4269`.
- Threshold `0.30` is **not** auto-approved; outcome probabilities remain separate from `RevisionPriority` and intervention decisions until cost/outcome evidence exists.

---

## 13. Research Prediction Contract Changes

Extended `backend/app/domain/prediction/horizon_research_contract.py` (`v1.1.0`) with `PredictionContractType`, `calibration_method`, `calibration_version`, `feature_contract_version`, `data_support_status`, `explanation_available`, `research_only`, and prospective post-`t0` feature rejection.

---

## 14. Actual Regression Results

- `.venv-research/bin/pytest backend/tests/test_ki06_calibration_and_contracts.py backend/tests/test_ki05_temporal_modeling.py backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py backend/tests/test_ed_adapt_01_engine_and_api.py backend/tests/test_ed_ml_02_temporal_retention.py -v`: **35 passed, 0 failed, 0 skipped**.
- `.venv/bin/pytest -m "not local_corpus and not local_database and not local_model" backend/tests/test_ki06_calibration_and_contracts.py backend/tests/test_ki05_temporal_modeling.py backend/tests/test_ki04_governance_and_lineage.py backend/tests/test_ki01_knowledge_intelligence_validation.py -v`: **21 passed, 0 failed**.
- `.venv/bin/pip check`: `No broken requirements found.`

---

## 15. Protected Database Verification

All four protected database SHA-256 checksums verified unchanged:
- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 16. Recommended KI-07 Revision Optimization Stage

1. **P0 — Longitudinal Telemetry & Pilot Readiness:** Wire `LongitudinalCycle` (`R1`–`R5`) -> `MODEL_FEATURE_COLUMNS` export on synthetic/disposable DBs and prepare `ED-PILOT-02` institutional sign-off.
2. **P1 — Monotonic Survival / Hazard Calibration:** Evaluate monotonic discrete-time survival baselines on scheduled `R4`/`R5` intervals once consented Std 11–12 data is collected.
3. **P2 — Prospective Revision Policy Shadow Evaluation:** Compare heuristic spaced repetition vs. calibrated prospective risk in `RESEARCH_SHADOW` mode on pilot cohorts.
