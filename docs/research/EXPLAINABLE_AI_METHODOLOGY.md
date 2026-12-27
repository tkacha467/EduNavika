# Explainable AI Methodology (ED-ML-03)

## 1. Exact Native TreeSHAP (2,000 Protocol B Test Samples)
Both LightGBM (`pred_contrib=True`) and XGBoost (`pred_contribs=True`) compute exact C++ TreeSHAP logit contributions without external `shap` package dependencies:
- **Top Mean `|SHAP|` (LightGBM):** `prior_skill_accuracy` (`0.2690`), `prior_global_accuracy` (`0.2007`), `prior_mean_response_time_ms` (`0.1485`), `prior_skill_ewma_accuracy` (`0.0707`), `prior_mean_gap_hours` (`0.0594`), `prior_skill_consecutive_correct` (`0.0583`), `prior_skill_hint_rate` (`0.0554`), `prior_gap_std_hours` (`0.0401`), `elapsed_hours_since_last_skill_correct` (`0.0369`).
- **Top Mean `|SHAP|` (XGBoost):** `prior_skill_accuracy` (`0.2465`), `prior_global_accuracy` (`0.2153`), `prior_mean_response_time_ms` (`0.1544`), `prior_skill_ewma_accuracy` (`0.1091`), `prior_mean_gap_hours` (`0.0568`).

## 2. Scientific Limitations of Explanations
- TreeSHAP values reflect **predictive feature attributions** on correlated observational features, **not causal effects**.
- Because `prior_skill_accuracy`, `prior_skill_ewma_accuracy`, and `prior_global_accuracy` are strongly correlated, individual attributions split credit across correlated mastery proxies.
