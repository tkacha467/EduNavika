# EI-4M — Controlled Runtime Migration Preflight

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Target Runtime Database (UNCHANGED):** `D:\EduNavika\data\edunavika_runtime.db`
**Current Revision:** `l8a9b0c1d2e3`
**Target Revision (tested on disposable copy only):** `m9b0c1d2e3f4`
**Status:** **`PREFLIGHT_PASS / AWAITING_OWNER_AUTHORIZATION`**

> No persistent runtime migration, PostgreSQL migration, historical DB modification, live LLM execution, full regression, commit, or push was performed.

## 1. Runtime Database Baseline (Read-Only Verified)

| Metric | Value |
|---|---|
| Path | `D:\EduNavika\data\edunavika_runtime.db` |
| Size | `5,500,928` bytes |
| Alembic revision | `l8a9b0c1d2e3` |
| SHA-256 (before & after preflight) | `599D54306F2AE1E74ABB0F223B90330D83476787D8D42506979975612958C3A9` |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | `0` errors |
| Existing tables (incl. `alembic_version`) | `51` |

### Non-Zero Table Record Counts
| Table | Rows | Table | Rows |
|---|---|---|---|
| `alembic_version` | 1 | `mcq_questions` | 146 |
| `assessment_protocols` | 1 | `question_options` | 1818 |
| `auth_rate_limits` | 9 | `question_verification_logs` | 254 |
| `auth_sessions` | 19 | `questions` | 602 |
| `chapters` | 137 | `standards` | 3 |
| `curriculum_concepts` | 464 | `student_profiles` | 3 |
| `exam_papers` | 4 | `subjects` | 17 |
| `examinations` | 2 | `teacher_profiles` | 1 |
| `learning_contents` | 473 | `textbook_volumes` | 13 |
| `learning_quests` | 1 | `topics` | 511 |
| `users` | 3 | | |

## 2. Verified SQLite Online Backup

| Metric | Value |
|---|---|
| Method | `sqlite3.Connection.backup()` (online backup API) |
| Path | `D:\EduNavika\backups\edunavika_runtime_pre_ei4m_20261221_212411.db` |
| Size | `5,500,928` bytes |
| SHA-256 | `943FA0BA0C723B4FC5CB3420347C3DC72FD12416E71633CBABDDDF118DBE2544` |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | `0` errors |
| Row-count parity across all 51 tables | Exact match (`True`) |

*(Note: A different SHA-256 between the source file and the SQLite backup API output is expected because SQLite writes a freshly compacted snapshot; all 51 table row counts, integrity check, and FK check match identically.)*

## 3. Disposable Clone Migration Verification (`l8a9b0c1d2e3 -> m9b0c1d2e3f4`)

- **Clone revision after upgrade:** `m9b0c1d2e3f4`
- **`PRAGMA integrity_check`:** `ok`
- **`PRAGMA foreign_key_check`:** `0` errors
- **Existing table row counts preserved:** `True` (all 50 non-alembic pre-existing tables match exactly)

### New Table Schema & ORM Parity Verification
- **`mcq_draft_batches`**
  - Columns: `39` (`orm_exact_match: true`)
  - Indexes (`7`): `ix_mcq_draft_batches_chapter_id`, `ix_mcq_draft_batches_created_by_user_id`, `ix_mcq_draft_batches_idempotency_key`, `ix_mcq_draft_batches_lease_expires_at`, `ix_mcq_draft_batches_status`, `ix_mcq_draft_batches_subject_code`, `ix_mcq_draft_batches_topic_id`
  - Unique constraints: `uq_mcq_draft_batches_idempotency_key`
  - Foreign keys: `4`
- **`mcq_draft_batch_slots`**
  - Columns: `7` (`orm_exact_match: true`)
  - Indexes (`2`): `ix_mcq_draft_batch_slots_batch_id`, `ix_mcq_draft_batch_slots_question_id`
  - Unique constraints: `uq_mcq_draft_batch_slot`
  - Foreign keys: `2`

## 4. Protected Historical Database Verification

- Path: `D:\EduNavika\edunavika.db`
- SHA-256: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**)

## 5. Authorization Gate

Preflight verification passed with zero errors. Explicit owner authorization is required before upgrading the actual runtime database:

- **Authorized target (if approved):** `D:\EduNavika\data\edunavika_runtime.db` (`l8a9b0c1d2e3` -> `m9b0c1d2e3f4`)
- **Rollback backup:** `D:\EduNavika\backups\edunavika_runtime_pre_ei4m_20261221_212411.db`
- **Out of scope:** `D:\EduNavika\edunavika.db` (protected historical DB) and PostgreSQL
