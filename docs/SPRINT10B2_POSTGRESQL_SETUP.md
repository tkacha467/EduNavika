# Sprint 10B.2A — PostgreSQL Environment Preparation

**Date:** 2026-12-18  
**Branch:** `feat/longitudinal-assessment-engine`  
**Baseline Commit:** `4983da1`  
**Protected Historical Database (`edunavika.db`):** SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged)

---

## 1. Environment Preflight (Measured)
- **RAM:** `15.68 GB` total, `3.97 GB` free.
- **Disk Space:** `C:\` `63.46 GB` free, `D:\` `204.64 GB` free.
- **Python / Virtual Environment:** Python `3.11.9` (`D:\EduNavika\.venv\Scripts\python.exe`).
- **ORM / Migration Versions:** `SQLAlchemy 2.1.4`, `Alembic 1.20.0`.
- **PostgreSQL / Docker / winget:** No `postgres*` Windows service installed; `psql`, `pg_isready`, `docker`, and `winget` are not present; port `5432` is free.

---

## 2. PostgreSQL 17 & Psycopg 3 Setup Plan
- **PostgreSQL Distribution:** Official native Windows **PostgreSQL 17** installer (EnterpriseDB / PostgreSQL.org official Windows x86-64 distribution, since `winget` is unavailable locally). Recommended data directory on `D:\PostgreSQL\17\data` (`204.64 GB` free), listening on `127.0.0.1:5432`.
- **Recommended Driver:** **Psycopg 3 (`psycopg[binary]>=3.2,<4.0`)**, which is natively supported by SQLAlchemy `2.1.4` via `postgresql+psycopg://` (no C compiler toolchain required on Windows).
- **Required Dependency Manifest Change (`requirements.txt`):**
  - Add `psycopg[binary]>=3.2,<4.0` alongside `sqlalchemy>=2.0.28` and `alembic>=1.13.1` (deferred until installation approval).
- **Least-Privilege Database & Role Plan (Never use `postgres` superuser for the app):**
  - **Superuser (`postgres`):** Used *only* during initial provisioning to create the restricted application role and disposable integration database.
  - **Restricted Role (`edunavika_app`):** `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, password supplied via environment variable only.
  - **Disposable Integration DB (`edunavika_pg_test`):** Owned by `edunavika_app` (or `GRANT ALL ON DATABASE edunavika_pg_test` + `SCHEMA public` to `edunavika_app`) for Sprint 10B.2B migration & integration verification.

---

## 3. Four-Tier Database Isolation & Credential Safety
| Tier | Target | Purpose | Guard / Isolation |
|---|---|---|---|
| **1. Protected Historical SQLite** | `D:\EduNavika\edunavika.db` | Immutable Phase C/incident-restored reference | `db_guard.py` blocks writable engine & Alembic access; read-only `?mode=ro&uri=true` only |
| **2. Local Runtime SQLite** | `data/edunavika_runtime.db` | Local dev/staging runtime | Default dev `DATABASE_URL`; isolated from PostgreSQL |
| **3. Disposable PG Integration DB** | `postgresql+psycopg://edunavika_app:${PG_APP_PASSWORD}@127.0.0.1:5432/edunavika_pg_test` | Sprint 10B.2B Alembic, schema & concurrency verification | Dedicated role & disposable DB; dropped/recreated cleanly |
| **4. Future Production PG DB** | `postgresql+psycopg://<app_role>:<env_secret>@<pg_host>:5432/edunavika_prod` | Production deployment (`ENV=production`) | `Settings.validate_production_security()` rejects SQLite & weak `SECRET_KEY` |

- **Credential Policy:** Passwords must be passed only via environment variables (e.g., `$env:DATABASE_URL` / `.env` ignored by Git) and never logged, committed, or hardcoded in source/tests.

---

## 4. Migration & Compatibility Verification Plan (Sprint 10B.2B)
- **Historical Migration Portability Change Documented:** In Sprint 10B.1, `backend/alembic/versions/e025394444f5_strengthen_constraints_and_forgetting_.py` was updated to replace `sqlite.JSON()` in `downgrade()` with portable `sa.JSON()`.
- **Planned Verification Commands (After Approval & Install):**
  1. **Connectivity:** `psql -h 127.0.0.1 -U edunavika_app -d edunavika_pg_test -c "SELECT version();"` and SQLAlchemy `create_engine(env['DATABASE_URL'])` `SELECT 1`.
  2. **Alembic Upgrade to Head:** `$env:DATABASE_URL = ...; .venv\Scripts\alembic.exe -c backend/alembic.ini upgrade head` -> verify `l8a9b0c1d2e3`.
  3. **Schema & ORM Parity:** Inspect PostgreSQL `information_schema` / SQLAlchemy `inspect(engine)` against `Base.metadata.tables` (all 50 ORM tables, FKs, partial unique indexes `ix_student_active_enrollment_per_year` & `uq_teacher_actions_active_intervention`).
  4. **Upgrade / Downgrade Cycle:** `alembic downgrade 7bc787ffc064` -> `alembic upgrade head` -> `alembic downgrade base` -> `alembic upgrade head`.
  5. **Transaction, Constraint, Auth & Concurrent CBT Tests:** Run `test_sprint10b1_database_portability.py`, `test_phase_1_2_migration_integrity.py`, `test_phase_1_3m_multi_worker_auth.py`, and `test_sprint1_batch2_batch5_exams.py` against `edunavika_pg_test`.
