# Examination Scoring and Analytics Standard (`ED-EXAM-01`)

1. **Server-Authoritative Scoring (`CompetitiveScoringEngine` + `MarkingPolicy`):**
   - Clients never submit scores or marking rules; all scoring is computed server-side from persisted `CompetitiveAssessmentResponse` records and the session's immutable policy snapshot.
   - Supports `SCQ`, `MCQ_MULTI` (partial credit `+4/+3/+2/+1/0/-2`), `NUMERICAL` (with tolerance & policy-specific negative marking), and `MATCHING`.
2. **Metrics & Anti-Fabrication Rules:**
   - `Attempted accuracy = correct attempted items / attempted items` (explicitly `0` / `None` on zero denominator).
   - Percentile ranks, national ranks, and admission probabilities are **never fabricated**.
   - Examination outcomes feed `LearningEvent`, `mistake-notebook`, and `HEURISTIC_ONLY` `recommended-actions`; Research Model A/B remain isolated.
