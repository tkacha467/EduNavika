# EduNavika — RC-01 PostgreSQL 17 Verification

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only (zero credentials read/exposed, zero migrations executed)

## Verified Findings
| Check | Evidence | Status |
| :--- | :--- | :--- |
| Windows service `postgresql-x64-17` | `Status = Running`, `StartType = Automatic` | **CONFIRMED** |
| TCP reachability `127.0.0.1:5432` | `Test-NetConnection` → `TcpTestSucceeded = True` | **CONFIRMED** |
| Active app default URL (`config.py`) | `sqlite:///./data/edunavika_runtime.db` (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `pool_pre_ping=True`) | **CONFIRMED** |
| Production fail-closed guard (`config.py`) | Rejects non-PostgreSQL `DATABASE_URL` and `<32`-char `SECRET_KEY` when `ENV=production` | **CONFIRMED** |
| Alembic head | Single head `n0c1d2e3f4a5 (head)` (`24` migrations) | **CONFIRMED** |
| Live PG DB/schema/FK inspection | `EDUNAVIKA_PG_TEST_URL` and `EDUNAVIKA_PG_ADMIN_URL` are `NOT_SET` in session | **UNVERIFIED (awaiting interactive env vars)** |
| Offline PG portability & DB isolation | `test_sprint10b1_database_portability.py` + `test_database_isolation.py` → `18/18` passed | **CONFIRMED** |

## Environment Separation
- **Production:** PostgreSQL `17` (primary application database).
- **Local Development Runtime:** `data/edunavika_runtime.db` (SQLite WAL, `n0c1d2e3f4a5`).
- **Demo Launcher:** `data/demo/edunavika_final_rc.db` (SQLite, `n0c1d2e3f4a5`).
- **Staging Corpus:** `data/ce3b_staging.db` (SQLite, read-only).
- **Historical Asset:** `edunavika.db` (protected, untouched).
