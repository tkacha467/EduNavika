# Versioned Curriculum Migration Plan (`ED-CURRICULUM-02`)

1. **Disposable-First Safeguards (`backend/app/domain/curriculum/curriculum_migration.py`):**
   - `assert_safe_disposable_target()` enforces `PROTECTED_DB_FILENAMES`, `PROTECTED_ABSOLUTE_PATHS`, and `ALLOWLISTED_DISPOSABLE_ROOTS` (`data/staging`, `data/demo`, system temp).
   - `create_disposable_copy()` uses `sqlite3.Connection.backup()` (SQLite Backup API).
2. **Atomic Execution:** `apply_curriculum_migration_disposable()` runs inside `BEGIN IMMEDIATE ... COMMIT` with automatic `ROLLBACK` on error, records every `REASSIGN_PLACEHOLDER`, `RETIRE_PLACEHOLDER`, and `CREATE_NEW_TOPIC` in `ed_curriculum_version_log`, and is idempotent on re-run.
3. **Live Runtime Gate:** Live migration of `data/edunavika_runtime.db` remains **blocked** until explicit project-owner approval and human academic review of the `1,223` proposed student-visible topics.
