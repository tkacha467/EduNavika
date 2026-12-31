# EduNavika — SYNC-04A PostgreSQL 17.12 Owner Setup Procedure

> Execute these commands locally in **Windows PowerShell** with your PostgreSQL 17 admin account. **Never paste real passwords into Git, reports, or chat.**

## 1. Create a Restricted Test Role & Disposable Database

```powershell
# Prompt securely for the PostgreSQL superuser password and run psql
$env:PGPASSWORD = Read-Host "Enter local postgres admin password" -AsSecureString | ForEach-Object {
    [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($_))
}

$psql = "C:\Program Files\PostgreSQL\17\bin\psql.exe"

# Replace <STRONG_TEST_PASSWORD> locally (do not commit or log)
& $psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -c "CREATE ROLE edunavika_sync_test WITH LOGIN PASSWORD '<STRONG_TEST_PASSWORD>' NOSUPERUSER NOCREATEDB NOCREATEROLE;"
& $psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -c "CREATE DATABASE edunavika_sync04a_test OWNER edunavika_sync_test;"
Remove-Item Env:PGPASSWORD
```

## 2. Export Non-Production Connection URL (Session-Only)

```powershell
$pw = Read-Host "Enter password for edunavika_sync_test" -AsSecureString | ForEach-Object {
    [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($_))
}
$env:EDUNAVIKA_PG_TEST_URL = "postgresql+psycopg://edunavika_sync_test:$pw@127.0.0.1:5432/edunavika_sync04a_test"
Remove-Variable pw
```

## 3. Execute Full 25-Revision Migration Rehearsal

```powershell
cd D:\EduNavika_Integration
$env:DATABASE_URL = $env:EDUNAVIKA_PG_TEST_URL
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini downgrade n0c1d2e3f4a5
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
```

## 4. Clean Up Disposable Database After Validation

```powershell
Remove-Item Env:EDUNAVIKA_PG_TEST_URL
Remove-Item Env:DATABASE_URL
# Optionally drop database & role via psql admin session:
# DROP DATABASE edunavika_sync04a_test;
# DROP ROLE edunavika_sync_test;
```
