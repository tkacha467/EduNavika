# Temporal Retention Modeling Protocol (Model B)

**Phase:** ED-ML-02  
**Dataset:** `data/research/raw/assistments_2012_2013_with_predictions.zip` (`2012-2013-data-with-predictions-4-final.csv`)  
**SHA-256:** `7bb18f932f97e63c2eb34bb869c44cd4f46f4adec4d7fe02298578dbba572445`  
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0) via Figshare DOI `10.6084/m9.figshare.25310431`.

## 1. Raw Audit & Timestamp Semantics
- **Raw rows:** `6,123,270` (`46,674` learners, `6,123,270` unique `problem_log_id`, `0` multi-skill expansions)
- **Timestamps:** `0` missing/invalid `start_time` or `end_time`; `727` negative-duration rows excluded; `0` timezone offsets observed (naive timestamps, not assumed UTC). Date range: `2012-09-01T00:00:06` to `2013-10-09T20:00:02.411000`.
- **Overlapping events:** `279,263` overlapping learner events and `155` simultaneous starts handled via a strict causal min-heap keyed on `end_time` (`prior_end_time <= current_start_time`).

## 2. Target & Deployment Task Separation
- **Primary Target:** `target_incorrect = 1 - correct` on delayed same-skill follow-up (`elapsed_hours_since_last_skill >= 1.0`, `prior_skill_correct >= 1`, valid `end_time >= start_time`): **`400,325` rows** (`119,220` incorrect, prevalence `0.2978`).
- **Task B1 (Assessment-time):** Predict unsuccessful response immediately before a known subsequent assessment using observed elapsed time and causal history (evaluated on Protocol B & global calendar holdout).
- **Task B2 (Prospective horizon):** `RESEARCH_PENDING` for live deployment; observational selection confounding requires prospective intervention validation before live scheduling.

## 3. Feature Contract (20 Allowlisted Features, Schema `1.0.0`)
- **B0 Behavior (14):** `prior_skill_attempts`, `prior_skill_correct`, `prior_skill_incorrect`, `prior_skill_accuracy`, `prior_skill_ewma_accuracy`, `prior_skill_consecutive_correct`, `prior_skill_hint_rate`, `prior_mean_response_time_ms`, `prior_rt_is_missing`, `prior_global_attempts`, `prior_global_accuracy`, `intervening_other_attempts`, `is_same_item_as_last_skill`, `prior_skill_practice_frequency_per_day`.
- **B1 Elapsed-Time (6):** `elapsed_hours_since_last_skill`, `log1p_elapsed_hours_since_last_skill`, `elapsed_hours_since_last_skill_correct`, `log1p_elapsed_hours_since_last_skill_correct`, `prior_mean_gap_hours`, `prior_gap_std_hours`.
- **Explicitly Excluded:** All `Average_confidence(...)` affect columns, target outcomes, `overlap_time`, `actions`, `bottom_hint`, `attempt_count`, `hint_count`, `ms_first_response`, and raw `user_id`.
