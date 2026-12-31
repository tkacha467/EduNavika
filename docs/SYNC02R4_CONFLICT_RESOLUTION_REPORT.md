# EduNavika — SYNC-02R.4 Conflict Resolution Report

**Three-Way Reference:**
- **BASE:** `a60d96ec500cb7462e390ac47d1066c3857d21f5` (`feat/isha-curriculum-intelligence`)
- **INCOMING:** `4b830fb3fcdb22a4c7a945bffbf3ca4a7be8ea44` (`integration/isha-tushar-sync`, 36 commits)
- **ISHA:** Verified backup `D:\EduNavika_Sync_Backups\20261231_140713`

## 1. Overlapping Tracked Files (4 Reconciled)

### A. `.env.example`
- **Incoming changes:** Added `http://localhost:3001` and `http://127.0.0.1:3001` to `BACKEND_CORS_ORIGINS`, set `EDUNAVIKA_LOCAL_MODEL_PATH=./models/qwen2.5-0.5b-instruct-q4_k_m.gguf` and `EDUNAVIKA_OLLAMA_MODEL=qwen2.5:0.5b`.
- **Isha changes:** Added `ensure_dev_env` instructions, `demo` environment label, Python `secrets.token_hex(32)` key-gen guidance, `DEV_STUDENT_PASSWORD`/`DEV_TEACHER_PASSWORD`/`DEV_REVIEWER_PASSWORD`/`DEV_ADMIN_PASSWORD` placeholders, and changed default `DATABASE_URL` to `data/demo/edunavika_final_rc.db`.
- **Resolution:**
  - Preserved incoming cross-platform default `DATABASE_URL=sqlite:///./data/edunavika_runtime.db` while documenting that `run_edunavika.bat` uses dedicated `data/demo/edunavika_final_rc.db` and production requires PostgreSQL.
  - Preserved incoming port `3001` CORS origins, `EDUNAVIKA_LOCAL_MODEL_PATH`, and `EDUNAVIKA_OLLAMA_MODEL`.
  - Integrated Isha's `ensure_dev_env` guidance, cross-platform copy commands (Windows & macOS/Linux), and empty `DEV_*_PASSWORD` placeholders.
  - Added `TRUSTED_PROXIES=[]` and `AUTH_RATE_LIMIT_*` defaults matching `backend/app/core/config.py` verbatim.
  - Zero real credentials or secrets included.

### B. `backend/app/core/config.py`
- **Incoming changes:** Added `PureWindowsPath` guard in `_PROTECTED_DB_FILENAMES`, port `3001` in `_DEV_DEFAULT_CORS_ORIGINS`, and relative-to-`_REPO_ROOT` resolution for `EDUNAVIKA_LOCAL_MODEL_PATH`.
- **Isha changes:** Added `TRUSTED_PROXIES` and `AUTH_RATE_LIMIT_WINDOW_SECONDS`, `AUTH_RATE_LIMIT_LOGIN_ACCOUNT`, `AUTH_RATE_LIMIT_LOGIN_IP`, `AUTH_RATE_LIMIT_REGISTER_ACCOUNT`, `AUTH_RATE_LIMIT_REGISTER_IP`, `AUTH_RATE_LIMIT_RESET_ACCOUNT`, `AUTH_RATE_LIMIT_RESET_IP`.
- **Resolution:** Orthogonal merge keeping all incoming runtime/portability/protected-DB changes and all Isha trusted-proxy and rate-limiting settings with zero duplicates or contradictions.

### C. `frontend/src/routes/router.ts`
- **Incoming changes:** Added sidebar collapse persistence, mobile drawer and backdrop controls, collapsible nav groups, per-user `data-text-size` preference restoration/reset, `resetGlobalSearchCache()`, and offline connectivity banner/listeners.
- **Isha changes:** Converted `btnLogout.onclick` to `async` with `await authService.logout()` before navigating to `'login'`.
- **Resolution:** Preserved all incoming navigation, responsive drawer, search reset, text-size reset, and connectivity UI code; converted `btnLogout.onclick` to `async` calling `await authService.logout()` before `navigate('login')`. Verified `router.ts:433` is the sole caller of `authService.logout()` in `frontend/src/`.

