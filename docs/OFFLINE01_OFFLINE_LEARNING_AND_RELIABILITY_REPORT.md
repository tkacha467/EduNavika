# OFFLINE-01: Offline Capabilities & Network-Interruption Resilience Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `490c8aa`  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **OFFLINE RESILIENCE & HONEST CONNECTIVITY VERIFIED — PWA/SW SYNC NOT IMPLEMENTED (LOCAL-HOST ARCHITECTURE)**

---

## 1. Architecture Audit & 4-State Capability Matrix

EduNavika runs a **local-host backend architecture** (FastAPI + SQLite + `NumpyVectorStore` + optional local Ollama/GGUF on `127.0.0.1`), **not** a browser-side Service Worker / IndexedDB offline-sync PWA (`sw.js`, `manifest.webmanifest`, `caches.open`, and `indexedDB` are absent).

| Condition | App Load & Navigation | Lessons, Practice & Revision | CBT Timing & Scoring | AI Tutor / RAG | Honest UI State |
|---|---|---|---|---|---|
| **1. Internet Unavailable + Local Backend Running** | Works locally (`127.0.0.1`); external Google Fonts gracefully fall back to system fonts | Works locally against SQLite | Authoritative local backend CBT works (`+4/-1`, recovery) | Deterministic grounded RAG works; local LLM works if Ollama/GGUF is active | Connected (`#connectivityBanner` hidden) |
| **2. Backend Unavailable (or Browser Offline)** | Current SPA shell remains in memory; page reload fails without SW | Unavailable (`ApiError` `0`/`408`); unsaved answers stay on screen | Server-authoritative save/submit paused; `localStorage` session ID preserved for recovery | Unavailable | `#connectivityBanner` (`is-bad` / `is-warn`) + `Retry Connection` |
| **3. Local LLM Unavailable + Backend Running** | Works | Works | Works | Deterministic textbook-grounded RAG (`DETERMINISTIC_GROUNDED`); `MODEL_UNAVAILABLE` disclosed | Honest `<details>` disclosure; zero fabricated AI replies |
| **4. Fully Connected** | Full SPA + assets | Full API access | Full authoritative CBT | Local generative or deterministic RAG | Connected (`#connectivityBanner` hidden) |

---

## 2. Defects Found & Fixed

1. **Missing Live Connectivity & Backend-Reachability Detection (`connectivityService.ts`, `api.ts`, `AppShell.ts`, `router.ts`, `main.css`):**
   - *Before:* No `navigator.onLine` / `online` / `offline` listeners or global backend-unreachable banner existed; network drops (`status === 0` or `408`) gave no persistent recovery UI.
   - *Fix:* Added `connectivityService.ts` tracking `online`, `offline`, `backend_unreachable`, and `reconnecting`, wired `markBackendReachable()` / `markBackendUnreachable()` in `api.ts`, and rendered `#connectivityBanner` with `#btnRetryConnectivity` (`checkBackendHealth()` -> `/health`) inside `AppShell.ts`.
2. **Global Search Hierarchy Cache Leakage Across Logout (`GlobalSearch.ts`, `router.ts`):**
   - *Before:* `cachedHierarchy` and `hierarchyLoadAttempted` persisted in module scope across logout/account switches.
   - *Fix:* Added `resetGlobalSearchCache()` and invoked it inside `#btnAppLogout`.

---

## 3. Live Browser & Regression Evidence

- **Live Playwright Network-Interruption Suite (`artifacts/offline_01/verify_offline01.py`):** **`OFFLINE01_LIVE_VERIFICATION_PASSED`**
  - `banner_hidden_when_online`: `true`
  - `offline_banner_visible`: `true` (`ctx.set_offline(True)` triggers `#connectivityBanner` with `"You are offline."`)
  - `recovered_banner_hidden`: `true` (`ctx.set_offline(False)` auto-verifies `/health` and clears banner)
  - `backend_unreachable_banner_visible`: `true` (aborted `/api/v1/adaptive/**` shows `is-warn` `"Cannot reach the EduNavika server"`)
  - `retry_recovered_online`: `true` (`#btnRetryConnectivity` recovers once route is unblocked)
  - `page_errors`: `[]`
- **Frontend Regression & Build:**
  - `tsc --noEmit`: `0` errors
  - `vitest run`: **30 test files passed, 140 tests passed, 0 failed** (`1.52 s`, includes new `offline01Reliability.test.ts`)
  - `vite build`: **802 ms** (`main-C0O6Q91Q.js 664.27 kB` / gzip `166.12 kB`; `main-LikuMQNP.css 69.72 kB` / gzip `13.95 kB`)
- **Full-Stack Playwright E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 4. Security Findings & Architecture Gaps
- **Logout Hygiene:** `ExamWorkspace` active session key, `GlobalSearch` hierarchy cache, `CopilotDrawer` state, and `StudentViews` caches are all cleared on logout; `localStorage` preferences are scoped per `user.id`.
- **Architecture Gap (Not Invented):** Browser-side Service Worker (`sw.js`), PWA manifest, and IndexedDB background sync queue are not implemented; full offline page reloads without a running local FastAPI/Vite host require a dedicated PWA sprint if desired later.
- **Open Blockers:** `pillow==13.0.0` (`CVE-2026-137940`) and Isha's canonical curriculum database handoff (`INT-01`).
