# Prospective Learner Data Collection Protocol (`ED-CORE-02`)

## 1. Target Population & Scope
- **Eligible Participants:** Standard 11 and Standard 12 Science students (Physics, Chemistry, Mathematics, Biology; JEE Main, JEE Advanced, NEET UG). Standards 9–10 are excluded.

## 2. Ethics, Consent & Privacy
- Institutional/ethics review and informed consent (plus guardian consent & minor assent where applicable) required before collecting real learner data (`ResearchApprovalRecord` + `STRICT_RESEARCH`).
- Data minimization & pseudonymization via `research_pseudonyms` (`learner_research_id`); withdrawal deletes/excludes future exports cleanly.

## 3. Longitudinal Capture & Validation
- Capture UTC `LearningEvent` timestamps, server-graded `correctness`, `idempotency_key`, `response_time_ms`, and delayed $R_4$/$R_5$ probes (handling missed follow-ups as right-censored).
- Models trained on external datasets (e.g., ASSISTments) are **not** validated for EduNavika's Standard 11–12 population until prospectively evaluated on consented EduNavika cohorts.
