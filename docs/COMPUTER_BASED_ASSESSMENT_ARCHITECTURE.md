# Computer-Based Assessment Architecture (`ED-EXAM-01`)

1. **Session State Machine (`ChapterExamService` / `CompetitiveAssessmentSession`):**
   - States: `IN_PROGRESS` -> `SUBMITTED` | `EXPIRED`.
   - Server-authoritative `started_at` and `expires_at` deadlines; `finalize_if_expired()` auto-finalizes expired sessions.
   - Late `save_response` after `SUBMITTED` or `EXPIRED` is rejected (`HTTP 409 Conflict` / `ValueError`).
   - Repeated `submit_exam()` calls are idempotent and return the persisted final result.
2. **Question Eligibility & Isolation:**
   - Production requires `Question` publication-eligible filters or `MCQQuestion.status in [APPROVED, PUBLISHED]`.
   - `ALLOW_DEV_DEMO_FIXTURES` (default `False`) is restricted to `ENV in {"development", "demo"}` and non-protected disposable databases.
   - `NEET 2021` remains `publish_permission=FORBIDDEN`.
