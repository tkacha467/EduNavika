# PR-03A — Centralized Product Scope & Authorization

**Date:** 2026-12-23  
**Mode:** Code & disposable-DB verification only (zero runtime DB writes, zero migrations, zero content promotion, zero commits/pushes)  
**Status:** **`IMPLEMENTED_VERIFIED`**

---

## 1. Summary of Changes

### Backend
| File | Change |
|---|---|
| [product_scope.py](file:///D:/EduNavika/backend/app/domain/product_scope.py) | New centralized `ProductScopePolicy`: `SUPPORTED_GRADES = (11, 12)`, `EXAM_SUBJECT_ELIGIBILITY` (`JEE_MAIN`/`JEE_ADVANCED`: PCM; `NEET_UG`: PCB), `validate_supported_grade()`, `is_subject_eligible_for_exam()`, `build_student_scope_context()`. |
| [auth.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/auth.py) | Added optional `grade_number` to `RegisterRequest` (rejects `10` with `422`, supports `11`/`12`, marks omitted as `requires_profile_correction=True`); removed hardcoded `Grade 10` / `Standard 10` defaults in `login()`; added `POST /api/v1/auth/profile/standard` for explicit student standard assignment/correction (`11` or `12` only). |
| [security.py](file:///D:/EduNavika/backend/app/core/security.py) | Replaced `grade_number = 10` default in `verify_curriculum_standard_access()` with `ProductScopePolicy.is_supported_grade(...)`, returning `403` instructing legacy/unassigned students to complete profile correction. |
| [exams.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/exams.py) | Replaced `allowed_grades or [10]` with `allowed_grades or list(SUPPORTED_GRADES)`. |
| [longitudinal.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/longitudinal.py) | Removed write side effects (`ensure_default_protocol` + `db.commit()` on `GET /topics`, `refresh_cycle_expirations` + `db.commit()` on `GET /cycles`); removed `student_grade = 10` filter lock and scoped active topics to `grade_number IN (11, 12)`. |

### Frontend
| File | Change |
|---|---|
| [productScope.ts](file:///D:/EduNavika/frontend/src/utils/productScope.ts) | Mirrored `SUPPORTED_GRADES`, `EXAM_SUBJECT_ELIGIBILITY`, `isSupportedGrade()`, `requiresProfileCorrection()`. |
| [authService.ts](file:///D:/EduNavika/frontend/src/services/authService.ts) | Removed `Grade 10` / `grade_number: 10` defaults from `DEFAULT_STUDENT` and `DEFAULT_TEACHER`; accepted `reviewer`/`admin` in `loadSession()`. |
| [LandingView.ts](file:///D:/EduNavika/frontend/src/features/auth/LandingView.ts) | Removed `GSEB Standard 10` card and copy; exclusively presents Class 11–12 Science, JEE Main (PCM), JEE Advanced (PCM), and NEET UG (PCB). |
| [Login.ts](file:///D:/EduNavika/frontend/src/features/auth/Login.ts) | Updated login copy; removed Standard 10 onboarding button; added **Profile Correction Required** alert for legacy/unassigned students (historical records preserved, never silently reassigned); wired explicit `POST /api/v1/auth/profile/standard`. |
| [AppShell.ts](file:///D:/EduNavika/frontend/src/layouts/AppShell.ts) | Removed `'Grade 10'` fallbacks and disabled Class 10 selector; shows `Select Std 11/12` button for out-of-scope students. |
| [AcademicContentReviewPanel.ts](file:///D:/EduNavika/frontend/src/features/teacher/AcademicContentReviewPanel.ts) | **Fixed infinite `403` retry loop:** sets `acLoadedOnce = true` in `catch`, tracks terminal `acAccessDenied`, and exports `resetAcademicReviewCache()`. |
| [router.ts](file:///D:/EduNavika/frontend/src/routes/router.ts) | Routes `reviewer` to `teacher/review`; routes legacy out-of-scope students attempting `student/pyqs` to `onboarding`; resets `AcademicContentReviewPanel` cache on logout/account switch. |
| [index.ts](file:///D:/EduNavika/frontend/src/types/index.ts) | Added optional `standard_name`, `in_supported_scope`, `requires_profile_correction` to `User`. |

---

## 2. Verification Evidence
- **Pytest (`test_pr03a_product_scope_and_auth.py`):** **`3 passed, 6 warnings in 4.03s`** (exit code `0`).
- **Ruff:** `All checks passed!` across all 6 modified/added Python files.
- **TypeScript (`npx tsc --noEmit`):** **`0` errors** (exit code `0`).
- **Disposable Playwright Browser Check (`data/edunavika_runtime.db` clone, isolated ports `8021`/`5191`):**
  - `verdict`: **`PASS`** (`11s`, exit code `0`)
  - `landing_no_std10`: **`true`**
  - `onboarding_profile_correction_shown`: **`true`**
  - `teacher_review_403_count`: **`1`** *(down from **`72`** in PR-02!)*
  - `longitudinal_get_zero_writes`: **`true`**
- **Database Hashes (Untouched):**
  - `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - `D:\EduNavika\data\edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`

---

## 3. Remaining Unresolved Defects (For Subsequent Authorized Batches)
- **PR-03B/C (Content):** Runtime DB still has `0` Std 11–12 `learning_contents`, `0` Std 11–12 `mcq_questions`, and `1,715` unpromoted passages in `ce3b_staging.db`.
- **PR-03D (Research Pilot):** `research_pilot_readiness_service.py` still defines its 5 pilot topics as Grade 10 Science.
- **PR-03E (PYQs):** `228` duplicate legacy JEE Adv rows, `2025_2_English.pdf` mislabel, `0` rights-cleared PYQs, and single fallback topic anchor remain untouched.
- **Secondary Frontend Copy:** Remaining legacy Std 10 references in `QuizRunner.ts`, `StudentViews.ts`, `GlobalSearch.ts`, `i18n.ts`, `TeacherViews.ts`, and `Review1Showcase.ts` remain for a follow-up sweep.
