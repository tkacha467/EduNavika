# Sprint 10B.2S — PostgreSQL Least-Privilege Security Policy

**Date:** 2026-12-19  
**Target:** Disposable `edunavika_pg_test` on `127.0.0.1:5432` (never execute against `edunavika.db` or unapproved production DBs).

## 1. Audit Finding: Default Table Grant Over-Exposure on `alembic_version`
In Sprint 10B.2B provisioning, the following rule was executed:
```sql
ALTER DEFAULT PRIVILEGES FOR ROLE edunavika_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO edunavika_app;
```
**Security Gap Confirmed:** Because `edunavika_migrator` creates `public.alembic_version` during `alembic upgrade head`, PostgreSQL automatically applies the default `INSERT, UPDATE, DELETE` table grant to `public.alembic_version` as well. That unintentionally permits `edunavika_app` to tamper with migration metadata (`alembic_version`) even though it cannot run DDL.

Additionally, `PUBLIC` should not retain default `CREATE` on schema `public` or `CONNECT` on `edunavika_pg_test`, and `edunavika_app` must have `NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`.

## 2. Repeatable Least-Privilege Hardening SQL (Run as `postgres` Superuser After `alembic upgrade head`)
```sql
-- 1. Enforce restricted attributes on runtime role
ALTER ROLE edunavika_app
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- 2. Restrict database and schema access
REVOKE ALL ON DATABASE edunavika_pg_test FROM PUBLIC;
GRANT CONNECT ON DATABASE edunavika_pg_test TO edunavika_migrator, edunavika_app;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM edunavika_app;
GRANT ALL ON SCHEMA public TO edunavika_migrator;
GRANT USAGE ON SCHEMA public TO edunavika_app;

-- 3. Grant DML on existing application tables & sequences
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO edunavika_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO edunavika_app;

-- 4. Lock down migration metadata table (read-only SELECT only)
REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, edunavika_app;
GRANT SELECT ON TABLE public.alembic_version TO edunavika_app;
```
> **Operational Note:** Because `ALTER DEFAULT PRIVILEGES` in PostgreSQL cannot exclude a single table name (`alembic_version`) directly, re-run step 4 (`REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, edunavika_app; GRANT SELECT ON TABLE public.alembic_version TO edunavika_app;`) immediately after any fresh schema bootstrap (and never drop/recreate `alembic_version` without re-applying this step).

## 3. Manual Verification Procedure (PowerShell)
1. Apply the SQL above as `postgres` (using interactive `Read-Host -AsSecureString`, never pasting passwords in chat):
```powershell
$psql = "C:\Program Files\PostgreSQL\17\bin\psql.exe"
$pgAdminSec = Read-Host "Enter postgres superuser password" -AsSecureString
$BSTR = [System.Runtime.InteropServices.Marshal]
$env:PGPASSWORD = $BSTR::PtrToStringAuto($BSTR::SecureStringToBSTR($pgAdminSec))
& $psql -h 127.0.0.1 -p 5432 -U postgres -d edunavika_pg_test -v ON_ERROR_STOP=1 -c "
ALTER ROLE edunavika_app NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
REVOKE ALL ON DATABASE edunavika_pg_test FROM PUBLIC;
GRANT CONNECT ON DATABASE edunavika_pg_test TO edunavika_migrator, edunavika_app;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM edunavika_app;
GRANT ALL ON SCHEMA public TO edunavika_migrator;
GRANT USAGE ON SCHEMA public TO edunavika_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO edunavika_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO edunavika_app;
REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, edunavika_app;
GRANT SELECT ON TABLE public.alembic_version TO edunavika_app;
"
Remove-Item Env:PGPASSWORD
```
2. Run the full 6-test PostgreSQL integration suite (including negative privilege tests):
```powershell
cd D:\EduNavika
.\.venv\Scripts\python.exe -m pytest backend\tests\test_sprint10b2_postgresql_integration.py -v
```
Expected result: **`6 passed`** (verifying `edunavika_app` cannot `CREATE/DROP TABLE`, `ALTER SCHEMA`, mutate `alembic_version`, or escalate privileges, while application DML and `edunavika_migrator` operations continue to pass).
