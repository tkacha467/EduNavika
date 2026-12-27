# Memory Baseline Methodology (ED-ML-02)

Four constrained cognitive/statistical baselines were fit strictly on the Protocol B training split (`n=279,331`) and evaluated on the unseen-learner test split (`n=63,656`, prevalence `0.3006`):

1. **Historical Accuracy Baseline:** $p_{\text{inc}} = 1 - \text{prior\_skill\_accuracy}$ (`ROC-AUC = 0.6538`, `AP = 0.4452`, `Brier = 0.2095`, `Log Loss = 1.0763`).
2. **Exponential Retention:** $R(t) = p_0 \exp(-\lambda t)$, $p_0 = \text{clip}(\text{prior\_skill\_accuracy}, 0.05, 0.98)$. Fitted $\hat{\lambda} = 0.000131\text{ hr}^{-1}$ (`ROC-AUC = 0.6515`, `AP = 0.4452`, `Brier = 0.2059`, `Log Loss = 0.6184`).
3. **Half-Life Retention:** $R(t) = p_0 2^{-t / h}$. Fitted $\hat{h} = 5246.89\text{ hr}$ (`ROC-AUC = 0.6515`, `AP = 0.4450`, `Brier = 0.2059`, `Log Loss = 0.6184`).
4. **Power-Law Retention:** $R(t) = p_0 (1 + \alpha t)^{-\beta}$. Fitted $\hat{\alpha} = 0.270721$, $\hat{\beta} = 0.026874$ (`ROC-AUC = 0.6549`, `AP = 0.4529`, `Brier = 0.2032`, `Log Loss = 0.5981`).

**Key Finding:** Power-law retention best captures the decelerating empirical hazard across multi-week intervals and cuts log loss from `1.0763` (unregularized historical accuracy) to `0.5981`, though multi-feature tabular models (`XGBoost ROC-AUC = 0.6998`) substantially outperform single-parameter decay curves.
