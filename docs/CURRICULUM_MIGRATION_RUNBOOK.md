# Curriculum Migration Runbook (`ED-CURRICULUM-01`)

## 1. Preconditions
- Never run disposable migration helpers against `edunavika.db`, `data/edunavika_runtime.db`, `ce3b_staging_reconstructed.db`, or `ce3b_staging_work.db` (`PROTECTED_DB_FILENAMES` enforces a `PermissionError` guard).
- Confirm `PRAGMA integrity_check` = `ok` and `PRAGMA foreign_key_check` = empty on the target copy before planning.

## 2. Dry-Run Planning (Read-Only)
1. Construct `TopicMigrationProposal` records from `data/staging/ed_curriculum_01_manifest.json`.
2. Call `plan_curriculum_migration(proposals, target_db_path)` (opens SQLite in `?mode=ro`).
3. Verify `status == "READY"` and `rejected_count == 0`. Any `INVALID_TOPIC_UUID`, `DUPLICATE_TITLE_IN_CHAPTER`, `RETIRED_GRADE_9/10`, or `LEARNER_HISTORY_EXISTS` conflict blocks execution.

## 3. Disposable Execution & Rollback
1. Copy target DB to a disposable path.
2. Call `apply_curriculum_migration_disposable(proposals, disposable_db_path, version_tag="ed-curriculum-01-v1")`.
3. Transaction runs under `BEGIN IMMEDIATE ... COMMIT` with `ROLLBACK` on any error and records each change in `ed_curriculum_version_log`.
4. Re-running with identical proposals is idempotent (`applied_count == 0`, `skipped_idempotent_count == N`).
