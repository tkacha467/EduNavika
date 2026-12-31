# EduNavika — SYNC-04A Stray Database Root Cause Report

## 1. Root Cause Identified

`backend/tests/test_database_isolation.py` (`test_8_guard_blocks_all_path_variants_and_uris` and `test_5`) intentionally opens SQLAlchemy engines against `sqlite:///edunavika.db`, `sqlite:///./edunavika.db`, and `sqlite:///file:edunavika.db?uri=true` to verify the isolation guard blocks them.

Previously, `backend/tests/conftest.py` only registered an SQLAlchemy **`"connect"`** listener (`guard_against_persistent_db`), which executes **after** Python's `sqlite3.connect()` has already created an empty `0`-byte `D:\EduNavika_Integration\edunavika.db` file on disk in a clean worktree!

## 2. Permanent Targeted Fix

1. Added `@event.listens_for(Engine, "do_connect")` (`guard_before_sqlite_file_create`) in [`backend/tests/conftest.py`](file:///d:/EduNavika_Integration/backend/tests/conftest.py) to inspect the raw SQLite target path **before** `sqlite3.connect()` runs, raising `RuntimeError("DATABASE ISOLATION VIOLATION (pre-connect): ...")` for any protected filename (`edunavika.db`, `edunavika_runtime.db`, `ce3b_staging.db`, `ce3b_staging_candidate.db`) or `PERSISTENT_DB_PATH`.
2. Retained the existing `"connect"` listener as defense-in-depth.
3. Added regression test [`backend/tests/test_sync04a_no_stray_db.py`](file:///d:/EduNavika_Integration/backend/tests/test_sync04a_no_stray_db.py) asserting all three relative URL variants raise `DATABASE ISOLATION VIOLATION` **without** creating a `0`-byte `edunavika.db`.
