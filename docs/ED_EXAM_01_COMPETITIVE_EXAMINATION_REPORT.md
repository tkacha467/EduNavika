# ED-EXAM-01 — Competitive Examination Intelligence, CBT & Analytics Report

**Phase:** `ED-EXAM-01`  
**Status:** `CBT_ENGINE_VERIFIED / PRODUCTION_CONTENT_GATED`  
**Scope:** Standard 11 & Standard 12 Science (`Physics`, `Chemistry`, `Mathematics`, `Biology`; `JEE Main`, `JEE Advanced`, `NEET UG`). Standards 9 & 10 permanently excluded.

---

## 1. Existing Architecture & Official Policy Verification
- **Audited Modules:** `backend/app/domain/marking_policies.py`, `backend/app/services/competitive_assessment_service.py`, `backend/app/services/chapter_exam_service.py`, `backend/app/api/v1/endpoints/exams.py`, `backend/app/api/v1/endpoints/competitive.py`, `frontend/src/features/student/ExamWorkspace.ts`.
- **Official Policy Registry (`backend/app/domain/marking_policies.py`):**
  - **JEE Main (`JEE_MAIN_2025_V1`):** CBT, `180` min, `300` marks, `75` mandatory questions (`20` SCQ + `5` Numerical per subject), `+4/-1` on both SCQ and Numerical, `0` unattempted.
  - **JEE Advanced (`JEE_ADV_*_V1`):** CBT, `2` compulsory papers (`180` min each), SCQ `+3/-1`, MCQ_MULTI partial credit `+4/+3/+2/+1/0/-2`, Numerical `+3/0` or `+4/0`, Matching `+3/-1`.
  - **NEET UG (`NEET_UG_2025_V1` added & verified):** Offline **Pen-and-Paper OMR** (never represented as officially computer-based), `180` min, `180` compulsory SCQs (`45` Physics, `45` Chemistry, `90` Biology), `720` max marks, `+4/-1`, `0` unattempted.
  - Unverified/pending policies (`NEET_UG_2025_2026_PENDING`, `UNKNOWN_*`) fail closed with `UnresolvedMarkingPolicyError`.

---

## 2. Curriculum Identity Reconciliation (ED-RC-01 Clarification)
- Verified from `data/curriculum/canonical_curriculum_manifest_v2.json`: **`1,297`** total topic records = **`565`** `PROPOSED_PLACEHOLDER_REASSIGNMENT` + **`11`** `CANONICAL_IDENTITY_VERIFIED` (`576` active existing UUIDs) + **`673`** `SOURCE_SECTION_VERIFIED_NEW_TOPIC` (`1,249` student-visible semantic topics) + **`48`** `UNMAPPED_PLACEHOLDER_RETAINED` (`student_visible=False`). The `24`-topic delta from `552` to `576` corresponds to the `24` newly recovered Std 12 Mathematics Part 1 placeholder slots.

---

## 3. Isolated CBT Delivery, Scoring & Browser Verification
- **Dev-Demo Fixture Gate:** Wired `ALLOW_DEV_DEMO_FIXTURES` into `ChapterExamService._collect_eligible_pool` (`generation_version='dev-demo-fixture-v1'`, `status='DRAFT'`, `formal_assessment_eligible=0`) while keeping production `ALLOW_DEV_DEMO_FIXTURES=False` and `NEET 2021 publish_permission=FORBIDDEN`.
- **Fixture Security Tests (`test_ed_exam_01_cbt_and_policies.py`, `3/3 passed`):** Verified `production`, unknown `ENV="staging"`, `edunavika_runtime.db`, and `edunavika.db` all raise `ValueError` when `ALLOW_DEV_DEMO_FIXTURES=True`.
- **Live Microsoft Edge Playwright CBT E2E (`scripts/ed_exam_01_browser_e2e.py`, ports `3014`/`8014`):**
  - `GET /api/v1/exams/availability`: HTTP **`200`**.
  - `POST /api/v1/exams/start`: HTTP **`200`** (`2` questions).
  - `POST /api/v1/exams/{id}/save` & `GET /api/v1/exams/{id}` (resume/refresh): HTTP **`200`**.
  - `POST /api/v1/exams/{id}/submit` & idempotent resubmit: HTTP **`200`**, server-authoritative `total_score = 4`.
  - Late `save` after submission rejected with HTTP **`409 Conflict`**.
  - `GET /api/v1/exams/{id}/results`, `/api/v1/exams/mistake-notebook`, `/api/v1/exams/recommended-actions`: HTTP **`200`**.
  - **Screenshots (`data/processed/reports/screenshots_ed_exam_01/`):** `01_exam_workspace.png`, `02_exam_refreshed_desktop.png`, `03_exam_mobile.png`.

---

## 4. Regression & Protected Database Summary
- **Fresh Full-Suite Backend Regression (`876` executed, `1` PyMuPDF-native file `test_vector_diagram_extractor.py` excluded):** **`761 passed, 95 failed, 20 skipped`** (`773.23s`, `ed_exam_01_initial_junit.xml`).
- **Targeted `ED-EXAM-01` Tests:** **`3 passed, 0 failed`**.
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest (**`84 passed`**), `vite build` (`PASS`); `pip check` clean.
- **Protected DBs:** `edunavika.db`, `data/edunavika_runtime.db`, `ce3b_staging_reconstructed.db`, and `ce3b_staging_work.db` SHA-256 checksums unchanged and `PRAGMA integrity_check=ok`.
