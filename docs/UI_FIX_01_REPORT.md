# UI-FIX-01 — Localization, Responsiveness & Runtime Correction Report

**Date:** 2026-12-28  
**Branch / Baseline:** `main` @ `13fa232` (under `K.3` engineering freeze)  
**Verdict:** `UI_FIX_01_VERIFIED`  
**Active Production Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`, `0` enrolled participants)

---

## 1. Runtime & Launcher Synchronization (`3000` vs `3013`)

- **Observed Listening Ports:** `127.0.0.1:8001` (backend) and `127.0.0.1:3000` (frontend) were running from `run_edunavika.bat`, while `scripts/run_release_candidate.ps1` uses `8013` / `3013`.
- **Root-Cause Fix (`run_edunavika.bat`):** Updated `run_edunavika.bat` from obsolete `GSEB Standard 10` / `data\edunavika_runtime.db` to `Standard 11-12 Science, JEE Main, JEE Advanced & NEET UG Platform` targeting `data\demo\edunavika_final_rc.db` (`ENV=demo`, `ALLOW_DEV_DEMO_FIXTURES=true`), matching `scripts/run_release_candidate.ps1` without modifying protected `data/edunavika_runtime.db`.
- **Placeholder Check:** `0` active `- Topic <N>` placeholder topics in `edunavika_final_rc.db`.

---

## 2. i18n Completion & `401` Language API Fix

- **Root Cause (`frontend/src/utils/i18n.ts`):** `syncLanguageToBackend()` previously sent `PUT /api/v1/students/{id}/language` **without** an `Authorization: Bearer` header (and even for `TEACHER`/`REVIEWER` accounts), triggering `401 Unauthorized` on every language change.
  - **Fix:** Added `edunavika_token` check, `Authorization: Bearer ${token}` header, `credentials: 'include'`, and `STUDENT`-only role guard.
- **Root Cause (`frontend/src/utils/i18n.ts` & `frontend/src/layouts/AppShell.ts`):** `5` student nav items (`Concept Lab`, `Knowledge Checkpoints`, `Previous-Year Papers`, `Mock Tests`, `Mistake Notebook`), all `NAV` group titles, Teacher nav items, `Review 1 Showcase`, `Skip to main content`, `Faculty`/`Science`/`Class 11–12` badges, and `mobile-bottom-nav` labels were hardcoded in English.
  - **Fix:** Added complete `en`, `hi`, and `gu` translations in `i18n.ts` and wired `AppShell.ts` through `t(...)`.

---

## 3. Responsive CSS & PCM/PCB Syllabus Filtering

- **Root Cause (`frontend/src/styles/main.css`):** `@media(max-width:640px)` and `@media(max-width:400px)` set `.tb-lang-wrap { display: none !important }`, hiding `#topbarLangSelect` completely on mobile (`topbar_lang_visible_at_360 = false`).
  - **Fix:** Removed `display: none !important` from `.tb-lang-wrap`, applied compact topbar sizing (`max-width: 64px`–`74px` for language select, `86px`–`104px` for exam select, `.crumb { display: none }` at `<= 480px`), keeping `#topbarLangSelect` visible and unclipped from `320px` to `1440px`.
- **Root Cause (`frontend/src/features/student/StudentViews.ts`):** `loadCurriculumHierarchy` did not filter subjects using `EXAM_SUBJECT_ELIGIBILITY`.
  - **Fix:** Filtered `hierarchyState.data.subjects` via `EXAM_SUBJECT_ELIGIBILITY[getSelectedExam()]` (`JEE_MAIN`/`JEE_ADVANCED` → PCM excluding Biology; `NEET_UG` → PCB excluding Mathematics).

---

## 4. Before / After Browser Verification & Regression Evidence

| Check | Before (`uifix01_before_audit.py`) | After (`uifix01_after_audit.py`) |
|---|---|---|
| Language API `401` errors | `1` per switch | **`0`** across `en`, `gu`, `hi` (Student, Teacher, Reviewer) |
| `#topbarLangSelect` visible at `360px` | `false` | **`true`** at all `8` viewports (`320, 360, 390, 440, 768, 1024, 1280, 1440`) |
| Horizontal overflow (`scrollWidth > clientWidth`) | `0` | **`0`** across all `8` viewports |
| Untranslated nav labels (`gu` / `hi`) | `5` untranslated in `gu` | **`0`** in `gu`, **`0`** in `hi` |
| PCM / PCB syllabus filtering | Unfiltered (`4` subjects) | **`jee_excludes_biology=true`**, **`neet_excludes_mathematics=true`** |

- **Before Screenshots (`data/processed/reports/screenshots_ui_fix_01_before/`):** `before_320.png`, `before_360_gu.png`, `before_1280.png`.
- **After Screenshots (`data/processed/reports/screenshots_ui_fix_01_after/`):** `after_320_gu.png`, `after_360_gu.png`, `after_1280_gu.png`, `after_1280_hi.png`, `after_teacher_gu.png`, `after_reviewer_gu.png`.
- **Frontend Regression:** `84 passed` (`15` Vitest files), `tsc --noEmit` (`0` errors), `vite build` (`773ms`).
- **Protected Databases:** All `4` protected DBs verified `sha256_match: true`, `PRAGMA integrity_check: ok`.
