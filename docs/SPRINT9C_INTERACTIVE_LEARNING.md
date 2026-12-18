# Sprint 9C — Curriculum Content & Interactive Learning

## 1. Candidate Preservation (`Acids, Bases and Salts`, 66 Items)
- Exported deterministic versioned artifact to [sprint9b_ch2_acids_bases_salts_candidates.json](file:///d:/EduNavika/data/processed/reports/sprint9b_ch2_acids_bases_salts_candidates.json) (`66` items: `10 R1 / 15 R2 / 10 R3 / 10 R4 / 10 R5 / 11 Reserve`, `reproducibility_sha256: dd21d5777630fb3b...`).
- Answer-position distribution: `A: 14, B: 14, C: 16, D: 22` (`answer_key_bias_detected: false`), `publication_status: DRAFT_UNPUBLISHED`.

## 2. Staging-to-Review Integration & Controlled Promotion
- **Read-Only Staging Inspection (`GET /api/v1/academic-review/staging-queue`):** `AcademicReviewService.list_staging_review_queue()` reads staged records from `data/ce3b_staging.db` (or `app.state.staging_db_url` in tests) without copying the staging database into runtime, exposing `textbook_provenance`, `chapter_topic_mapping`, `equations_count`, `diagrams_count`, `extraction_quality`, `usage_rights`, `quarantine_status`, and `content_fingerprint`.
- **Controlled Single-Record Promotion (`POST /api/v1/academic-review/staging/{lc_id}/promote`):** Enforces `REVIEWER`/`ADMIN` RBAC, rejects `QUARANTINED`/`FAILED` or unverified extraction, rejects un-cleared usage rights (`usage_rights_cleared=False`), rejects stale fingerprints (`409 Conflict`), and promotes idempotently (`PROMOTED` / `REUSED_OR_UPDATED`).
- **Student Visibility Isolation:** `GET /api/v1/topics/{id}/content` filters out any `LearningContent` with unapproved `academic_review` status (`DRAFT`, `PENDING_REVIEW`, `REJECTED`, `QUARANTINED`) or `student_learning=False`.

## 3. Interactive Learning Workspace
- Enhanced `studentLearning()` in `frontend/src/features/student/StudentViews.ts` with `#interactive-learning-workspace`: concept-wise lesson tabs + `ArrowLeft`/`ArrowRight` keyboard navigation, horizontal-scroll equation box, diagram zoom toggle + accessible `alt` descriptions, Concept Lab simulation link, Guided Practice, Revision Planner, Grounded AI Copilot trigger, and honest `CONTENT_AVAILABILITY` status badges (removing static `20/20 Questions Ready` claims).
