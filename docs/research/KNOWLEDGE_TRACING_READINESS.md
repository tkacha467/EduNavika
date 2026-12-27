# Knowledge Tracing Readiness & Prospective Validation Protocol (ED-ML-03)

## 1. Comparison Readiness (BKT, PFA, DKT/LSTM, Transformer/Time-Aware KT)
- **Fair Comparison Conditions:** Any future sequence model (BKT, PFA, DKT/LSTM, or time-aware Transformer KT) must evaluate on the **identical Protocol B unseen-learner splits** (`0` overlap), enforce strict causal `end_time <= current_start_time` ordering, exclude target correctness from current-step inputs, and beat the **ED-ML-03 tabular GBDT benchmarks** (`Model A LightGBM ROC-AUC = 0.6913`; `Model B XGBoost ROC-AUC = 0.6998`).
- **Recommendation:** Deep sequence models are **not justified yet** on EduNavika's current zero-observation runtime state; prioritize prospective EduNavika Std 11–12 data collection first, then benchmark PFA/BKT before deep KT. No deep model training was executed in ED-ML-03.

## 2. Prospective EduNavika Learner Validation & Ethics Protocol
- **Population & Scope:** Standard 11–12 Science students (Physics, Chemistry, Mathematics, Biology; JEE Main/Advanced, NEET UG). Standards 9–10 excluded.
- **Consent, Ethics & Privacy:** Institutional ethics approval, informed consent/assent, data minimization, SHA-256 pseudonymization, explicit withdrawal/deletion policy, and missing follow-up handling (never treat missing follow-up as retained or forgotten).
- **Evaluation Design:** Randomized or controlled comparison of model-guided revision intervals vs standard spaced/heuristic scheduling on delayed assessment accuracy (`>= 24h` and `>= 7d` follow-ups).