### D. `frontend/src/services/api.ts`
- **Incoming changes:** Imported and called `markBackendReachable()` / `markBackendUnreachable()` from `./connectivityService`.
- **Isha changes:** Changed `if (resp.status === 401)` to `if (resp.status === 401 || resp.status === 403)` inside `tryRefreshAccessToken()`.
- **Backend contract audit (`backend/app/api/v1/endpoints/auth.py`):**
  - `POST /api/v1/auth/refresh` returns **HTTP 401** when `AuthenticationService.rotate()` rejects an expired/invalid/replayed refresh token.
  - `_csrf(request, db)` returns **HTTP 403** for 5 specific details:
    - `"CSRF origin validation failed."`
    - `"CSRF token missing."`
    - `"CSRF validation failed."`
    - `"Authentication session required for CSRF validation."`
    - `"CSRF session binding validation failed."`
  - Standard API endpoints return **HTTP 403** for insufficient permissions / RBAC / forbidden resource access and must NOT clear auth tokens.
- **Resolution:**
  - Preserved all incoming connectivity hooks (`markBackendReachable` / `markBackendUnreachable`).
  - Rejected blanket `resp.status === 403` clearing.
  - Added `REFRESH_SESSION_INVALID_403_DETAILS` containing only the 4 explicit session-binding/missing/invalid CSRF failure strings (`"Authentication session required for CSRF validation."`, `"CSRF session binding validation failed."`, `"CSRF token missing."`, `"CSRF validation failed."`).
  - Excluded `"CSRF origin validation failed."` and arbitrary proxy/WAF/RBAC HTTP 403 responses from clearing stored auth.
  - Updated `refreshPromise` to return `{ token: string | null; authExpired: boolean }` so concurrent callers share exact expiry state and transient network failures or non-auth 403/5xx responses never wipe stored auth tokens.

## 2. Non-Overlapping Tracked Files (11 Integrated)

All 11 non-overlapping tracked modified files were checked for semantic compatibility against incoming code and integrated from the verified backup:

| File | Semantic Compatibility Check | Disposition |
|---|---|---|
| `backend/app/api/v1/endpoints/auth.py` | Uses `settings.TRUSTED_PROXIES`, `settings.AUTH_RATE_LIMIT_*`, `allow_auth_attempt()`, 12-char `change_password` + `token_version` bump + `revoke_all()` | Integrated unchanged |
| `backend/app/services/authentication_service.py` | Compatible with incoming `AuthRateLimit` (`window_started_at` + unique constraint verified) | Integrated unchanged |
| `frontend/src/services/authService.ts` | Preserves `admin`/`reviewer`/`teacher` role verbatim; async deduped `logout()` matches reconciled `router.ts` | Integrated unchanged |
| `backend/app/ingestion/content_eligibility.py` | Adds fail-closed section-role eligibility gates referencing `section_role_classifier.py` | Integrated unchanged |
| `backend/app/retrieval/dense.py` | Optional `enforce_explanation_eligibility: bool = False` (backward-compatible) | Integrated unchanged |
| `backend/app/retrieval/hybrid.py` | Optional `enforce_explanation_eligibility: bool = False` (backward-compatible) | Integrated unchanged |
| `backend/app/retrieval/lexical/bm25.py` | Optional `enforce_explanation_eligibility: bool = False` (backward-compatible) | Integrated unchanged |
| `backend/app/retrieval/service.py` | Optional `enforce_explanation_eligibility: bool = False` + `retrieve_textbook_explanations()` | Integrated unchanged |
| `backend/app/services/textbook_rag_service.py` | Optional `enforce_section_role_eligibility: bool = False` + `retrieve_for_explanation()` + provenance metadata | Integrated unchanged |
| `run_edunavika.bat` | Protected DB guards + `ensure_dev_env` + `init_dev_db` | Integrated unchanged |
| `data/processed/reports/ce2_pilot_std11_physics_p1_report.json` | Updated `textbook_id` UUID | Preserved research artifact |

## 3. Conflict Marker Scan

- Files scanned across `D:\EduNavika_Integration` (`.py`, `.ts`, `.tsx`, `.js`, `.css`, `.html`, `.json`, `.bat`, `.sh`, `.ini`, `.toml`, `.example`): **0 conflict markers found**.
