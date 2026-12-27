# Personal Knowledge Decay Predictor — Research Readiness Audit & Experimental Plan

## 1. Current Implementation Audit (Heuristic vs. Model-Based)

| Capability | Implementation Location | Classification | Verification Status |
|---|---|---|---|
| Learning attempts & longitudinal events | `LearningEvent`, `TopicPerformance` | Implemented | Schema & persistence tested |
| Skill mastery tiering (`UNASSESSED`, `NOVICE`, `DEVELOPING`, `PROFICIENT`, `MASTERED`) | `KnowledgeModelService.calculate_topic_profile` (`knowledge_model.py`) | **Heuristic / Rule-Based** (attempt count & accuracy thresholds) | Unit-tested |
| Accuracy trend (`IMPROVING`, `DECLINING`, `STABLE`, `INSUFFICIENT_DATA`) | `KnowledgeModelService.calculate_topic_profile` | **Heuristic** (half-split delta `>=15%` over `>=4` events) | Unit-tested |
| Retention risk (`HIGH`, `MODERATE`, `LOW`) | `KnowledgeModelService.calculate_topic_profile` | **Heuristic** (`ForgettingSignal` + accuracy thresholds) | Unit-tested |
| Revision scheduling & next-step recommendations | `RecommendationEngineService` (`recommendation_engine.py`) | **Deterministic Rule Engine** | Unit-tested |
| Trained ML Knowledge Decay Predictor | None | **Missing / Research-Validation Pending** | Not implemented |

## 2. Training Data Availability
- `data/edunavika_runtime.db` currently contains **0** real longitudinal student interaction rows (`learning_events`, `topic_performances`, `forgetting_signals`).
- **No ML model may be trained on fabricated longitudinal student data.**

## 3. Experimental ML Research Plan (Post-Migration Phase)
1. **Research Objective:** Predict the probability $P(\text{retention\_drop} \mid \text{student}, \text{topic}, \Delta t)$ or next-attempt correctness after a time gap $\Delta t$ to schedule spaced-repetition revisions.
2. **Observation Unit:** `(student_id, topic_id, attempt_index)` longitudinal interaction episode with a subsequent observed retention probe after $\Delta t > 0$.
3. **Target Variable & Validity:** Binary next-attempt correctness (`correctness in {0, 1}`) or verified retention-drop indicator (`accuracy_drop >= threshold` across spaced probes). Exclude synthetic/test accounts and unverified-key questions.
4. **Input & Engineered Temporal Features:**
   - Raw: response time (`average_response_time`), hint usage (`hint_usage_count`), question difficulty tier, cognitive level, topic/chapter/subject.
   - Engineered temporal: elapsed time since last attempt ($\Delta t_{\text{last}}$), elapsed time since last success ($\Delta t_{\text{succ}}$), exponentially weighted moving accuracy, rolling attempt count, streak length, inter-session spacing variance.
5. **Data Leakage Risks & Mitigation:**
   - *Temporal leakage:* Strictly use **chronological / forward-chaining validation splits** (never random row splits across a student's timeline).
   - *Student/topic leakage:* Group-aware or time-cutoff splits; compute normalization statistics on training folds only.
6. **Baseline & Candidate Models:**
   - Baselines: Logistic Regression (L2-regularized) and Random Forest.
   - Gradient-boosted baselines: XGBoost and LightGBM.
7. **Evaluation & Calibration Metrics:**
   - Discrimination: **ROC-AUC**, **PR-AUC**.
   - Probability calibration: **Brier Score**, Expected Calibration Error (ECE), reliability diagrams (critical before thresholded revision triggers).
   - Explainability: SHAP / permutation importance aligned with pedagogical features.
   - Downstream impact: Revision-scheduling simulation / A/B uplift on delayed retention probes.
