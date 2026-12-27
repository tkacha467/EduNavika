# Longitudinal Feature Specification (`ED-CORE-01`)

Implemented in `backend/app/domain/prediction/longitudinal_contracts.py` (`FEATURE_SPEC_VERSION = "1.0.0"`, `39` strict pre-$t_0$ features in `MODEL_FEATURE_COLUMNS`) and `backend/app/domain/prediction/longitudinal_pipeline.py`.

## Feature Groups (All Computed Strictly at $t \le t_0 = \text{R3.submitted\_at}$)

| Group | Features | Missing-Value Behavior | Leakage Risk & Control |
|---|---|---|---|
| Pre-$t_0$ Assessments | `r1_diagnostic_accuracy`, `r1_diagnostic_is_missing`, `r3_immediate_accuracy` | Explicit `_is_missing` indicator | Strictly $\le t_0$ |
| Historical Attempts & Accuracy | `prior_topic_attempts_count`, `prior_topic_exposures_count`, `prior_topic_practice_count`, `prior_topic_revision_count`, `prior_topic_accuracy`, `prior_ewma_topic_accuracy`, `prior_topic_accuracy_trend`, `prior_global_attempts_count`, `prior_global_accuracy` (+ `_is_missing` flags) | Explicit `_is_missing` flags; `0` counts | Excludes target $R_4$/$R_5$ and all events $> t_0$ |
| Hints | `prior_topic_hint_count`, `prior_topic_hint_rate` | `0` / `0.0` when unattempted | Strictly $\le t_0$ |
| Response Latency | `mean_response_time_ms`, `median_response_time_ms`, `std_response_time_ms`, `latency_is_missing`, `latency_winsorized_count` | `latency_is_missing = 1` | Client-timed; winsorized in train fold |
| Temporal Spacing | `delta_t_last_practice_days`, `delta_t_last_success_days`, `mean_practice_gap_days`, `practice_consistency_cv`, `r2_active_practice_duration_seconds` (+ `_is_missing`) | Explicit `_is_missing` flags | Non-negative UTC deltas $\le t_0$ |
| Item Exposure & Difficulty | `r1_max_prior_exposure`, `r3_max_prior_exposure`, `r3_difficulty_{easy,medium,hard}_frac` | `0` / `0.0` | Known at $t_0$ |
| Scheduled Horizon | `scheduled_r4_target_delay_hours`, `scheduled_r4_min_delay_hours`, `scheduled_r4_max_delay_hours` | Protocol default | Scheduled horizon only (NOT realized $R_4$ delay) |
