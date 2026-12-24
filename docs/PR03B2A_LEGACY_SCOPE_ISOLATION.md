# PR-03B.2A — Complete Legacy Scope Isolation & Content Safety

**Date:** 2026-12-24  
**Mode:** Code & disposable-DB verification only (zero actual runtime archival, deletions, migrations, content promotion, bulk generation, commits, or pushes)  
**Status:** **`IMPLEMENTED_VERIFIED / AWAITING_RUNTIME_ARCHIVAL_AUTH`**

**Machine-Readable Verification:** [pr03b2a_scope_verification.json](file:///D:/EduNavika/data/processed/reports/pr03b2a_scope_verification.json)

---

## 1. Two Critical Safety Defects Fixed

1. **Fail-Closed Publication Rights in [curriculum_promotion_service.py](file:///D:/EduNavika/backend/app/services/curriculum_promotion_service.py#L224):**
   - Previously defaulted missing `rights_status` to `"AUTHORIZED_CURRICULUM"` (**fail-open**).
   - Now defaults missing `rights_status` to `"PENDING_LEGAL_REVIEW"` and validates strictly through `is_rights_cleared(rights_status)`.
2. **Unconditional Grade Scope in [textbook_rag_service.py](file:///D:/EduNavika/backend/app/services/textbook_rag_service.py#L390):**
   - Previously omitted `Standard.grade_number` filtering when `standard_grade` was `None`.
   - Now unconditionally enforces `Standard.grade_number.in_((11, 12))` and returns an empty index immediately for any explicit grade outside `(11, 12)`.

---

## 2. Legacy Scope Isolation Enforced Across Core Services

| File | Enforcement Added |
|---|---|
| [curriculum.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/curriculum.py#L485) | `GET /api/v1/curriculum/catalog` filters `Standard.grade_number.in_((11, 12))`; `?grade=10` returns `[]`; removed `"GSEB Secondary"` label. |
| [student_learning_profile_service.py](file:///D:/EduNavika/backend/app/services/student_learning_profile_service.py#L126) | Joins `Standard` and filters `grade_number IN (11, 12)`; raises `PermissionError` for Std 10 subjects. |
| [adaptive_mcq_selector_service.py](file:///D:/EduNavika/backend/app/services/adaptive_mcq_selector_service.py#L675) | Joins `Standard` and filters `grade_number IN (11, 12)`; raises `PermissionError` for Std 10 subjects. |
| [learning_navigator_service.py](file:///D:/EduNavika/backend/app/services/learning_navigator_service.py#L34) | Filters `allowed_grade_numbers` through `SUPPORTED_GRADES` `(11, 12)`. |
| [teacher_intelligence_service.py](file:///D:/EduNavika/backend/app/services/teacher_intelligence_service.py#L608) | Replaced `[10]` fallback with `SUPPORTED_GRADES` `(11, 12)`. |

---

## 3. Disposable Clone Non-Destructive Archival Dry-Run

Verified on a temporary copy of `data/edunavika_runtime.db` (`0` hard deletions, `PRAGMA integrity_check = ok`, `0` foreign-key errors):
- **Deactivated (`is_active=0`, preserved for history):** `1` Standard (`grade_number=10`), `9` subjects, `38` chapters, `47` topics.
- **Preserved intact:** `473` `learning_contents` and `146` `mcq_questions` (`0` rows deleted).
- **Remaining active hierarchy (`is_active=1`):** `2` Standards (`11, 12`), `8` subjects (`PHY/CHE/MAT/BIO` x2), `99` chapters, `464` topics.

---

## 4. Verification Evidence
- **Pytest (`test_pr03b2a_legacy_scope_isolation.py`):** **`3 passed, 7 warnings in 8.86s`** (exit code `0`).
- **Pytest (`test_pr03a_product_scope_and_auth.py`):** **`3 passed`** (verified in `task-10553`).
- **Ruff:** `All checks passed!` across all 8 modified/added Python files.
- **Database Checksums (Untouched):**
  - [edunavika.db](file:///D:/EduNavika/edunavika.db): `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - [edunavika_runtime.db](file:///D:/EduNavika/data/edunavika_runtime.db): `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`

---

## 5. Remaining Work Before Live Std 11–12 Launch
- **Explicitly still deferred:**
  - Actual non-destructive `is_active=0` archival on live `data/edunavika_runtime.db` (backup-first, requires owner authorization).
  - Controlled promotion of the `30` clean **Std 11 Physics Ch. 6** (`SYSTEM OF PARTICLES AND ROTATIONAL MOTION`) passages from `data/ce3b_staging.db` into `data/edunavika_runtime.db` as `PENDING_ACADEMIC_REVIEW`.
  - Secondary frontend copy sweep (`QuizRunner.ts`, `StudentViews.ts`, `GlobalSearch.ts`, `i18n.ts`, `TeacherViews.ts`, `Review1Showcase.ts`).
  - Re-anchoring `research_pilot_readiness_service.py` from Grade 10 Science to Std 11–12 core topics.
