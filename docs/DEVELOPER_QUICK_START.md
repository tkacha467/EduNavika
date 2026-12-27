# EduNavika — Developer Quick Start Guide

**Repository Root:** `D:\EduNavika`  
**Active Branch:** `feat/longitudinal-assessment-engine`

---

## 1. Activate the Python Virtual Environment
```powershell
cd D:\EduNavika
.\.venv\Scripts\Activate.ps1
```
*(Or call `.\.venv\Scripts\python.exe` directly without activating.)*

---

## 2. Start the Backend (FastAPI / Uvicorn)
Ensure `DATABASE_URL` points to the disposable runtime database (not `edunavika.db`):
```powershell
$env:ENV = "development"
$env:DATABASE_URL = "sqlite:///./data/edunavika_runtime.db"
$env:SECRET_KEY = "replace-with-a-random-32-plus-char-dev-secret"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```
- **Swagger Docs:** `http://127.0.0.1:8001/docs`
- **Health Check:** `http://127.0.0.1:8001/health`

---

## 3. Start the Frontend (Vite)
In a second terminal:
```powershell
cd D:\EduNavika\frontend
$env:VITE_API_PROXY_TARGET = "http://127.0.0.1:8001"
$env:VITE_PORT = "3000"
npm run dev -- --host 127.0.0.1 --port 3000
```
- **App URL:** `http://127.0.0.1:3000/`

---

## 4. One-Command Launcher (Windows)
You can also use the existing launcher (which sets `DATABASE_URL` to `data/edunavika_runtime.db` and generates a transient `SECRET_KEY`):
```powershell
.\run_edunavika.bat
```
And stop all services with:
```powershell
.\stop_edunavika.bat
```

---

## 5. Run Tests & Linting
### Frontend
```powershell
cd D:\EduNavika\frontend
npm run typecheck
npm test
npm run build
```

### Backend Linter (Ruff)
```powershell
cd D:\EduNavika
.\.venv\Scripts\python.exe -m ruff check .
```

### Backend Tests (Pytest)
```powershell
cd D:\EduNavika
$env:ENV = "testing"
$env:DATABASE_URL = "sqlite:///./data/edunavika_runtime.db"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q
```
*(Note: If Windows Application Control blocks `faiss-cpu`'s `_swigfaiss.pyd`, exclude the 11 FAISS-dependent test files with `--ignore=...`.)*

---

## 6. Database Status & Safe Migrations
### Check Alembic Head & Current Revision
```powershell
cd D:\EduNavika
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini heads
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini -x db_url=sqlite:///./data/edunavika_runtime.db current
```

### Apply Migrations Safely (Only on Disposable Dev DB After Approval)
```powershell
$env:DATABASE_URL = "sqlite:///./data/edunavika_runtime.db"
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
```
> **Never** run migrations against `edunavika.db` (protected historical database; blocked by `backend/app/core/db_guard.py`).

---

## 7. Common Troubleshooting
- **`RuntimeError: Migration aborted: target resolves to protected historical database 'edunavika.db'`:** Update `DATABASE_URL` to `sqlite:///./data/edunavika_runtime.db`.
- **`ImportError: DLL load failed while importing _swigfaiss`:** Windows Application Control policy is blocking `faiss-cpu`'s native DLL. Do not disable Windows security; run non-FAISS tests or request an IT policy allowlist for `.venv`.
- **`PytestCacheWarning: [WinError 5] Access is denied`:** Pass `-p no:cacheprovider` to `pytest`.
- **PostgreSQL 17 needed for production/integration tests:** Install **PostgreSQL 17** from https://www.enterprisedb.com/downloads/postgres-postgresql-downloads.
