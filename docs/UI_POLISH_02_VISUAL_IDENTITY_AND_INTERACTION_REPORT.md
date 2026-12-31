# UI-POLISH-02: Visual Identity, Navigation, Settings, Search & AI Tutor Polish Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `f0ef54b`  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **PROFESSIONAL UI REFINEMENT VERIFIED AND PUBLISHED**

---

## 1. Summary of UI-POLISH-02 Improvements

1. **Expandable Sidebar Groups (`AppShell.ts`, `router.ts`, `main.css`):**
   - Converted multi-item sidebar groups (`Learn`, `Practice`, `Exams`, `Progress & Profile`, `Workspace`, `Academic`) into accessible expandable/collapsible `<button class="nav-group-toggle" aria-expanded="...">` controls.
   - Persisted group collapse states in `localStorage` (`edunavika_nav_groups_collapsed`), auto-expanded the group containing the active route, and kept collapsed-mode (`68px`) icons/tooltips visible.
2. **Topbar Decluttering (`AppShell.ts`, `main.css`):**
   - Removed the duplicate `.tb-offline-pill` ("On-Device • Offline Ready") from the topbar, freeing ~175 px so breadcrumbs (`Support > Settings`) and search (`"Search topics, subjects, assessments..."`) display without truncation on desktop.
   - Preserved `#topbarExamSelect`, `#topbarLangSelect`, `#btnAIPulse`, notifications, `#topProfile`, and `#btnAppLogout`.
3. **Global Search Scope & Copy (`GlobalSearch.ts`):**
   - Updated `All Subjects` and `SUBJECT_ALIASES` to strictly reflect Class 11–12 Physics, Chemistry, Mathematics, and Biology (removing retired Std 10 `eng`/`sst` aliases), and replaced `"On-Device AI"` badge copy with `"AI Tutor"` / `"Get a textbook-grounded Class 11–12 Science explanation"`.
4. **Settings Persistence & Honest Security Controls (`StudentViews.ts`, `main.css`):**
   - Consolidated Settings into a balanced 4-card `.settings-grid` (`Academic & Exam Scope`, `Notifications`, `Study & Display Preferences`, `Account & Security`).
   - Persisted notification toggles (`edunavika_notif_prefs`), study preferences (`edunavika_study_prefs`), and text size (`edunavika_text_size` -> `html[data-text-size="large"]`) in `localStorage`.
   - Wired `Change Password` to the real backend-backed `window.openChangePasswordModal()`, wired `Sign Out` to `#btnAppLogout`, and removed fake password-reset / all-device sign-out toast buttons.
5. **AI Tutor & Copilot Polish (`StudentViews.ts`, `CopilotDrawer.ts`, `common.ts`):**
   - Distinguished contextual topic suggestions (when a lesson topic is active in `learningWorkspaceState`) from general Class 11–12 Science subject-specific suggestions (Physics, Chemistry, Mathematics, Biology) when no topic is selected.
   - Replaced raw engineering header pills (`DETERMINISTIC_GROUNDED`, `MODEL_UNAVAILABLE`) in `CopilotDrawer.ts` with `"Textbook-Grounded"` / `"Limited Evidence"` while preserving `data-provider-status`, `data-model-status`, and `<details>Source mode details</details>`.
   - Added `Escape`-to-close and trigger focus restoration in `openDrawer()` / `closeOverlay()` (`ai_tutor_esc_closed: true`).
6. **Focus Accessibility (`main.css`):**
   - Added consistent `:focus-visible` outlines across interactive controls and accessible `.settings-switch` toggles.

---

## 2. Visual & Functional Verification

- **Before/After Screenshots (`artifacts/ui_polish_02/`):**
  - `before/` & `after/`: `01_dashboard_1440.png`, `02_search_1440.png`, `03_ai_tutor_1440.png`, `04_settings_1440.png`, `05_collapsed_1440.png`, `06_mobile_375_dashboard.png`, `07_mobile_375_drawer.png`.
- **20-Viewport + 200% Zoom Sweep (`artifacts/ui_polish_02/after/metrics.json`):**
  - `overflow_count: 0` across all `14` standard + `6` intermediate viewports, `zoom_200_overflowX: false` (`640x400`), `page_errors: []`, `ai_tutor_esc_closed: true`.
- **Frontend Checks:**
  - `tsc --noEmit`: `0` errors
  - `vitest run`: **28 test files passed, 136 tests passed, 0 failed** (`732 ms`, includes new `uiPolish02IdentityAndInteractions.test.ts`)
  - `vite build`: **420 ms** (`main-Qmt9IdJY.js 660.69 kB` / gzip `164.97 kB`; `main-x9T63iyR.css 69.22 kB` / gzip `13.82 kB`)
- **Full-Stack Playwright E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`** (`BROWSER_CBT_STATUSES: {'start': 200, 'save': 200, 'recover': 200, 'savedCount': 1, 'submit': 200, 'score': 4}`).
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 3. Known Limitations & Remaining Blockers
- `pillow==13.0.0` (`CVE-2026-137940`) remains unsuppressed (`Fix Versions: none` on PyPI).
- Multi-device session revocation and self-service password-reset email links require institutional/backend support beyond the current local API surface.
- Live curriculum & PYQ integration (`INT-01`) awaits Isha's canonical Class 11–12 database handoff.
