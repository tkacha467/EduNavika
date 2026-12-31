# EduNavika UI Defect Register (UI-01)

**Branch:** `feat/edunavika-ui-integration` (from `fb7e674`)  
**Inspection Tooling:** `artifacts/ui01/inspect_ui.py` (isolated ports `8002`/`3002`, disposable Alembic-migrated SQLite DB)  
**Scope:** Actual UI defect reproduction, root-cause identification, remediation, and multi-viewport verification (`320x568` to `2560x1440`).

---

## Defect Summary

| ID | Severity | Title | Affected Viewports | Root Cause | Fix & Location | Status |
|---|---|---|---|---|---|---|
| `UI-01-D01` | P0 | `Review 1 Showcase` floating link overlap & navigation clutter | `320x568`, `375x667`, Desktop | `.side-r1-link` overlapped hero card above bottom nav on mobile; `Review 1 Showcase` also appeared in landing header/hero and top of `.login-form` | Removed `.side-r1-link` from student sidebar (`AppShell.ts`), removed from `LandingView.ts` header/hero and `Login.ts` top header; kept `#/review1` route & landing footer link; hid `.side-r1-link` at `<=640px` (`main.css`) | **Verified** |
| `UI-01-D02` | P0 | `.exam-scope-banner` clips `"626 Topics"` pill off-screen | `320x568`, `375x667` | `.exam-scope-banner` and `.exam-scope-banner > div` lacked `flex-wrap: wrap` and `min-width: 0` | Added `flex-wrap: wrap; gap: 8px; min-width: 0` to `.card-h, .flex-b, .exam-scope-banner, .exam-scope-banner > div` (`main.css`) | **Verified** |
| `UI-01-D03` | P1 | Mobile topbar overcrowding & desktop topbar 2-line wrapping | `320x568`–`640px`, `1280px`–`1440px` | `.tb-exam-wrap`, `.tb-lang-wrap`, and `.tb-offline-pill` remained visible at `<=640px`; `.tb-ai` wrapped onto 2 lines; `.crumb` lacked ellipsis truncation | Hid `.tb-exam-wrap`, `.tb-lang-wrap`, `.tb-offline-pill` at `<=640px`; added `.tb-ai { white-space: nowrap; }` and `.crumb { text-overflow: ellipsis; }` (`main.css`) | **Verified** |
| `UI-01-D04` | P1 | Mobile bottom navigation touch-target & safe-area gaps | `320x568`–`640px` | `.mobile-bottom-nav` lacked explicit `--bnav-h`, `env(safe-area-inset-bottom)` handling, and `>=44px` touch targets; labels were not aligned to core student tasks | Added `--bnav-h: 60px`, safe-area padding, and `>=44px` touch targets (`main.css`); updated bottom nav to `Home \| Learn \| Practice \| Revise \| More` (`AppShell.ts`) | **Verified** |
| `UI-01-D05` | P1 | Technical IA & raw ML status jargon in Student Home | All viewports | Student `NAV` lacked clear task grouping; desktop `.rail` displayed `Grounded Intelligence Status` with `MODEL_UNAVAILABLE` badge | Grouped student `NAV` into `Home`, `Learn`, `Practice`, `Revise`, `Exams`, `Progress & Profile` (`AppShell.ts`); replaced `.rail` status card with `Today's Study Focus` (`StudentViews.ts`) | **Verified** |
| `UI-01-D06` | P2 | Landing page academic showcase presentation | Desktop & Mobile | Landing header and hero presented multiple competing CTAs and technical project phrasing | Simplified `LandingView.ts` header (`Sign In`, `Get Started`), hero copy, and `Simple Daily Study Flow` | **Verified** |
| `UI-01-D07` | P2 | Wide data tables risk horizontal page overflow | `<=768px` | Tables lacked a dedicated horizontal scroll wrapper | Added `.table-wrap` horizontal scroll container (`main.css`) | **Verified** |
| `UI-01-D08` | P2 | Ad-hoc z-index layering across shell elements | All viewports | Topbar, sidebar, FAB, bottom nav, and modal lacked centralized z-index tokens | Added `--z-topbar: 60`, `--z-sidebar: 70`, `--z-fab: 80`, `--z-bnav: 90`, `--z-modal: 1000` (`main.css`) | **Verified** |

---

## Visual Evidence Locations

- Before-fix captures (`artifacts/ui01/before/`):
  - `desktop_landing_1440.png`
  - `mobile_landing_375.png`
  - `mobile_login_375.png`
  - `desktop_student_dashboard_1440.png`
  - `mobile_student_dashboard_375.png`
  - `mobile_student_dashboard_320.png`
  - `mobile_student_learning_375.png`
  - `mobile_student_knowledge_375.png`
- After-fix captures (`artifacts/ui01/after/`):
  - Matching screenshots across `1440x900`, `375x667`, `320x568`, plus automated viewport checks across `360x800`, `390x844`, `430x932`, `600x960`, `768x1024`, `820x1180`, `1024x768`, `1280x800`, `1920x1080`, `2560x1440` (`overflowX: False`, `topbarOverflow: False`, `CONSOLE_ERRORS: 0`).

---

## UI-07–UI-12 Closure Status (2026-12-31)

- All `UI-01-D01` through `UI-01-D08` defects remain **Verified** across `UI-07` (CBT), `UI-08` (Analytics & Mistake Review), `UI-09` (AI Tutor & Copilot), `UI-10` (Teacher Workspace), `UI-11` (Admin & Academic Verification), and `UI-12` (Final Frontend Acceptance).
- `UI-12` automated validation (`artifacts/ui12/accept_ui12.py`) confirmed `0` horizontal overflows, `0` topbar overflows, and `0` browser console/page errors across all `14` responsive viewports (`320x568`–`2560x1440`) and `200%` zoom (`640x400`), with `131/131` Vitest tests, `0` TypeScript errors, and `browser_e2e_suite.py` passing.
- Final UI workstream verdict: **FRONTEND ENGINEERING ACCEPTED — PRODUCT INTEGRATION PENDING** (awaiting Isha's canonical Class 11–12 curriculum & PYQ database handoff for `INT-01`).
