# EduNavika — P0 Authentication & Authorization Audit Report

**Date:** 2026-12-30  
**Final Verdict:** **`AUTHENTICATION WORKING AND SECURE`** *(with launcher DB-seeding root cause and remaining hardening items documented below)*

> [!IMPORTANT]
> No protected or production database was modified, no existing users or passwords were changed, no secrets/tokens were printed, and no Git commits, pushes, resets, or stash modifications were made.

---

## 1. Current Authentication Architecture

- **Backend:** FastAPI (`/api/v1/auth/*` in `backend/app/api/v1/endpoints/auth.py`), `AuthenticationService` (`backend/app/services/authentication_service.py`), `security.py` (`HS256` JWT + `bcrypt`), persistent tables (`users`, `student_profiles`, `teacher_profiles`, `auth_sessions`, `password_reset_tokens`, `auth_rate_limits`).
- **Frontend:** TypeScript/Vite SPA (`frontend/src/features/auth/Login.ts`, `frontend/src/services/authService.ts`, `frontend/src/services/api.ts`, `frontend/src/routes/router.ts`).
- **Token lifecycle:**
  - Short-lived `access_token` (`15 min`, `HS256`, required claims: `exp`, `iat`, `sub`, `v`, `sid`).
  - `HttpOnly`, `SameSite=Lax`, path-scoped (`/api/v1/auth`) refresh cookie (`edunavika_refresh`, SHA-256 digested in `auth_sessions`, atomic rotation with replay/family revocation).
  - Double-submit + session-bound CSRF cookie/header (`edunavika_csrf` / `X-CSRF-Token`) enforced on `/refresh` and `/logout`.
  - Automatic silent refresh in `api.ts` on `401` for non-`/auth/` calls.

---

## 2. Exact Root Cause of Login & Onboarding Failures (Reproduced Live)

| # | Severity | Root Cause | Exact Evidence |
|---|---|---|---|
| **1** | **P0 (Primary Entry Failure)** | `run_edunavika.bat` launches against `data/demo/edunavika_final_rc.db`, which is **completely empty** (`users: 0`, `standards: 0`, `student_profiles: 0`, `teacher_profiles: 0`). | Login fails with `401` because no user accounts exist. Register succeeds (`201`) and auto-logs in (`200`), then Onboarding (`POST /api/v1/auth/profile/standard`) **hard-fails with `422`: `"Standard 11 is not active in this environment."`** because `standards` has `0` rows. Meanwhile, `data/edunavika_runtime.db` holds `users: 3` (`2` STUDENT, `1` TEACHER, all `$2b$` bcrypt) and `standards: 3` (10, 11, 12). |
| **2** | **P1 (Frontend Role Collapse)** | `frontend/src/services/authService.ts` collapsed `'reviewer'` and `'admin'` backend roles into `'teacher'`. | Broke `router.ts` reviewer guard (`role === 'reviewer'`) and routed reviewers to `teacher/dashboard` instead of `teacher/review`. **FIXED in this audit.** |
| **3** | **P1 (Session Revocation & Policy Gap)** | `POST /api/v1/auth/change-password` allowed **8-char minimum** (inconsistent with 12-char `register` & frontend policy) and **did not increment `token_version` or revoke active sessions** on password change. | Compromised JWTs/refresh cookies stayed valid after password change. **FIXED in this audit.** |
| **4** | **P1 (Config / Empty Secret Risk)** | `D:\EduNavika\.env` does not exist and `Settings.SECRET_KEY` defaults to `""`. | Production rejects empty `SECRET_KEY`, but starting `uvicorn` directly in dev/demo without `run_edunavika.bat` signs JWTs with `""`. `run_edunavika.bat` generates a fresh random `SECRET_KEY` per launch (invalidating stored JWTs across restarts). |
| **5** | **P2 (Rate-Limit Scope)** | `AuthenticationService.allow()` keys only by `(scope, email)` (`5` attempts / `5` min) with no IP dimension; `.with_for_update()` is a no-op on SQLite. | Enables temporary 5-minute account-lockout DoS against a known email address. |

---

## 3. Frontend ↔ Backend API Mapping

