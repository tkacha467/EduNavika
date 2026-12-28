# UI-FIX-03 — Authentication Lifecycle Correction Report

**Date:** 2026-12-28  
**Branch / Baseline:** `main` @ `13fa232` (under `K.3` engineering freeze)  
**Verdict:** `UI_FIX_03_AUTH_LIFECYCLE_VERIFIED`  
**Active Production Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`, `0` enrolled participants)

---

## 1. Root-Cause Trace (`main.ts → router.ts → ConceptLab.ts → chapterExamService.ts:272 → api.ts:97`)

1. **`frontend/src/services/authService.ts` (`isAuthenticated()` & `loadSession()`):**
   - `isAuthenticated()` previously returned `this.currentUser !== null` **without** verifying that `edunavika_token` existed in `localStorage`. Any stale `edunavika_user` entry without a bearer token caused `router.ts` to render protected routes (`ConceptLab`), which immediately fired `GET /api/v1/exams/concept-performance-map` without an `Authorization` header (`401 Unauthorized`).
2. **`frontend/src/services/api.ts` (`tryRefreshAccessToken()` & `request()`):**
   - When `401` occurred and `edunavika_csrf` was absent (or refresh failed), `tryRefreshAccessToken()` returned `null` without clearing in-memory `authService.currentUser` or notifying `router.ts` to redirect to `#/login`.
3. **`frontend/src/features/student/ConceptLab.ts` & `frontend/src/routes/router.ts`:**
   - Module-scoped `labTopicsLoaded` was never reset on logout, account switch, or auth expiration, and `loadConceptLab()` did not guard on `edunavika_token`.

---

## 2. Centralized Fixes Applied

- **`frontend/src/services/api.ts`:** Added `clearStoredAuthAndNotify()` (clears `edunavika_token` + `edunavika_user` and dispatches `edunavika:authExpired`) whenever refresh fails, `edunavika_csrf` is absent on `401`, or a `401` retry still fails. Deduplicated concurrent refreshes via shared `refreshPromise`.
- **`frontend/src/services/authService.ts`:** Updated `loadSession()` and `isAuthenticated()` to require both `currentUser` and `edunavika_token`, and wired `edunavika:authExpired` listener to clear `this.currentUser = null`.
- **`frontend/src/features/student/ConceptLab.ts`:** Added `resetConceptLabCache()` and `edunavika_token` guard in `loadConceptLab()`.
- **`frontend/src/routes/router.ts`:** Wired `resetConceptLabCache()` on logout, account switch (`lastActiveUserId !== nextUserId`), and `edunavika:authExpired` (redirecting cleanly to `#/login`).

---

## 3. Live Browser Verification on `http://127.0.0.1:3000` (`data/processed/reports/ui_fix_03_auth_lifecycle.json`)

Executed against the user's running `3000/8001` launcher:
- **Direct Unauthenticated Navigation (`#/student/concept-lab`):** Redirected cleanly to `#/landing` with **`0` `401`s** (`unauth_401s = []`).
- **Fresh Login → Concept Lab:** `GET /api/v1/exams/concept-performance-map` returned **`200`**, `has_sim = true`, **`0` `401`s**.
- **Page Refresh on Concept Lab:** Remained on `#/student/concept-lab` (`200`, `still_authenticated = true`).
- **Language Switching (`gu` → `en`):** **`0` `401`s**, **`0` duplicate refresh calls** (`refresh_call_count = 0`).
- **Logout & Account Switching:** Logout redirected to `#/login` and cleared `edunavika_token` and `edunavika_user` (`true`); switching to a second student account updated `localStorage.edunavika_user` cleanly.

---

## 4. Regression & Protected Database Verification

- **Frontend:** `84 passed` (`15` Vitest files), `tsc --noEmit` (`0` errors), `vite build` (`760ms`).
- **Protected Databases:** `edunavika.db`, `data/edunavika_runtime.db`, `ce3b_staging_reconstructed.db`, and `ce3b_staging_work.db` all verified `sha256_match: true`, `PRAGMA integrity_check: ok`.
