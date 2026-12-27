# Revision Policy Comparison (ED-ADAPT-01)

Implemented in `backend/app/domain/prediction/adaptive_revision_engine.py`:
1. **`edunavika_heuristic_scheduler`:** Due-date urgency (`heuristic_due_at <= cutoff`), mastery tier (`UNASSESSED < NOVICE < DEVELOPING < PROFICIENT < MASTERED`), and exam relevance.
2. **`fixed_interval_72h_baseline`:** Prioritizes topics with `>= 72h` since last practice.
3. **`historical_performance_priority`:** Orders by lowest historical accuracy, breaking ties by highest recent incorrect count.
4. **`experimental_ml_risk_threshold`:** Orders by `AVAILABLE_RESEARCH_ONLY` eligibility, earliest experimental threshold crossing (`hours`), and highest current risk estimate.

**Offline Evaluation (`n=1,000` Protocol B test sample):** `93.8%` applicability (`6.2%` abstention). At `threshold=0.35`, `38.27%` crossed within `720h`, `25.16%` were already high risk (`observed incorrect = 0.4195` vs `0.2436` when not high), and `92.0%` of unconstrained XGBoost curves exhibited at least one minor local non-monotonic step (`1.649 ms/decision`). **500-Replicate Bootstrap (`n=63,656`):** `XGBoost - LightGBM` `ΔROC-AUC = +0.0005` (`95% CI [-0.0001, 0.0011]`); `XGBoost - LR` `ΔROC-AUC = +0.0088` (`95% CI [0.0070, 0.0106]`).