| Flow | Frontend Call | Backend Endpoint | Auth / CSRF | Result |
|---|---|---|---|---|
| Register | `authService.register()` | `POST /api/v1/auth/register` | Public | `201` (new), `400` (dup/invalid), `422` (Std 10 rejected) |
| Login | `authService.login()` | `POST /api/v1/auth/login` | Public | `200` + JWT + cookies; `401` generic on bad/unknown/inactive |
| Onboarding Std | `Login.ts` → `request()` | `POST /api/v1/auth/profile/standard` | Bearer JWT | `200` (Std 11/12 active); `422` (if `standards` table empty or Std 10) |
| Current User | — | `GET /api/v1/auth/me` | Bearer JWT | `200` (`id`, `name`, `email`, `role`) |
| Silent Refresh | `api.ts` | `POST /api/v1/auth/refresh` | Refresh cookie + CSRF | `200` rotated pair; `401` on revoked/replay |
| Logout | `authService.logout()` | `POST /api/v1/auth/logout` | Refresh cookie + CSRF | `200`, revokes session family in DB |
| Logout All | — | `POST /api/v1/auth/logout-all` | Bearer JWT | `200`, bumps `token_version` + revokes all |
| Change Password | `authService.changePassword()` | `POST /api/v1/auth/change-password` | Bearer JWT + ownership | `200`, enforces `>= 12` chars, bumps `token_version` + revokes sessions |
| Forgot Password | `authService.forgotPassword()` | `POST /api/v1/auth/forgot-password` | Public | `200` generic anti-enumeration message (no token leaked) |
| Reset Password | `authService.resetPassword()` | `POST /api/v1/auth/reset-password` | Single-use hashed token | `200` atomic consume + `token_version++` + revoke all |

---

## 4. Security & Authorization Controls Verified

- **Password hashing:** `bcrypt` (`$2b$`) with per-user salt (`3/3` users in `edunavika_runtime.db`). Zero plaintext passwords.
- **Anti-enumeration:** Identical `401` message for unknown email and wrong password; generic `400` on duplicate registration; generic `200` on forgot-password.
- **Session & token validation:** Strict `exp`, `sub`, `v` (`token_version`), and `sid` (`AuthSession.id`) DB check on every authenticated request; disabled users rejected with `401`.
- **RBAC:** `get_current_reviewer()`, `get_current_teacher()`, `get_current_admin()` enforced server-side (`student` → `/api/v1/academic-review/queue` returns **`403`**).
- **Horizontal isolation:** `verify_student_ownership()` / `resolve_authorized_student_id()` prevent IDOR; `verify_teacher_cohort_access()` default-denies un-enrolled students.
- **Rate limiting:** Verified live — 6th login attempt returns **`429`**.

---

## 5. Surgical Corrections Applied

1. **`frontend/src/services/authService.ts`:** Preserved exact backend roles (`'student' | 'teacher' | 'reviewer' | 'admin'`) instead of collapsing `'reviewer'` and `'admin'` into `'teacher'`.
2. **`backend/app/api/v1/endpoints/auth.py`:** Updated `change_password()` to enforce `>= 12` character minimum, increment `current_user.token_version`, and call `AuthenticationService(db).revoke_all(current_user.id)`.
3. **`backend/tests/test_p0_auth_audit_regression.py`:** Added focused isolated-DB regression suite covering registration, duplicates, invalid/G10 inputs, anti-enumeration, disabled accounts, expired/invalid/missing tokens, logout revocation, RBAC matrix, and password-change session revocation.

---

## 6. Test Results

- **Backend existing suites (`test_real_http_auth_integration.py`, `test_pr03a_product_scope_and_auth.py`, `test_security_and_curriculum_access.py`):** **`16 passed`** (`0` failed).
- **Backend new suite (`test_p0_auth_audit_regression.py`):** **`4 passed`** (`0` failed) — including strict least-privilege confirmation that `/api/v1/academic-review/queue` allows `REVIEWER`/`ADMIN` (`200`) and rejects both `STUDENT` (`403`) and `TEACHER` (`403`).
- **Frontend (`npx tsc --noEmit` + `npx vitest run src/tests/frontend.test.ts`):** **`25 passed (25)`**, TypeScript `0` errors.
- **Ruff (`test_p0_auth_audit_regression.py`):** `All checks passed!`.

---

## 7. Remaining Risks & Recommended Next Steps (Require Owner Choice)

1. **Launcher DB seeding (`run_edunavika.bat`):** Either point `run_edunavika.bat` to a properly seeded isolated dev clone containing `Standard 11` & `Standard 12` (never overwriting protected `edunavika_runtime.db`), or run an explicit idempotent `Standard 11/12` + dev-account seed script against `data/demo/edunavika_final_rc.db`.
2. **Non-production `SECRET_KEY`:** Require a persistent local `.env` `SECRET_KEY` (git-ignored) so direct `uvicorn` starts never sign JWTs with `""` and `run_edunavika.bat` restarts don't invalidate active sessions.
3. **Frontend `logout()` ordering:** Consider awaiting `/auth/logout` before clearing local state when online, with local cleanup in `finally`.
4. **Rate-limit keying:** Add `(scope, ip, email)` composite keying in a future hardening pass to prevent email-only lockout DoS.
5. **Password policy alignment:** Align `AuthenticationService.reset_password_atomic()` backend minimum from `8` to `12` chars to match `register`, `change-password`, and frontend validation.

## 8. Protected Database Checksums (Verified Unchanged)

- `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `D:\EduNavika\data\edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `D:\EduNavika\data\ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
