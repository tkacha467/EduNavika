# Sprint 10B.1 — Database Portability & Connection Management

**Date:** 2026-12-18  
**Branch:** `feat/longitudinal-assessment-engine`  
**Baseline Commit:** `4983da1`  
**Protected Historical Database (`edunavika.db`):** SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged)

## 1. PostgreSQL Environment Availability (Local Check)
- `psql`, `pg_isready`, `docker`: **Not installed** locally.
- Python PostgreSQL drivers (`psycopg`, `psycopg2`, `asyncpg`, `pg8000`): **None installed** (`False` for all 4).
- **Important Scope Note:** Live PostgreSQL execution was **not** run in Sprint 10B.1; runtime validation used SQLAlchemy URL/dialect unit tests and disposable SQLite Alembic upgrade/downgrade tests.

## 2. Database Compatibility Audit Findings
- **SQLite `PRAGMA` Usage (`backend/app/core/database.py`):** `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, and `PRAGMA busy_timeout=30000` are scoped strictly to `sqlite` connections.
- **Static Read-Only SQLite Readers (`curriculum_promotion_service.py`, `academic_review_service.py`):** `sqlite3.connect("...?mode=ro&uri=true", uri=True)` is used only for offline/static `edunavika.db` and `ce3b_staging.db` inspection, not the primary OLTP application database.
- **Partial Unique Indexes (`adaptive_models.py`, `institutional_models.py`, migrations `i5d6e7f8a9b0` & `j6e7f8a9b0c1`):** Already declare both `sqlite_where` and `postgresql_where`.
- **Alembic `render_as_batch` (`backend/alembic/env.py`):** Already conditional on `url.startswith("sqlite")`.
- **Transaction Locking (`authentication_service.py`):** Uses `.with_for_update()` on `PasswordResetToken` and `AuthRateLimit` (supported on PostgreSQL; row-level locks are stronger than SQLite file locks).
- **Confirmed Migration Portability Defect Fixed:** `backend/alembic/versions/e025394444f5_strengthen_constraints_and_forgetting_.py` imported `from sqlalchemy.dialects import sqlite` and used `sqlite.JSON()` in `downgrade()`. Replaced with portable `sa.JSON()` matching `upgrade()`.

## 3. Production Database Configuration & Pooling
- **`backend/app/core/config.py`:**
  - Added configurable PostgreSQL pool settings: `DB_POOL_SIZE` (default `10`), `DB_MAX_OVERFLOW` (default `20`), `DB_POOL_TIMEOUT` (default `30`), `DB_POOL_RECYCLE` (default `1800`), `DB_POOL_PRE_PING` (default `True`).
  - Hardened `validate_production_security()` using `sqlalchemy.engine.url.make_url`: fails closed on empty, malformed, or unsupported dialects, and in `ENV=production` rejects *any* non-`postgresql` dialect (closing the previous `sqlite+pysqlite:///` bypass).
- **`backend/app/core/database.py`:**
  - Added `build_engine_kwargs(database_url, app_settings)` enforcing `validate_writable_database_target()`, SQLite `connect_args` (`check_same_thread=False`, `timeout=30.0`), and PostgreSQL pool kwargs (`pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle`, `pool_pre_ping`).

## 4. Focused Validation Evidence
- **Targeted Pytest (`test_sprint10b1_database_portability.py` + `test_phase_1_2_migration_integrity.py`):** **`8 passed, 16 warnings in 30.81s`** (FastAPI `on_event` and Alembic `path_separator` warnings).
- **Ruff Check:** **`All checks passed!`** on `config.py`, `database.py`, `e025394444f5_strengthen_constraints_and_forgetting_.py`, and `test_sprint10b1_database_portability.py`.
- **Protected Historical Database (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.
