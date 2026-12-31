# EduNavika — SYNC-03 Windows Runtime Report

## 1. Inspected Components

- `run_edunavika.bat`
- `backend/scripts/ensure_dev_env.py`
- `backend/scripts/init_dev_db.py`
- `.env.example`
- `backend/app/core/config.py`
- `frontend/src/services/api.ts`

## 2. Verification Findings

| Check | Status | Notes |
|---|---|---|
| Workspace-relative paths | PASS | `run_edunavika.bat` uses `%~dp0`; `config.py` resolves relative `EDUNAVIKA_LOCAL_MODEL_PATH` from `_REPO_ROOT` |
| Protected DB guards | PASS | `run_edunavika.bat` refuses `edunavika.db`, `data/edunavika_runtime.db`, and `data/ce3b_staging.db`; `config.py` enforces `PureWindowsPath` guard on `ALLOW_DEV_DEMO_FIXTURES` |
| Cross-platform compatibility | PASS | `.env.example` documents both Windows (`copy`) and macOS/Linux (`cp`) setup plus cross-platform default `DATABASE_URL` |
| `init_dev_db.py` idempotency | PASS | Verified on isolated temporary SQLite DB (`test_demo_db_init_idempotent_login_and_onboarding_ready`) |
| CORS & trusted proxies | PASS | Port `3001` included for dev; `TRUSTED_PROXIES=[]` fails closed by default |
| Application startup against real data | NOT EXECUTED | Prohibited during SYNC-03 |
