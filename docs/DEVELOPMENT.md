# Development, Testing & Operations Guide

## 1. Environment Separation
| Mode | Database | Secret Key | Purpose |
|---|---|---|---|
| **Development** | `data/edunavika_runtime.db` (Alembic-managed at `b8c9d0e1f2a3`, zero real student PII) | Local dev env `SECRET_KEY` | Running `run_edunavika.bat` locally |
| **Testing** | Disposable `tempfile` SQLite (`edunavika_test_*.db` via `conftest.py`) | Test fixture / env | Automated `pytest` & `vitest` |
| **Protected Historical Asset** | `edunavika.db` (read-only historical snapshot at `b2c3d4e5f6a7`) | N/A | **Never** used as active runtime, test, or demo DB |
| **Production** | PostgreSQL (`DATABASE_URL` non-SQLite enforced by `config.py`) | Env-supplied `SECRET_KEY >= 32` chars | Fail-closed deployment |

## 2. Local Startup & Shutdown (Windows)
- **Start:** Run `run_edunavika.bat`. It verifies `.venv` and `frontend/node_modules`, initializes/migrates `data/edunavika_runtime.db` via `alembic upgrade head`, starts `uvicorn` on `127.0.0.1:8000` and Vite on `127.0.0.1:3000`, polls `/health`, and opens `http://127.0.0.1:3000`.
- **Stop:** Press any key in the launcher window or run `stop_edunavika.bat`.

## 3. Testing & CI/CD Foundation
- **Backend Core Security & Isolation Gate (run outside restricted loopback sandboxes so `TestClient` `socketpair()` works):**
  ```powershell
  .venv\Scripts\python.exe -m pytest backend/tests/test_phase_1_1s_curriculum_authorization.py backend/tests/test_phase_1_1_student_api_authorization.py backend/tests/test_phase_1_1r_remaining_authorization.py backend/tests/test_database_isolation.py backend/tests/test_csrf_session_binding.py backend/tests/test_phase_1_3m_multi_worker_auth.py backend/tests/test_persistent_competitive_assessment_sessions.py -v
  ```
- **Real HTTP Integration Check:** Test `POST /api/v1/auth/register`, `POST /api/v1/auth/login` (verifying non-empty JSON body and `Content-Length`), `POST /api/v1/auth/refresh`, and `POST /api/v1/auth/logout` against a live `uvicorn` process (`TestClient` alone did not catch the `Content-Length: 0` bug).
- **Full Backend Regression Suite (run outside restricted loopback sandboxes):**
  ```powershell
  .venv\Scripts\python.exe -m pytest backend/tests -q --tb=short
  ```
  Verified Phase B baseline: `609 passed, 6 skipped, 0 failed` (`615` total).
- **Standardized Session-Bound Test Auth Helpers (`backend/tests/conftest.py`):**
  - Use `auth_headers_for` (session-scoped factory `(db, user) -> {"Authorization": "Bearer ..."}`), `student_auth_headers`, and `teacher_auth_headers` fixtures, which create a real `AuthSession` row and bind `sid` + `token_version`. Do **not** import `backend.tests.conftest` directly inside tests (pytest loads `conftest.py` as top-level `conftest`; re-importing it creates a duplicate test engine).
- **Frontend Verification:**
  ```powershell
  cd frontend
  npm run typecheck
  npm test -- --run
  npm run build
  ```
- **Reference-Data Initialization Contract (Separated Layers):**
  1. **Schema Migration:** `alembic -c backend/alembic.ini upgrade head` (head: `b8c9d0e1f2a3`).
  2. **Curriculum Reference Data:** `scripts/populate_all_curriculum_subjects.py` (idempotent; never copies `edunavika.db` PII).
  3. **Verified Examination Content:** `POST /api/v1/curriculum/package/import` (Admin-only) or `scripts/apply_authentic_pyqs_to_database.py`.
  4. **Synthetic Demo Fixtures & Operational Data:** Created via `/api/v1/auth/register` or test fixtures; never mixed with canonical research snapshots.
- **Backup Retention & Governance:**
  - All SQLite backups live in Git-ignored `backups/` (`*.db` and `backups/` in `.gitignore`) with restricted Windows ACLs (`icacls /inheritance:r`).
  - Never overwrite historical backups (`backups/c1_verified_backup_20261130.db`, `milestone_*`); retain pre-migration backups until post-upgrade integrity & rollback windows are verified.
- **Quality, Linting & CI Gates:**
  - Python static checks (`pyproject.toml` + `requirements-dev.txt`):
    - Critical syntax/undefined-symbol gate: `.venv\Scripts\ruff.exe check backend --select E9,F821,F822,F823` (`0` errors).
    - Full `E9,F,B` baseline across legacy `backend/`: `322` pre-existing technical-debt items (`237` unused imports, `25 B904`, `22 F541`, `22 B007`, `12 F841`, `3 B905`, `1 F811`); new/modified Phase B–D modules are gated strictly.
    - Dependency consistency & vulnerability scan: `.venv\Scripts\python.exe -m pip check` (`0` broken requirements) and `.venv\Scripts\pip-audit.exe -r requirements.txt` + `-r requirements-dev.txt` (`0` known vulnerabilities after `PyJWT` migration).
  - Browser End-to-End Suite (real `uvicorn` + `vite` + Alembic synthetic DB; requires `playwright` from `requirements-dev.txt`):
    ```powershell
    .venv\Scripts\python.exe backend/tests/browser_e2e_suite.py
    ```
  - GitHub Actions CI: Configured in `.github/workflows/ci.yml` (locally validated; awaiting remote GitHub Actions execution after authorized push).
