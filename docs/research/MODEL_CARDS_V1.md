# EduNavika Research Model Cards (v1.0.0)

**Governance Scope:** Offline Research & Gated Shadow Evaluation (`ENABLE_RESEARCH_ADAPTIVE_API=False`). None of these models are approved for student-facing production decisions.

---

## 1. `model_a_lightgbm_v1`

- **Intended Use:** Offline sequential next-attempt unsuccessful-response benchmark (`P(incorrect_t | history_<t)`).
- **Prohibited Use:** Student-facing forgetting forecasts, time-based revision scheduling, or Std 11–12 mastery claims.
- **Training Data:** ASSISTments 2009–2010 Skill-Builder (`train=183,006`, `val=42,469`, `test=39,939`; learner-disjoint).
- **Target Definition:** `target_incorrect = 1 - correct` on next sequential same-skill interaction (`prior_skill_attempts >= 2`, `prior_skill_correct >= 1`).
- **Feature Contract:** 13 behavioral/recency features (`MODEL_A_FEATURES`).
- **Architecture:** `LGBMClassifier` (`n_estimators=200`, `num_leaves=31`, `learning_rate=0.05`).
- **Evaluation Protocol:** Protocol B unseen-learner holdout (`618` learners, `0` overlap).
- **Verified Performance (`n=39,939`):** `ROC-AUC=0.6913`, `PR-AUC=0.5110`, `Brier=0.1859`, `LogLoss=0.5548`, `ECE10=0.0071`.
- **Selection Bias & Limitations:** Sequential order only (no wall-clock elapsed time); US middle-school math population; `+0.0004` AUC vs. RF is not statistically significant (`95% CI [-0.0013, 0.0018]`).
- **Provenance:** `data/research/models/ed_ml_02/model_a_lightgbm_protocol_b.joblib`, SHA-256 `4bf55b91bf4690209e905d5d0659eecebde3518be11acee11400281eae2ae66c`, Acceptance: **LEVEL 3**.

---

## 2. `model_b_lightgbm_v1`

- **Intended Use:** Offline delayed same-skill follow-up unsuccessful-response benchmark & secondary reference to XGBoost.
- **Prohibited Use:** Student-facing forgetting forecasts; representing different-item errors as definitive cognitive forgetting.
- **Training Data:** ASSISTments 2012–2013 (`train=279,331`, `val=57,338`, `test=63,656`; learner-disjoint via `sha256("assistments_2012_2013::" + user_id)[:16]`).
- **Target Definition:** `target_incorrect = 1 - correct` on delayed follow-up (`elapsed_hours >= 1.0`, `<= 2160.0`, `prior_skill_correct >= 1`).
- **Feature Contract:** 20 causal features (`MODEL_B_ALL_FEATURES`, schema `1.0.0`).
- **Architecture:** `LGBMClassifier` (`n_estimators=200`, `num_leaves=31`, `learning_rate=0.05`).
- **Verified Performance (`n=63,656`):** `ROC-AUC=0.6993`, `AP=0.4938`, `Brier=0.1881`, `LogLoss=0.5575`.
- **Selection Bias & Limitations:** Observational return bias (only returning learners observed); `98.1%` different-item follow-ups with unmodeled item difficulty; US middle-school math; unconstrained horizon curves can be non-monotonic.
- **Provenance:** `data/research/models/ed_ml_02/model_b_lightgbm_b2.joblib`, SHA-256 `760805a7efdbf027a0e204a8b8f9931c0d0fa970b656162520a4fe21448fd668`, Acceptance: **LEVEL 3** (learner-disjoint + single-cohort calendar holdout only; lacks independent future-cohort external validation).

---

## 3. `model_b_xgboost_v1`

- **Intended Use:** Offline temporal retention research champion & gated `ADMIN`/`REVIEWER` shadow simulation (`RESEARCH_SHADOW`).
- **Prohibited Use:** Student-facing production decisions; ad-hoc probability-to-days claims without survival calibration.
- **Training Data & Target:** Identical to `model_b_lightgbm_v1` (`ASSISTments 2012–2013`, `n=400,325` eligible delayed rows).
- **Feature Contract:** 20 causal features (`MODEL_B_ALL_FEATURES`, schema `1.0.0`).
- **Architecture:** `XGBClassifier` (`n_estimators=200`, `max_depth=6`, `learning_rate=0.05`).
- **Verified Performance (`n=63,656`):** `ROC-AUC=0.6998`, `AP=0.4951`, `Brier=0.1880`, `LogLoss=0.5570`; single-sample latency `0.174 ms` p50 (`6.68 ms` per 10k batch on Apple M5 `arm64`).
- **Selection Bias & Limitations:** Same observational selection bias, item-difficulty confounding, and population mismatch as `model_b_lightgbm_v1`.
- **Provenance:** `data/research/models/ed_ml_02/model_b_xgboost_b2.joblib`, SHA-256 `190c11674f21b383dec9f9d96f2ef54d2544e1bbb04ddec3d64eb0a53294368a`, Acceptance: **LEVEL 3** (learner-disjoint only; lacks independent future-cohort external validation).
