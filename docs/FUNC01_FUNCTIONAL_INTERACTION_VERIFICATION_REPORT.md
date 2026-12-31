# FUNC-01: Functional Interaction Verification Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `71f2e86`  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **FUNCTIONAL INTERACTIONS VERIFIED AND PUBLISHED — CURRICULUM HANDOFF PENDING (`INT-01`)**

---

## 1. Executive Summary
FUNC-01 audited interactive buttons, menus, forms, routes, settings, notifications, Global Search, AI Tutor, and cross-role controls across Student, Teacher, and Reviewer workspaces. Four concrete functional and isolation defects were fixed narrowly, verified against live FastAPI + SQLite + Vite via Playwright (`FUNC01_LIVE_VERIFICATION_PASSED`), and covered by new Vitest regression tests (`29` files / `138` tests passing).

---

## 2. Defects Found & Fixed
1. **Cross-Account Settings Leakage & Missing Reload Application (`StudentViews.ts`, `router.ts`):**
   - *Defect:* `edunavika_notif_prefs`, `edunavika_study_prefs`, and `edunavika_text_size` used global `localStorage` keys shared across student accounts on the same browser, and `data-text-size` was not re-applied on page reload.
   - *Fix:* Scoped keys by `user.id` (`edunavika_notif_prefs_<uid>`, `edunavika_study_prefs_<uid>`, `edunavika_text_size_<uid>`), applied `data-text-size` on `bindShellInteractions()`, and added an explicit disclosure in Settings that notification toggles are saved locally on the device while server push/email delivery is not active yet.
2. **Global Search Missing Exam-Scope Subject Filtering (`GlobalSearch.ts`):**
   - *Defect:* Selecting `NEET_UG` (PCB) or `JEE_MAIN` / `JEE_ADVANCED` (PCM) did not filter Global Search subjects or topics.
   - *Fix:* Added `isSubjectEligibleForExam()` using `EXAM_SUBJECT_ELIGIBILITY[getSelectedExam()]` so `NEET_UG` excludes Mathematics and `JEE_MAIN`/`JEE_ADVANCED` exclude Biology in both subject and topic search results.
3. **Fake "Mark All Read" Notification Toast (`StudentViews.ts`):**
   - *Defect:* Clicking `Mark all read` showed a toast without clearing unread state.
   - *Fix:* Wired `#btnMarkAllRead` to `window._markAllNotificationsRead()` to clear `n.unread` flags and re-render `student/notifications`.
4. **Fake Teacher Assessment Results/View Toasts (`TeacherViews.ts`):**
   - *Defect:* Completed/active assessment `Results` and `View` buttons fired placeholder toasts instead of navigating.
   - *Fix:* Wired both buttons via `data-go="teacher/analytics"`.

---

## 3. Live Functional Verification (`artifacts/func_01/verify_func01.py`)
Executed against an isolated Alembic-migrated SQLite database (`127.0.0.1:8002` / `127.0.0.1:3002`, Chrome headless):
- `s1_goal_persisted_after_reload`: `true` (`Weekly goal = 9` persisted across reload)
- `s1_text_size_applied_after_reload`: `true` (`data-text-size="large"` applied after reload)
- `s2_isolated_goal`: `true` (Student 2 sees default `5` after Student 1 logout)
- `s2_isolated_text_size`: `true` (Student 2 sees `standard` text size)
- `neet_excludes_math_subject`: `true`
- `jee_excludes_bio_subject`: `true`
- `notifications_marked_read`: `true`
- `sidebar_group_collapsed`: `true`
- `ai_tutor_esc_and_focus_restored`: `true`
- `teacher_dashboard_loaded`: `true` (`Navika Science Academy`)
- `reviewer_portal_loaded`: `true` (`#reviewerViewRoot`)
- `page_errors`: `[]`

---

## 4. Regression, Build & Protected DB Verification
- **TypeScript (`tsc --noEmit`):** `0` errors
- **Vitest (`vitest run --run`):** **29 test files passed, 138 tests passed, 0 failed** (`1.51 s`, includes new `func01FunctionalInteractions.test.ts`)
- **Vite Production Build (`vite build`):** Succeeded in `770 ms` (`main-DOjXCIer.js 661.62 kB` / gzip `165.28 kB`; `main-x9T63iyR.css 69.22 kB` / gzip `13.82 kB`)
- **Full-Stack Playwright E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 5. Unavailable / Pending Curriculum-Dependent Functionality & Blockers
- Live Class 11–12 canonical textbook content, full PYQ bank, and live local LLM inference benchmarking remain gated on Isha's curriculum database handoff (`INT-01`).
- Server push/email notification delivery and multi-device session revocation are not implemented in the current backend.
- `pillow==13.0.0` (`CVE-2026-137940`) remains unsuppressed.
