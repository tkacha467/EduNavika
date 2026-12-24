# PR-01 — Ground-Level Dataset & Product Scope Audit

**Date:** 2026-12-23  
**Audit Mode:** Strictly Read-Only (zero code edits, deletions, migrations, OCR, downloads, or full regression)  
**Authoritative Product Scope:** **Standard 11–12 Science students preparing for JEE Main, JEE Advanced, and NEET UG ONLY.** Standard 10 **must not** appear in active registration, curriculum, assessments, recommendations, dashboards, or AI learning workflows.

**Machine-Readable Artifacts:**
- Dataset & DB Inventory: [pr01_dataset_inventory.json](file:///D:/EduNavika/data/processed/reports/pr01_dataset_inventory.json)
- Discrepancy Matrix: [pr01_scope_discrepancies.json](file:///D:/EduNavika/data/processed/reports/pr01_scope_discrepancies.json)

---

## 1. Executive Verdict

**EduNavika's current runtime product state is misaligned with its declared Standard 11–12 Science scope.**  
Although the **raw local textbook corpus contains zero Standard 10 books and all 13 core Standard 11–12 Science textbooks**, the **active runtime database and application defaults are still overwhelmingly wired to Standard 10**:

- **`100%` of runtime `learning_contents` (`473/473`)** belong to **Standard 10** (`0` for Std 11–12).
- **`100%` of runtime `mcq_questions` (`146/146`, all `DRAFT`)** belong to **Standard 10** (`0` for Std 11–12).
- **`2/3` runtime student profiles** are enrolled in **Standard 10** (`1` has `NULL`, **`0`** in Std 11–12).
- **`42` active source files** in `frontend/src` and `backend/app` still reference Standard 10, including hardcoded fallbacks in auth, onboarding, `AppShell`, `security.py`, `exams.py`, and `longitudinal.py`.
- **`data/ce3b_staging.db`** already holds **`1,715` Std 11–12 learning passages, `2,803` pages, `598` regions, `13` textbook volumes, `99` chapters, and `464` topics**, yet **zero** of those passages/pages/regions are in `data/edunavika_runtime.db`.

---

## 2. Actual Filesystem Dataset Inventory (`GSEB-Dataset`)

Total files scanned (excluding `.venv`, `node_modules`, `models`, `__pycache__`, `.git`): **`163` files (`1,238,717,195` bytes / `1.15 GiB`)**.

| Bucket | Count | Key Findings |
|---|---:|---|
| **Core Std 11–12 Science Textbooks** | **13 PDFs** | **6 Std 11** (Physics P1 `186`p, P2 `164`p; Chemistry P1 `254`p, P2 `110`p; Maths `376`p; Biology `266`p) + **7 Std 12** (Physics P1 `235`p, P2 `152`p; Chemistry P1 `172`p, P2 `164`p; Maths P1 `236`p, P2 `248`p; Biology `240`p) = **`2,803` physical pages**. |
| **Duplicate Textbook** | **1 duplicate** | `STD-11th/SCIENCE/Std-11_Maths_EnglishMedium.pdf` and `STD-11th/Std-11_Maths_EnglishMedium.pdf` share SHA-256 `7A6E43C4632FB53FAB510F4A3ADB2931161788BF2567D90D287EB891B985F3B6`. |
| **Practical Journals / Lab Manuals** | **9 PDFs** | 6 Std 11 + 3 Std 12. **Defect:** `12_CHEMISTRY-JOURNAL.pdf` and `12_PHYSICS-JOURNAL.pdf` use **non-Unicode legacy Gujarati font encoding** (`ÃðÉßëÖ...` mojibake). |
| **Out-of-Scope Non-Science Books** | **6 PDFs** | `Economics` Self-Learning (Std 11 & 12), `Hornbill`, `Flamingo`, `Kaleidoscope`, `Vistas`. |
| **Competitive Exam PDFs** | **64 real PDFs** | `52` JEE Advanced (`2007–2025`, EN/HI; **missing 2026**), `12` NEET UG (`2013–2024`; **missing 2015, 2025, 2026**; typo `neet-023.pdf`), **`0` JEE Main**. |
| **`__MACOSX` Junk / Corrupt Sidecars** | **66 files** | `64` unreadable `._*.pdf` AppleDouble files + `2` `._.DS_Store` files. **Zero real PDFs are corrupted (`REAL_CORRUPTED_PDFS: []`).** |
| **Other Metadata Files** | **4 files** | `.DS_Store` (x2), `dataset_inventory.csv`, `dataset_manifest.json`. |
| **Standard 10 Textbooks** | **0 PDFs** | **None exist anywhere in `GSEB-Dataset`.** |

---

## 3. Runtime Database vs Staging Database Reality Check

| Entity | `data/edunavika_runtime.db` (Std 10) | `data/edunavika_runtime.db` (Std 11–12) | `data/ce3b_staging.db` (Std 11–12) |
|---|---:|---:|---:|
| **Standards** | 1 (`is_active=1`) | 2 (`is_active=1`) | 2 |
| **Subjects** | **9** *(incl. Gita, Commerce, Sanskrit, English, dup `SCI-10`)* | **8** (`PHY/CHE/MAT/BIO` x2) | 8 |
| **Chapters** | 38 | 99 | 99 |
| **Topics** | 47 | 464 | 464 |
| **`textbook_volumes`** | 0 | 13 | 13 |
| **`textbook_pages`** | 0 | **0** | **2,803** |
| **`textbook_regions`** | 0 | **0** | **598** |
| **`learning_contents`** | **473** | **0** | **1,715** |
| **`mcq_questions` (`DRAFT`)** | **146** | **0** | 0 |
| **`mcq_questions` (`APPROVED`)** | 0 | **0** | 0 |
| **`student_profiles`** | **2** *(+1 `NULL`)* | **0** | 0 |
| **PYQ `questions`** | — | `602` (`187` key-verified, **`0` rights-cleared**, all on `1` fallback Physics topic) | 0 |
| **`exam_subjects` / `exam_topics`** | — | **`0` / `0`** | 0 / 0 |

---

## 4. Root Cause of Standard 10 Visibility (Exact File Paths & Lines)

Standard 10 leaks into active workflows through **four systemic root causes**:

1. **Hardcoded Grade 10 Defaults in Auth, Security & Shell:**
   - [auth.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/auth.py) lines `130`, `143` (default `"Grade 10"` / `"Standard 10"`)
   - [security.py](file:///D:/EduNavika/backend/app/core/security.py) lines `557`, `564`, `586` (defaults missing grade to `10` and blocks Class 11–12!)
   - [exams.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/exams.py) line `366` (`allowed_grade_numbers=allowed_grades or [10]`)
   - [authService.ts](file:///D:/EduNavika/frontend/src/services/authService.ts) lines `19-20`, `38` (`grade: 'Grade 10', grade_number: 10`)
   - [Login.ts](file:///D:/EduNavika/frontend/src/features/auth/Login.ts) lines `52`, `172`, `183`, `190`, `402`, `415`
   - [LandingView.ts](file:///D:/EduNavika/frontend/src/features/auth/LandingView.ts) lines `28`, `46`, `67`, `72`
   - [AppShell.ts](file:///D:/EduNavika/frontend/src/layouts/AppShell.ts) lines `170`, `228`, `252`, `288`
2. **Legacy Grade 10 Content & Question Bank Seeding:**
   - [curriculum_promotion_service.py](file:///D:/EduNavika/backend/app/services/curriculum_promotion_service.py) lines `286`, `292`, `301`, `330`, `335`, `339` (`import_grade10_reference_from_historical`)
   - [curriculum_question_bank.py](file:///D:/EduNavika/backend/app/services/curriculum_question_bank.py) (`96` Std 10 references)
   - [content_authoring_factory.py](file:///D:/EduNavika/backend/app/services/content_authoring_factory.py) lines `31`, `33`, `36`, `82`, `325` (`66` Ch. 2 `Acids, Bases and Salts` Std 10 drafts)
3. **Longitudinal Five-Round Research Pilot Locked to Grade 10:**
   - [longitudinal.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/longitudinal.py) line `199` (`query = query.filter(Standard.grade_number == 10)`)
   - [research_pilot_readiness_service.py](file:///D:/EduNavika/backend/app/services/research_pilot_readiness_service.py) lines `5`, `502` (all 5 pilot topics / 330-item plan are Grade 10 Science)
4. **Legacy Frontend Feature Screens:**
   - `frontend/src/features/interactive/QuizRunner.ts` (`38` refs), `StudentViews.ts` (`28` refs), `GlobalSearch.ts` (`6` refs), `i18n.ts` (`5` refs), `TeacherViews.ts` (`3` refs), `Review1Showcase.ts` (`2` refs).

---

## 5. Recommended Remediation Priorities (Await Owner Authorization)

| Priority | Action | Why |
|---|---|---|
| **P0 — Scope Lock & Default Removal** | Remove Grade 10 defaults from `auth.py`, `security.py`, `exams.py`, `longitudinal.py`, `Login.ts`, `LandingView.ts`, `AppShell.ts`, `authService.ts`; require `grade_number IN (11, 12)` in registration/onboarding; deactivate (do not delete) `Standard 10` in runtime DB after backup. | Immediately eliminates wrong-grade onboarding & curriculum leaks. |
| **P0 — Std 11–12 Content Promotion Pipeline** | Review & promote approved subset of the **`1,715` staged Std 11–12 passages** (and `textbook_pages` / `textbook_regions`) from `data/ce3b_staging.db` into `data/edunavika_runtime.db`, and author/draft initial Std 11–12 `mcq_questions`. | Today runtime has `0` Std 11–12 learning contents and `0` Std 11–12 MCQs. |
| **P0 — Re-anchor Longitudinal Pilot to Std 11–12** | Replace Grade 10 Science pilot topics with Std 11–12 Physics/Chemistry/Biology/Maths core topics and update `longitudinal.py:199`. | Aligns research engine with actual product scope. |
| **P1 — PYQ Cleanup & Real Topic Mapping** | Non-destructively mark `228` overlapping legacy JEE Adv rows `SUPERSEDED_LEGACY_PARSE` (retain `29` unmatched), relabel `JEE_ADV_2025_P1_EN` → `P2`, populate `exam_subjects` / `exam_topics`, acquire official JEE Main papers/keys legally. | Currently `602/602` PYQs point to `1` Physics fallback topic with `0` rights-cleared. |
| **P2 — Dataset Hygiene & Frontend Sweep** | Ignore/exclude `__MACOSX`, deduplicate `Std-11_Maths_EnglishMedium.pdf`, flag legacy Gujarati font lab journals, remove/update Std 10 references in `QuizRunner.ts`, `StudentViews.ts`, `GlobalSearch.ts`, `i18n.ts`. | Eliminates noise, false corrupt-file counts, and confusing UI copy. |

---

## 6. Database Integrity Check (Untouched)
- [edunavika.db](file:///D:/EduNavika/edunavika.db): `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (identical pre/post)
- [edunavika_runtime.db](file:///D:/EduNavika/data/edunavika_runtime.db): `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` (identical pre/post; reflects demo-account password rotation performed earlier in this session)
