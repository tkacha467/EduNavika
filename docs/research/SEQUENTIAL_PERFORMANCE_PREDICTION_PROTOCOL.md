# Sequential Performance Prediction Protocol (Model A)

**Phase:** ED-ML-01  
**Dataset:** `data/research/raw/assistments_2009_2010_skill_builder_corrected_collapsed.csv`  
**SHA-256:** `162ef8d2d28bcbfea6591a282994062bd8d5eaa00636544292a0d268dca6e5da`

## 1. Objective Separation
Model A predicts **sequential unsuccessful-response probability** (`target_incorrect = 1 - correct`) conditional on prior learning evidence (`prior_acquisition_eligible == 1`).  
Because ASSISTments 2009–2010 lacks verified wall-clock timestamps and uses `order_id` solely as a monotone sequence index, **Model A must never be represented as a time-based knowledge-decay or forgetting predictor**.

## 2. Dataset Semantics & Atomicity
- Raw observations: `346,860`
- Unique `(user_id, order_id)` pairs: `346,860` (`0` multi-skill expanded pairs; each row is an atomic assessment attempt)
- Raw learners: `4,217` (`367` excluded for lacking prior acquisition, leaving `3,850` eligible learners and `265,414` eligible observations)
- Items: `26,688`, Skills: `150`
- Correct responses: `223,818`; Incorrect responses: `123,042`; Hint-bearing observations: `59,854`; Invalid response times flagged: `158`

## 3. Leakage-Safe Feature Allowlist (13 Pre-Cutoff Features)
Only strictly pre-cutoff historical aggregates are permitted:
1. `prior_skill_attempts`
2. `prior_skill_correct`
3. `prior_skill_incorrect`
4. `prior_skill_accuracy`
5. `prior_skill_accuracy_is_missing`
6. `prior_skill_ewma_accuracy`
7. `prior_skill_hint_count`
8. `prior_skill_hint_rate`
9. `prior_mean_response_time_ms`
10. `prior_rt_is_missing`
11. `steps_since_last_skill_practice` (interaction-step gap only, never wall-clock time)
12. `prior_global_attempts`
13. `prior_global_accuracy`

All current-attempt outcomes and post-cutoff fields (`correct`, `target_incorrect`, `ms_first_response`, `hint_count`, `attempt_count`, `bottom_hint`, `first_action`, `overlap_time`) are excluded. Imputation (`SimpleImputer(strategy="median")`) and scaling (`StandardScaler()`) are fit strictly on the training split inside `sklearn.pipeline.Pipeline`.

## 4. Partitioning Protocols
- **Protocol A (Temporal within-learner):** Train `184,370` (`prevalence_train = 0.3021`), Validation `39,803`, Test `41,241` (`prevalence_test = 0.3241`).
- **Protocol B (Unseen-learner grouped, primary generalization benchmark):** Train `183,006` (`prevalence_train = 0.3179`), Validation `42,469`, Test `39,939` (`prevalence_test = 0.2965`), with `0` learner overlap across splits.

## 5. Evaluation & Calibration Standards
- Hyperparameters (`C` for Logistic Regression; `max_depth` for Random Forest) and decision thresholds are tuned strictly on the validation split.
- Uncertainty is quantified via 100-sample learner-clustered bootstrap 95% confidence intervals on the test split.
- Probability calibration is evaluated via Brier score, Log Loss, reliability bin curves, and Platt sigmoid scaling fit on validation logits.
