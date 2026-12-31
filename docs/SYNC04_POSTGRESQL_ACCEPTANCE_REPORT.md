# EduNavika — SYNC-04 PostgreSQL 17.12 Acceptance Report

## 1. Local Service & Connectivity Status

| Check | Verified Result |
|---|---|
| Windows Service `postgresql-x64-17` | **`Running`** (`StartType: Automatic`) |
| `psql` client version | `psql (PostgreSQL) 17.12` |
| TCP `127.0.0.1:5432` reachable | **`True`** |
| Python PostgreSQL driver | `psycopg 3.3.11` (`psycopg-binary`) installed in `D:\EduNavika_Integration\.venv` |
| `EDUNAVIKA_PG_TEST_URL` configured | **`False` (unset)** |

## 2. Validation Status

**`BLOCKED — MISSING AUTHORIZED NON-PRODUCTION CREDENTIALS (EDUNAVIKA_PG_TEST_URL)`**

Per security rules:
- No passwords were guessed or reset.
- No existing PostgreSQL roles, permissions, or databases were modified.
- No production or unknown databases were connected to.

## 3. Owner Instructions to Complete PostgreSQL 17.12 Rehearsal

1. Create a disposable non-production database (e.g., `edunavika_sync04_test`) and non-superuser credentials using your local PostgreSQL 17 admin account.
2. Export:
   ```powershell
   $env:EDUNAVIKA_PG_TEST_URL = "postgresql+psycopg://<user>:<password>@127.0.0.1:5432/edunavika_sync04_test"
   ```
3. Run:
   ```powershell
   $env:DATABASE_URL = $env:EDUNAVIKA_PG_TEST_URL
   d:\EduNavika_Integration\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
   d:\EduNavika_Integration\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini downgrade n0c1d2e3f4a5
   d:\EduNavika_Integration\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
   ```
