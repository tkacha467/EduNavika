# Adaptive Revision Decision Protocol (ED-ADAPT-01)

1. **Prediction Mode Separation:**
   - `HEURISTIC_ONLY` (production default): Uses `KnowledgeModelService` / `RecommendationEngineService` without ML inference.
   - `RESEARCH_SHADOW`: Evaluates Model B risk horizons in isolation while returning the heuristic action.
   - `RESEARCH_SIMULATION`: Evaluates experimental risk-threshold crossing and policy ranking on research/isolated fixtures.
   - `MODEL_UNAVAILABLE`: Explicit fallback to heuristic scheduling.
2. **Consistent Risk Horizon Generation:** Horizons `[1, 6, 24, 72, 168, 336, 720]` hours (bounded by `[1.0, 2160.0]`) update `elapsed_hours_since_last_skill`, `log1p_elapsed_hours_since_last_skill`, `elapsed_hours_since_last_skill_correct`, `log1p_elapsed_hours_since_last_skill_correct`, and `prior_skill_practice_frequency_per_day` jointly under an explicit **no-intervening-practice** assumption.
3. **Abstention & Edge Cases:** Enforces `INSUFFICIENT_HISTORY` (`attempts < 2` or `correct < 1`), `UNSUPPORTED_FEATURES` (missing causal timestamps/globals or cutoff violations), `HORIZON_UNSUPPORTED`, and `OUT_OF_DISTRIBUTION`, and preserves non-monotonic GBDT curves without artificial smoothing.
