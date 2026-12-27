# ED-RC-01 — Integrated Release Candidate & Verification Report

**Phase:** `ED-RC-01`  
**Status:** `RELEASE_CANDIDATE_VERIFIED / PRODUCTION_GATED`  
**Scope:** Standard 11 & Standard 12 Science (`Physics`, `Chemistry`, `Mathematics`, `Biology`; `JEE Main`, `JEE Advanced`, `NEET UG`). Standards 9 & 10 permanently excluded.

---

## 1. Curriculum & Targeted Source Completion
- Recovered **`26`** Std 12 Mathematics Part 1 numbered subsections (`1.1`–`6.4`) from verified staging + PDF TOC chapter page bounds (`106/106` chapters now `VERIFIED_SOURCE_ALIGNED`).
- Updated `source_section_registry_v2.json` (**`1,749`** total / **`1,241`** top-level sections) and `canonical_curriculum_manifest_v2.json` (**`1,297`** total topics: **`552`** existing active UUIDs, **`673`** new semantic UUIDs, **`48`** retired placeholders, **`0`** student-visible placeholders, **`1,249`** student-visible semantic topics).

---

## 2. Isolated Release Candidate Database & Dev-Only Content Isolation
- Created `data/demo/edunavika_release_candidate.db` via SQLite Backup API (`PRAGMA integrity_check=ok`, `0` FK violations).
- Inserted **`24`** original `learning_contents` (`content_type='TEXT'`, `content_metadata.dev_demo_fixture=True`, `PENDING_ACADEMIC_REVIEW`) and **`80`** original `mcq_questions` (`status='DRAFT'`, `generation_version='dev-demo-fixture-v1'`, `formal_assessment_eligible=0`), plus isolated `STUDENT`, `TEACHER`, and `REVIEWER` demo accounts and cohort enrollment.
- Added `ALLOW_DEV_DEMO_FIXTURES: bool = False` in `backend/app/core/config.py` with a `@model_validator` that forbids activation outside `development`/`demo` or against `edunavika_runtime.db` / `edunavika.db`. Production eligibility rules remain unmodified.

---

## 3. Registration Root Cause & Live Playwright Microsoft Edge E2E
- **Registration HTTP 422 Root Cause:** Previous test payload sent `full_name` instead of `RegisterRequest.name`. Corrected payload returns **HTTP `201`** with backend validation rules preserved.
- **Playwright `msedge_headless` E2E (`scripts/ed_rc_01_browser_e2e.py`, ports `3013`/`8013`):**
  - `GET /api/v1/curriculum/hierarchy?grade=11`: HTTP **`200`**, **`4`** subjects, **`0`** generic placeholders.
  - `POST /api/v1/students/me/adaptive-mcq/next` & `POST /api/v1/students/me/adaptive-mcq/submit`: HTTP **`200`**, server-authoritative scoring, replay idempotency verified (`1` persisted `learning_events` row, `1` `topic_performances` row across 2 submissions with identical `selection_token`).
  - `GET /api/v1/students/me/learning-profile` & `GET /api/v1/adaptive/knowledge-profile/{id}`: HTTP **`200`**.
  - Teacher (`GET /api/v1/teacher/my-cohorts`: HTTP **`200`**; `GET /api/v1/academic-review/queue`: HTTP **`403`**).
  - Reviewer (`GET /api/v1/academic-review/queue`: HTTP **`200`**).
  - **Console errors:** `0` (`[]`). **Network failures:** `0` (`[]`).
  - **Screenshots (`data/processed/reports/screenshots_ed_rc_01/`):** `01_landing_login.png`, `02_student_dashboard.png`, `03_student_mobile.png`, `04_teacher_dashboard.png`, `05_reviewer_dashboard.png`.

---

## 4. Regression & Protected Database Verification
- **`test_ed_*` Backend Suites (`42 passed, 0 failed`):** All 9 `ED-*` test suites passed (`5.92s`). Reduced-scope full backend baseline remains `720 passed, 96 failed, 13 skipped` (`8` AppControl PyMuPDF files excluded).
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest (**`84 passed`**), `vite build` (`PASS`).
- **`pip check`:** `No broken requirements found.`
- **Protected DBs:** `edunavika.db`, `data/edunavika_runtime.db`, `ce3b_staging_reconstructed.db`, and `ce3b_staging_work.db` SHA-256 checksums unchanged and `PRAGMA integrity_check=ok`.
