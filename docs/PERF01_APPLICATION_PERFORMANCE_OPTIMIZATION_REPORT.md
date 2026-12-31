# PERF-01: Application Performance Optimization Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `4b830fb`  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **ROUTE-LEVEL CODE SPLITTING & LISTENER HYGIENE VERIFIED AND PUBLISHED**

---

## 1. Identified Bottlenecks
1. **Monolithic Initial Bundle (`664.27 kB` / `166.12 kB` gzip):** `main.ts` statically imported `router.ts` and `review1.css`, which in turn statically imported `StudentViews.ts`, `TeacherViews.ts`, `ReviewerView.ts`, `ResearchAdaptiveDashboard.ts`, `Review1Showcase.ts`, and `AssessmentBuilder.ts`. Every visitor on `#/landing` or `#/login` downloaded all role workspaces upfront.
2. **Duplicate Listener Accumulation Across Route Transitions:**
   - `router.ts` (`bindShellInteractions()`) called `onConnectivityChange(updateBannerDom)` on every route navigation without unsubscribing the previous callback.
   - `GlobalSearch.ts` (`initGlobalSearch()`) called `document.addEventListener('click', ...)` on every route navigation without a one-time guard.

---

## 2. Implemented Optimizations
1. **Decoupled Navigator & Entry-Level Code Splitting (`utils/nav.ts`, `main.ts`, `Login.ts`, `LandingView.ts`):**
   - Extracted `navigateTo()` / `registerNavigator()` into `utils/nav.ts` so `LandingView.ts` and `Login.ts` no longer statically bundle `router.ts`.
   - `main.ts` now dynamically imports `LandingView`, `Login`, or `router.ts` on demand, and removes eager `review1.css` loading.
2. **Role & Optional Workspace Dynamic Imports (`router.ts`):**
   - Dynamically imported `Review1Showcase` (+ `review1.css`), `ReviewerView`, `ResearchAdaptiveDashboard`, and `AssessmentBuilder` (`window.openBuilder`), while preserving synchronous `ROUTES` compatibility for existing unit tests.
3. **Listener Leak Remediation (`router.ts`, `GlobalSearch.ts`):**
   - Added `unsubscribeConnectivity?.()` before `onConnectivityChange(updateBannerDom)` in `router.ts`.
   - Added `clickOutsideBound` guard in `GlobalSearch.ts`.

---

## 3. Production Build Chunk Composition (Before vs After)
- **Before (Single Monolithic Chunk):**
  - `main-C0O6Q91Q.js`: `664.27 kB` (`166.12 kB` gzip)
  - `main-LikuMQNP.css`: `69.72 kB` (`13.95 kB` gzip)
- **After (Code-Split Chunks):**
  - **Initial Entry JS (`main-D7AzNYwA.js`):** **`12.28 kB`** (`4.68 kB` gzip)
  - **Landing View JS (`LandingView-DJ5AhEzI.js`):** **`7.72 kB`** (`2.37 kB` gzip)
  - **Login View JS (`Login-DFBDPd9a.js`):** **`28.82 kB`** (`8.25 kB` gzip)
  - **Main CSS (`main-DNIcgbX7.css`):** **`62.99 kB`** (`12.84 kB` gzip)
  - **Lazy Role / Showcase Chunks:** `ResearchAdaptiveDashboard` (`2.41 kB`), `AssessmentBuilder` (`6.38 kB`), `Review1Showcase` (`12.63 kB` + `review1.css` `6.73 kB`), `ReviewerView` (`23.77 kB`)
  - **Authenticated Router (`router-YtwRxm7T.js`):** `578.04 kB` (`143.63 kB` gzip) — deferred until authenticated/showcase navigation.

---

## 4. Measured Runtime Comparison (`artifacts/perf_01/measure_perf.py`, 3-Run Medians, `vite preview` + Isolated FastAPI)

### 4.1 Normal Desktop (`1440x900`)
| Metric | Before Median | After Median | Change |
|---|---:|---:|---:|
| Landing JS Transferred | `167,488 B` | **`8,722 B`** | **-94.8%** |
| Landing CSS Transferred | `14,250 B` | **`13,143 B`** | **-7.8%** |
| Landing Total Asset Bytes | `181,738 B` | **`21,865 B`** | **-88.0%** |
| Landing FCP | `288.0 ms` | **`268.0 ms`** | **-6.9%** |
| Landing DCL | `201.1 ms` | **`186.7 ms`** | **-7.2%** |
| Landing Networkidle | `879.2 ms` | **`865.5 ms`** | **-1.6%** |
| Login → Dashboard | `817.9 ms` | `819.3 ms` | +0.2% |
| Route → Learning | `188.1 ms` | `187.5 ms` | -0.3% |
| Route → Practice | `182.7 ms` | `183.8 ms` | +0.6% |
| JS Heap | `4.37 MB` | **`4.20 MB`** | **-3.9%** |

### 4.2 Throttled Mobile (`390x844`, Fast 3G ~1.6 Mbps / 150 ms RTT + 4× CPU)
| Metric | Before Median | After Median | Change |
|---|---:|---:|---:|
| Landing FCP | `1,440.0 ms` | **`808.0 ms`** | **-43.9%** |
| Landing DCL | `1,249.2 ms` | **`453.9 ms`** | **-63.7%** |
| Landing Networkidle | `2,329.5 ms` | **`1,832.8 ms`** | **-21.3%** |
| Login → Dashboard | `848.2 ms` | `1,849.2 ms` | +118.0% *(deferred `router` chunk fetch)* |
| Route → Learning | `221.9 ms` | `280.7 ms` | +26.5% |
| Route → Practice | `230.8 ms` | `232.6 ms` | +0.8% |

*Trade-off note:* Deferring `router.js` (`143.63 kB` gzip) off the initial public Landing download cuts initial FCP by 43.9% and initial JS bytes by 94.8%, shifting that one-time chunk fetch to post-login navigation.

---

## 5. Regression, E2E & Protected DB Verification
- **TypeScript (`tsc --noEmit`):** `0` errors
- **Vitest (`vitest run --run`):** **31 test files passed, 142 tests passed, 0 failed** (`1.36 s`, includes new `perf01Optimization.test.ts`)
- **Vite Build (`vite build`):** Succeeded in `720 ms`
- **Full-Stack Playwright E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`
