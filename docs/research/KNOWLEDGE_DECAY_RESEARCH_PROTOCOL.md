# Knowledge Decay Research Protocol (`ED-CORE-01`)

## 1. Primary Research Question
Can historical learner–topic interactions up to prediction cutoff $t_0 = \text{R3.submitted\_at}$ predict the probability of an incorrect response during a future delayed assessment ($R_4$, $R_5$) following evidence of prior successful learning?

## 2. Conceptual Distinctions
- **Observed incorrect response:** Binary or continuous outcome on a future delayed assessment item ($R_4$ / $R_5$).
- **Latent forgetting vs. confounders:** An incorrect response at $R_4$ does not automatically prove forgetting; it may reflect initial misunderstanding (excluded via `prior_acquisition_eligible`), guessing, item difficulty, inattention, or measurement noise.
- **Unobserved / Censored outcomes:** Learners without a completed $R_4$ assessment have `r4_outcome_available = False` (censored), never imputed as retained or forgotten.

## 3. Baseline & Candidate Modeling Sequence (Post-Data-Collection)
1. Existing heuristic baseline (`KnowledgeModelService`, `RetentionRiskLevel`)
2. Simple historical accuracy baseline
3. Logistic Regression (L2-regularized)
4. Random Forest
5. XGBoost / LightGBM
6. Sequence models (only after sufficient longitudinal observations exist)

## 4. Evaluation & Validation Design
- **Splits:** Chronological validation + learner-grouped (`GroupKFold` by anonymized `learner_research_id`) + unseen-learner and known-learner-future evaluations.
- **Metrics:** Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC, Brier Score, Log Loss, calibration curves, training/inference latency, SHAP explainability.
- **Current Data Status:** `0` real longitudinal observations in `data/edunavika_runtime.db` → **`DATA_COLLECTION_REQUIRED`** (`ML_TRAINING_READINESS: BLOCKED`).
