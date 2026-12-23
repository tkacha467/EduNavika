# EI-3 — Complete Curriculum Navigation & Chapter Learning Workspace Verification

**Date:** 2026-12-21  
**Branch:** `feat/longitudinal-assessment-engine`  
**Scope:** Live database-backed student curriculum navigation, non-destructive `CurriculumMappingRegistry` alias resolution, 7-capability chapter availability, `TextbookRAGService` workspace integration, and explicit `INSUFFICIENT_EVIDENCE` handling.

---

## 1. Backend Changes (`backend/app/api/v1/endpoints/curriculum.py`)
- **Enhanced `GET /api/v1/curriculum/catalog`:**
  - Supports optional `standard_id`, `grade` (`10`, `11`, `12`), and `include_topics` (default `true`).
  - Returns official `chapter_number`-ordered chapters and `topic_order`-ordered mapped topics (`topic_id`, `canonical_topic_id`, `approved_learning_content_count`, `approved_mcq_count`).
  - Resolves aliases non-destructively via existing `CurriculumMappingRegistry` (`canonical_subject_id`, `is_alias_subject`, `canonical_chapter_id`, `canonical_topic_id`) without deleting or merging database rows (`SCI-10` -> `science_and_technology`).
  - Exposes honest 7-capability `availability` flags on every chapter: `textbook_learning`, `topic_mcq_practice`, `chapter_assessment`, `previous_year_questions`, `concept_lab_simulations`, `ai_learning_copilot`, and `revision_and_mastery`.
- **Added `GET /api/v1/curriculum/chapters/{chapter_id}/workspace`:**
  - Connects `TextbookRAGService.from_learning_contents(...)` (`policy="STUDENT_LEARNING"`, `require_academic_eligibility=True`, `require_topic_mapping=True`) to chapter/topic context while enforcing `verify_curriculum_standard_access()` and `HUMAN_APPROVED` + `student_learning=True` guards.
  - Explicitly returns `rag_context.status = "INSUFFICIENT_EVIDENCE"` and `mastery_evidence_status = "INSUFFICIENT_EVIDENCE"` when no approved passages or observed evidence exist.

---

## 2. Frontend Changes (`frontend/src/features/student/StudentViews.ts`)
- Replaced hardcoded `sampleCompetitiveChapters` mock chapters in `studentLearning()` with a live, database-backed **Curriculum Navigation & Chapter Learning Workspace** (`#ei3-curriculum-page`):
  - Standard/stream selector (`#ei3GradeSelect`), subject tabs (`data-ei3-subject-id`), live chapter/topic search (`#ei3ChapterSearch`), official textbook-ordered chapter cards with mapped topic buttons, 7 honest capability badges (`Available` vs `Pending`), and inline `#ei3ChapterWorkspace` panel.
  - Resets `ei3CatalogState` inside `clearStudentViewsExamCache()` with `studentViewsEpoch` and request-sequence guards (`ei3CatalogSeq`, `ei3WorkspaceSeq`).
  - Captured `rerender` inside `bindInteractiveLearningEvents(rerender)` after Playwright caught `(window as any).rerender` being undefined.

---

## 3. Verification Evidence
- **Focused Backend Pytest (`test_ei3_curriculum_navigation.py` + `test_ei2_textbook_rag.py`):** **`6 passed, 7 warnings in 4.67s`** (exit code `0`).
- **Ruff Check:** **`All checks passed!`** on `curriculum.py`, `test_ei3_curriculum_navigation.py`, and `browser_e2e_ei3_curriculum.py`.
- **Frontend:** `tsc --noEmit` (**`0` errors**), Vitest (**`12` files, `76` tests passed** in `3.24s`), Vite production build (**PASS**, `1.00s`).
- **Playwright E2E (`browser_e2e_ei3_curriculum.py`, disposable `TEST_ONLY` DB):** **`EI-3 PLAYWRIGHT CURRICULUM WORKSPACE E2E: PASS`** (`17s`, exit code `0`, covering Physics subject selection → ordered chapters → topic workspace `HUMAN_APPROVED` → Chemistry switch → explicit `INSUFFICIENT_EVIDENCE`).
- **Protected Historical Database (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

---

## 4. Defects Recorded for EI-4 Academic Validation
1. **Chemistry (`CHE11`, `DEVELOPING`) Answer-Explanation Consistency Defect:** In EI-2G live generation (`Std 11 Chemistry (Part 2)`, `pdf_p=12`), Gemma selected Option C (*operation of a dry battery*) while writing an explanation defending Option B (*production of caustic soda*), and both are valid redox processes. **EI-4 Action:** Add automated explanation-to-option alignment check and distractors exclusivity check.
2. **Mathematics (`MAT11`, `PROFICIENT`) Answer-Leakage-in-Stem Defect:** In EI-2G live generation (`Std 11 Mathematics`, `pdf_p=163`), the stem stated *"Prove that P²Rn = Sⁿ"*, leaking Option C verbatim. **EI-4 Action:** Reject stems containing `"prove that"` or leaking the exact `correct_option` expression verbatim.
