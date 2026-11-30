# Research Specification: Five-Round Longitudinal Assessment & Forgetting Prediction

## 1. Operational Heuristics vs. Research Target
- **Implemented Today:** `KnowledgeModelService` (4-tier accuracy/attempt rules), `LongitudinalDecayDetector` (`gap_days >= 7.0`, baseline `>= 70%`, post-delay `<= 60%`, latency spike `>= 2.0x`), `EvidenceStrengthEvaluator` (7-factor `0–10` score), `SpacedRepetitionScheduler` (`[1, 3, 7, 14, 30]`-day baseline), and `PointInTimeFeatureExtractor` (`timestamp <= cutoff_utc`, `ewma_alpha = 0.3`).
- **Research Boundary:** Heuristic `ForgettingSignal` records are operational triage indicators, **not** calibrated forgetting probabilities or validated ground-truth ML labels.

## 2. Planned Five-Round Longitudinal Protocol
1. **Round 1 — Diagnostic Baseline (`MCQ_ATTEMPT`, `t0`)**
2. **Round 2 — Guided Practice (`PRACTICE`, `t0 + hours`)**
3. **Round 3 — Immediate Assessment (`PRACTICE / LEARN`, `~1 day`)**
4. **Round 4 — Delayed Recall (`REVISION`, `Delta t >= 7 days`)**
5. **Round 5 — Consolidation Assessment (`REVIEW / REVISION`, `Delta t >= 21 days`)**

## 3. Planned Supervised ML Pipeline
- **Dataset:** Generated strictly via `CausalDatasetGenerator` + `TargetValidityAuditor` (`Delta t >= 24h` / `>= 7d` separation to avoid immediate working-memory leakage).
- **Models & Validation:** Logistic Regression baseline, Random Forest, XGBoost, LightGBM, and sequence KT evaluated via student-grouped `GroupKFold` and temporal splits on ROC-AUC, PR-AUC, F1, and Brier calibration score.
