# EduNavika — PR-05.3 Five-Round Retention Study Protocol Specification

**Protocol Status:** Specification Ready (`NOT_ACTIVATED`)  
**Target Population:** Consented GSEB Standard 11–12 Science learners (PCMB)  
**Cutoff Timestamp:** `t0 = R3.submitted_at` (server-controlled UTC)

---

## 1. Measurement Sequence

| Round | Purpose | Item & Timing Rule | Key Recorded Evidence |
| :--- | :--- | :--- | :--- |
| **R1** | Baseline diagnostic | Independent items prior to controlled practice | Accuracy, response latency, missingness |
| **R2** | Guided practice exposure | Controlled practice with optional hints | Attempts, `hint_used`, `hint_telemetry_available`, active duration |
| **R3** | Immediate post-learning assessment (`t0`) | Independent acquisition items immediately after R2 | `r3_immediate_accuracy`, cutoff timestamp `t0` |
| **R4** | Delayed retention assessment | Disjoint follow-up items inside scheduled delay window (`[min, max]` known at `t0`) | `r4_delayed_recall_failure`, `r4_continuous_score`, `r4_observation_validity` |
| **R5** | Optional consolidation reassessment | Disjoint items after optional tracked revision | `r5_consolidation_failure`, intervening revision exposure |

## 2. Observation Unit & Outcome Definition
- **Unit:** `(pseudonym_id, topic_id, cycle_id)` anchored at `t0 = R3.submitted_at`.
- **Primary Target:** `r4_delayed_recall_failure` (`1` = recall failure, `0` = retained) **conditioned on prior acquisition at R3**.
- **Secondary Targets:** `r4_continuous_score`, `r4_score_delta_from_r3`, `r5_consolidation_failure`.

## 3. Scoring, Missing Data & Confounder Handling
- **Scoring:** Server-side evaluation only; client-supplied correctness or scores are ignored.
- **Missing Outcomes:** Expired/unattempted R4 rounds are labeled `CENSORED_MISSING` (never imputed as failure or success).
- **Confounders:**
  - *Initial non-mastery:* tracked via `prior_acquisition_eligible` so unacquired skills do not contaminate forgetting estimates.
  - *Guessing:* mitigated by multi-item rounds and distractor quality review; latency captured for sensitivity analysis.
  - *Inconsistent exposure:* any intervening `PRACTICE`/`REVISION` between R3 and R4 is logged in `meta_intervening_*` only (never leaked into `t0` features).
