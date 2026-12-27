# Revision Horizon Feasibility Analysis (ED-ML-02)

Sweeping hypothetical horizons $t \in [1\text{h}, 720\text{h}]$ while holding historical context fixed for three representative learner profiles (`low_mastery_acc_0.33`, `medium_mastery_acc_0.67`, `high_mastery_acc_0.90`):

- **Logistic Regression (B2):** Produces strictly monotonic risk increases across all three profiles (`low`: `0.5165` at 1h to `0.6146` at 720h; `medium`: `0.2379` to `0.3180`; `high`: `0.1104` to `0.1564`).
- **LightGBM (B2):** Tracks the overall upward risk trend (`low`: `0.4761` to `0.5248`; `medium`: `0.2970` to `0.3192`; `high`: `0.1345` to `0.1460`) but exhibits minor local non-monotonic dips (e.g., `0.1345` at 12h vs `0.1231` at 24h for high mastery) due to unconstrained tree splits.
- **Feasibility Verdict:** Experimental threshold rules are **feasible for offline research**, but **not ready for live deployment** (`RESEARCH_PENDING`) because: (1) low-mastery learners already exceed `0.47` risk at 1h (requiring immediate remediation rather than spacing), (2) observational selection confounding exists in long gaps, and (3) EduNavika Std 11–12 domain data is not yet collected.
