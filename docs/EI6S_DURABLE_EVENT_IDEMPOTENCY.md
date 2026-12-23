# EI-6S — Durable Cross-Process Learning Event Idempotency

**Date:** 2026-12-23  
**Branch / Baseline:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)  
**Status:** `IMPLEMENTED_VERIFIED / RUNTIME_MIGRATION_PENDING`

## 1. Summary
EI-6S replaces purely in-process / JSON-metadata idempotency checks with a **database-enforced nullable unique `idempotency_key` column** on `learning_events` and a `SAVEPOINT`-isolated insert path in `EventRecorderService`. Duplicate concurrent submissions across threads, workers, or independent OS processes resolve to the single winning `LearningEvent` row without inflating `TopicPerformance` or `InterventionExposure`.

No persistent runtime database or protected historical database was modified in EI-6S.

## 2. Changes Implemented

| File | Change |
|---|---|
| `backend/alembic/versions/n0c1d2e3f4a5_ei6s_learning_events_idempotency_key.py` | Reversible migration (`m9b0c1d2e3f4` → `n0c1d2e3f4a5`) adding nullable `idempotency_key VARCHAR(128)` and unique index `uq_learning_events_idempotency_key` on `learning_events`. |
| `backend/app/models/adaptive_models.py` | Added `idempotency_key = Column(String(128), nullable=True, unique=True, index=True)` to `LearningEvent`. |
| `backend/app/services/event_recorder.py` | Indexed fast-path lookup on `LearningEvent.idempotency_key`, retained legacy `event_metadata["idempotency_key"]` fallback for `idempotency_key IS NULL` rows, and wrapped `db.add(event); db.flush()` inside `with db.begin_nested():` (`SAVEPOINT`) catching `IntegrityError` and returning the winning row **before** updating `TopicPerformance` or `InterventionExposure`. |
| `backend/app/services/adaptive_mcq_selector_service.py` | Updated `submit_adaptive_mcq(...)` fast-path lookup to query `LearningEvent.idempotency_key == idem_key` with legacy `idempotency_key IS NULL` fallback. |
| `backend/tests/test_ei6s_durable_event_idempotency.py` | Disposable runtime clone migration round-trip (`m9b0c1d2e3f4` → `n0c1d2e3f4a5` → `m9b0c1d2e3f4` → `n0c1d2e3f4a5`), DB unique constraint + `SAVEPOINT` (`auto_commit=False`), legacy metadata compatibility, and two independent OS subprocesses racing on the same `idempotency_key`. |

## 3. Dialect & Compatibility Notes
- **SQLite & PostgreSQL:** Both treat `NULL` values as distinct in a unique index, so historical rows with `idempotency_key = NULL` remain valid and unaffected.
- **Legacy Metadata Compatibility:** Existing rows carrying only `event_metadata["idempotency_key"]` (with `idempotency_key IS NULL`) are still matched by `EventRecorderService` and `submit_adaptive_mcq(...)`.
- **Transaction Safety:** Using `db.begin_nested()` ensures an `IntegrityError` rolls back only the inner savepoint and does not poison an outer transaction when `auto_commit=False`.

## 4. Verification Evidence

### Focused Pytest Suite
Command:
```text
.venv\Scripts\python.exe -m pytest backend/tests/test_ei6s_durable_event_idempotency.py backend/tests/test_ei6r_adaptive_security.py backend/tests/test_ei6c_adaptive_lifecycle.py --tb=short -v
```
Result: **`9 passed, 11 warnings in 39.52s`** (exit code `0`).
- `test_ei6s_disposable_runtime_clone_migration_roundtrip` — **PASSED** (`PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = []`, row counts preserved across upgrade → downgrade → re-upgrade).
- `test_ei6s_db_unique_constraint_savepoint_and_legacy_metadata_compat` — **PASSED** (`TopicPerformance.total_attempts == 1`, raw duplicate raises `IntegrityError`, legacy metadata row matched).
- `test_ei6s_independent_processes_race_single_event` — **PASSED** (2 independent OS subprocesses returned identical `event.id`, DB has `1` `learning_events` row and `total_attempts == 1`).
- All 3 `test_ei6r_adaptive_security.py` tests — **PASSED**.
- All 3 `test_ei6c_adaptive_lifecycle.py` tests — **PASSED** (including exploration-cap enforcement with completed history).

Warnings are pre-existing (`FastAPI @app.on_event`, Alembic `path_separator`, Starlette `HTTP_422_UNPROCESSABLE_ENTITY`).

### Ruff Check
Command:
```text
.venv\Scripts\ruff.exe check backend/alembic/versions/n0c1d2e3f4a5_ei6s_learning_events_idempotency_key.py backend/app/models/adaptive_models.py backend/app/services/event_recorder.py backend/app/services/adaptive_mcq_selector_service.py backend/tests/test_ei6s_durable_event_idempotency.py
```
Result: **`All checks passed!`** (exit code `0`).

### Database Integrity Check (Read-Only)
- **Protected historical DB (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.
- **Runtime DB (`D:\EduNavika\data\edunavika_runtime.db`):** remains at Alembic revision **`m9b0c1d2e3f4`** (not migrated in EI-6S).

## 5. Migration Readiness & Remaining Steps
- **Not yet migrated:**
  - `D:\EduNavika\data\edunavika_runtime.db` is at **`m9b0c1d2e3f4`** (upgrade target: `n0c1d2e3f4a5`, requires explicit owner authorization + fresh backup).
  - Disposable PostgreSQL `edunavika_pg_test` was not migrated or tested live in this turn because database credentials are not exposed in the environment.
- **Next Recommended Gate:** Authorize controlled migration of `data/edunavika_runtime.db` from `m9b0c1d2e3f4` → `n0c1d2e3f4a5`, and run live PostgreSQL verification of `n0c1d2e3f4a5` when credentials are supplied.
