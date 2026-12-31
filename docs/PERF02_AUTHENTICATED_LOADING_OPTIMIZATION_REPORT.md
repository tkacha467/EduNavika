# PERF-02: Authenticated Loading & Login-to-Dashboard Optimization Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `861546b` (PERF-01)  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **LOGIN-TO-DASHBOARD REGRESSION ELIMINATED WHILE PRESERVING LANDING GAINS**

---

## 1. Root Cause & Implemented Improvements

In PERF-01, deferring `router.js` (`578.04 kB` / `143.63 kB` gzip) off `#/landing` cut initial Landing JS transferred by 94.8% (`167,488 B` → `8,722 B`), but shifted that one-time chunk download onto `#btnLoginSubmit`, raising throttled mobile `Login → Dashboard` from `848.2 ms` to `1,849.2 ms`.

1. **Controlled Login-Intent Prefetch (`utils/nav.ts`, `main.ts`, `Login.ts`):**
   - Added `registerAuthPrefetch()`, `isDataSaverOrSlowConnection()`, and `prefetchAuthenticatedShell()` in `utils/nav.ts`.
   - On `#/login` (never on `#/landing`), `Login.ts` triggers `prefetchAuthenticatedShell()` on email/password field `focus` or `requestIdleCallback` so `router.js` downloads in parallel with credential entry and `/auth/login`.
   - Explicitly skips prefetching when `navigator.connection.saveData === true` or `effectiveType` is `slow-2g` or `2g`.
2. **Chunk-Load Error Recovery & Stale Async Navigation Guards (`main.ts`, `router.ts`):**
   - Added `activeBootNavToken` in `main.ts` and `activeAsyncRouteToken` in `router.ts` so superseded async navigations abort cleanly without overwriting newer routes.
   - Added `renderChunkRetryCard()` in `main.ts` and retry buttons on `review1`, `teacher/review`, and `teacher/research-adaptive` chunk failures.
3. **Preserved Synchronous `ROUTES` Compatibility:**
   - Kept synchronous `ROUTES` map in `router.ts` so all existing unit tests (`frontend.test.ts`, etc.) continue passing unchanged.

---

## 2. Measured Runtime Comparison (3-Run Medians, `vite preview` + Isolated FastAPI)

### 2.1 Throttled Mobile (`390x844`, Fast 3G ~1.6 Mbps / 150 ms RTT + 4× CPU)
| Metric | Pre-Split Baseline | PERF-01 (No Prefetch) | PERF-02 (Login Prefetch) | PERF-02 vs PERF-01 |
|---|---:|---:|---:|---:|
| Landing JS Transferred | `167,488 B` | `8,722 B` | **`9,160 B`** | -94.5% vs Pre-Split |
| Landing FCP | `1,440.0 ms` | `808.0 ms` | **`808.0 ms`** | **Preserved (-43.9% vs Pre-Split)** |
| Landing DCL | `1,249.2 ms` | `453.9 ms` | **`458.6 ms`** | **Preserved (-63.3% vs Pre-Split)** |
| Landing Networkidle | `2,329.5 ms` | `1,832.8 ms` | **`1,847.5 ms`** | **Preserved (-20.7% vs Pre-Split)** |
| **Login → Dashboard** | `848.2 ms` | `1,849.2 ms` | **`856.9 ms`** | **-53.7% (-992.3 ms)** |
| Route → Learning | `221.9 ms` | `280.7 ms` | **`214.9 ms`** | **-23.4%** |
| Route → Practice | `230.8 ms` | `232.6 ms` | **`224.9 ms`** | **-3.3%** |

### 2.2 Normal Desktop (`1440x900`)
| Metric | Pre-Split Baseline | PERF-01 | PERF-02 |
|---|---:|---:|---:|
| Landing Total Asset Bytes | `181,738 B` | `21,865 B` | **`22,303 B`** |
| Landing FCP | `288.0 ms` | `268.0 ms` | **`268.0 ms`** |
| Login → Dashboard | `817.9 ms` | `819.3 ms` | **`815.7 ms`** |
| JS Heap | `4.37 MB` | `4.20 MB` | `4.35 MB` |

---

## 3. Regression, E2E & Protected DB Verification
- **TypeScript (`tsc --noEmit`):** `0` errors
- **Vitest (`vitest run --run`):** **32 test files passed, 144 tests passed, 0 failed** (`1.51 s`, includes new `perf02AuthLoading.test.ts`)
- **Vite Production Build (`vite build`):** `728 ms` (`main-C-NUHYRB.js 13.29 kB` / gzip `5.12 kB`; `Login-DfDFphx6.js 29.01 kB` / gzip `8.32 kB`; `router-BMtITrFQ.js 578.94 kB` / gzip `143.75 kB`)
- **Full-Stack Playwright E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 4. Trade-offs & Limitations
- **On `saveData` or `2g`/`slow-2g` connections:** Prefetching is intentionally disabled to respect user bandwidth, so `Login → Dashboard` falls back to on-demand `router.js` download (`~1.8 s` on Fast 3G).
- **Direct Authenticated Entry:** Deep-linking directly to `#/student/dashboard` while already authenticated skips `#/login` and fetches `router.js` immediately on boot.
- **Open Blockers:** `pillow==13.0.0` (`CVE-2026-137940`) and Isha's canonical curriculum database handoff (`INT-01`).
