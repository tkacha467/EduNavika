# Research Evaluation Protocol (`ED-CORE-02`)

## 1. Evaluation Splits
- **Protocol A (Chronological Within-Learner):** Earliest 70% of each learner's eligible sequence → train (`184,370`), next 15% → val (`39,803`), final 15% → test (`41,241`).
- **Protocol B (Learner-Grouped 70/15/15):** Disjoint learner hash partition (`train=183,006 / 2,676 learners`, `val=42,469 / 556 learners`, `test=39,939 / 618 learners`, **`learner_overlap=0`**).

## 2. Baseline & Candidate Comparison Sequence (Training Not Executed in ED-CORE-02)
1. Majority / prevalence baseline
2. Historical learner-skill accuracy baseline
3. EduNavika heuristic baseline (where compatible)
4. Logistic Regression (L2)
5. Random Forest
6. XGBoost / LightGBM

## 3. Metrics & Calibration
- **Discrimination:** Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC.
- **Calibration:** Brier score, Log loss, reliability curves.
- **Leakage Policy:** All scalers, imputers, and item-difficulty statistics must be fit on the training split only.
