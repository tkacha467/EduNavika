# Model Calibration and Uncertainty Protocol (ED-ML-03)

## 1. Probability Calibration Evaluation (Model B Protocol B, `n=63,656`)
All calibrators were fit strictly on the Protocol B validation split (`n=57,338`) and evaluated on held-out unseen-learner Test (`n=63,656`):
- **XGBoost:** Native `ECE = 0.0042` (`intercept = 0.0233`, `slope = 1.0326`, `Brier = 0.1880`, `Log Loss = 0.5570`); Platt `ECE = 0.0038`; Isotonic `ECE = 0.0048` (`Brier = 0.1882`).
- **LightGBM:** Native `ECE = 0.0050` (`intercept = 0.0343`, `slope = 1.0486`, `Brier = 0.1881`, `Log Loss = 0.5575`); Platt `ECE = 0.0041`; Isotonic `ECE = 0.0044`.
- **Logistic Regression:** Native `ECE = 0.0129` (`intercept = 0.0305`, `slope = 1.0446`); Isotonic `ECE = 0.0027` (`Brier = 0.1900`).
- **Subgroup Calibration (LightGBM Native):** `dense_history_gt_10` (`ECE = 0.0035`, `slope = 1.0097`), `high_prior_acc_ge_0.6` (`ECE = 0.0051`), `long_delay_ge_24h` (`ECE = 0.0051`), `low_prior_acc_lt_0.6` (`ECE = 0.0084`), `sparse_history_le_3` (`ECE = 0.0116`), `short_delay_1_24h` (`ECE = 0.0164`).

## 2. Predictive Uncertainty & Conformal Coverage
- **5-Member Learner-Clustered Bootstrap LightGBM Ensemble:** Mean predictive `std = 0.0150` (`p95 = 0.0326`; sparse `<=3` `0.0150`, dense `>10` `0.0158`).
- **Split-Conformal Prediction (`alpha = 0.10`, nominal `90%` coverage):** Calibration quantile `q90 = 0.7138` on Val yielded **`0.9047` empirical coverage** on Test with average set size `1.4815`.
- **Important Distinction:** Population ROC-AUC CIs quantify benchmark uncertainty, whereas individual student uncertainty requires conformal/ensemble bounds and explicit `INSUFFICIENT_HISTORY` / `OUT_OF_DISTRIBUTION` abstention.
