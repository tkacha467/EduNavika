# Target Definition and Data Leakage Policy (`ED-CORE-01`)

## 1. Observation Unit & Grouping
- **Observation Unit:** `(learner_research_id, topic_id, cycle_id)` longitudinal 5-round cycle ($R_1 \rightarrow R_2 \rightarrow R_3 \rightarrow R_4 \rightarrow R_5$).
- **Grouping Keys:** `learner_research_id` (pseudonymized) and `topic_id`.

## 2. Prediction Cutoff & Target
- **Prediction Timestamp ($t_0$):** `R3.submitted_at` (UTC).
- **Target Outcome:** `r4_delayed_recall_failure` (and `r4_continuous_score`, `r4_score_delta_from_r3`, `r5_consolidation_failure`), gated by `prior_acquisition_eligible` and `r4_observation_validity`.
- **Censoring:** Missing $R_4$ follow-up is marked `r4_outcome_available = False` and excluded from supervised training rather than treated as retained or forgotten.

## 3. Mandatory Leakage Controls (Verified by `test_phase_f_longitudinal_dataset.py`)
1. No event with `timestamp > t0` enters any feature in `MODEL_FEATURE_COLUMNS`.
2. Realized future delay (`actual_r4_elapsed_delay_hours`) and post-$t_0$ intervening practice/revision counts are stored in `LongitudinalResearchMetadata` only and excluded from `MODEL_FEATURE_COLUMNS`.
3. Heuristic `ForgettingSignal` and live `TopicPerformance` aggregates are excluded from `MODEL_FEATURE_COLUMNS`.
4. `LongitudinalPartitionValidator` enforces `GroupKFold` by learner and chronological validation; `TrainOnlyPreprocessor` fits scalers/imputers on training folds only.
