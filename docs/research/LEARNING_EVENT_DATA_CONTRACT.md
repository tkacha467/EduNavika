# Learning Event Data Contract (`ED-CORE-01`)

## 1. Implemented Schema & Idempotency
- **Primary Table:** `learning_events` (SQLAlchemy `LearningEvent`, Alembic head `n0c1d2e3f4a5` with unique `idempotency_key` column, `EI-6S`).
- **Recorder:** `EventRecorderService.record_event(...)` (`backend/app/services/event_recorder.py`).
- **Aggregates:** `TopicPerformance`, `ForgettingSignal`, `RevisionPlan`.

## 2. Captured Fields vs. Variable Classification

| Field | Source / Table | Classification | Notes |
|---|---|---|---|
| `id`, `idempotency_key` | `learning_events` | Raw / Integrity | Deterministic deduplication |
| `student_id` (exported as `learner_research_id`) | `research_pseudonyms` | Anonymized ID | PII excluded from research exports |
| `session_id`, `attempt_id` | `learning_events` / `assessment_attempts` | Raw Observed | Links assessment context |
| `question_id`, `question_version` | `mcq_questions` / `question_snapshot` | Raw Observed | Preserves immutable snapshot |
| `topic_id`, `grade`, `subject` | `topics` → `chapters` → `subjects` → `standards` | Canonical Scope | Active scope: Std 11–12 Science |
| `event_type`, `timestamp` (UTC) | `learning_events` | Raw Observed | Chronological ordering |
| `correctness`, `score`, `max_score` | Server-authoritative grading | Raw Observed | Client cannot override |
| `response_time_ms`, `hint_used` | `learning_events` | Raw Observed (client-timed) | Winsorized; missing-flagged if absent |
| `difficulty_tier` | `mcq_questions` / `questions` | Metadata | Controls for item difficulty |
| `MasteryLevel`, `RetentionRiskLevel` | `KnowledgeModelService` | Heuristic Estimate | Excluded from `MODEL_FEATURE_COLUMNS` |
| `r4_delayed_recall_failure` | `LongitudinalObservationBuilder` | Research Target | Derived from delayed $R_4$ probe |
