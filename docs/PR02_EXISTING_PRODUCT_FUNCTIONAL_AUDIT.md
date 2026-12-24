# PR-02 — Existing Product Functional & Architecture Audit

**Date:** 2026-12-23  
**Audit Mode:** Strictly Read-Only (browser audit executed against a **disposable clone** of `data/edunavika_runtime.db`)  
**Product Scope:** **Standard 11–12 Science, JEE Main, JEE Advanced, and NEET UG ONLY.**

**Artifacts:**
- Feature Acceptance Matrix: [pr02_feature_acceptance_matrix.json](file:///D:/EduNavika/data/processed/reports/pr02_feature_acceptance_matrix.json)
- Raw Browser Observations: [pr02_browser_observations.json](file:///D:/EduNavika/data/processed/reports/pr02_browser_observations.json)
- Screenshots (`15` PNGs): [pr02_screenshots](file:///D:/EduNavika/data/processed/reports/pr02_screenshots/)

---

## 1. Runtime Database Checksum Change Investigation (EI-7B.3 → PR-01)

Compared current `data/edunavika_runtime.db` (`F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`, `n0c1d2e3f4a5`) against `backups/edunavika_runtime_pre_ei6m_20261223_060900.db` (`E97F7F513A4355A1B70F166C1A69515AD5E6E25ECE499735A3DFC742759B6F6D`, `m9b0c1d2e3f4`):

| Table | Pre-EI6M Backup | Current Runtime | Delta | Classification |
|---|---:|---:|---:|---|
| `alembic_version` | `m9b0c1d2e3f4` | `n0c1d2e3f4a5` | schema | **Authorized** (EI-6M migration) |
| `users` (hash + `token_version`) | `token_version=1` | `token_version=2` (2 demo accounts) | 2 updated | **Authorized** (local demo password rotation) |
| `auth_sessions` | 19 | 24 | `+5` | **Legitimate** (login verification + user browser login) |
| `auth_rate_limits` | 9 | 14 | `+5` | **Legitimate** (login requests) |
| `password_reset_tokens` | 0 | 1 | `+1` | **Legitimate** (user reset-password check) |
| `assessment_protocols` | 1 | 2 | `+1` | **Side-effect** (longitudinal overview auto-seed on student visit) |
| `longitudinal_cycles` | 0 | 1 | `+1` | **Side-effect** (longitudinal overview auto-created a cycle) |
| `longitudinal_round_records` | 0 | 5 | `+5` | **Side-effect** (auto-created 5 round records for demo student) |

- **All curriculum, textbook, MCQ, and PYQ tables are 100% unchanged (`0` delta).**
- **Note:** Auto-creating `longitudinal_cycles` + `5` round records during student dashboard/checkpoints load should be made explicit (user-triggered) rather than implicit inside a read/overview flow.

---

## 2. Live Browser Functional Acceptance Matrix (`15` Screens Audited)

| Feature | Route | Status | Std 10 Visible? | HTTP Errors | Observed Reality |
|---|---|---|---|---:|---|
| Landing Page | `#/landing` | **`OUT_OF_SCOPE`** | Yes (`Standard 10`, `GSEB Standard 10`) | 0 | Markets Std 10 prominently beside JEE/NEET. |
| Registration | `#/register` | **`FUNCTIONAL`** | No | 0 | Clean form, though backend/frontend post-reg defaults fall back to Grade 10. |
| Login | `#/login` | **`PARTIAL`** | Yes (`Standard 10`) | 0 | Login works after `run_edunavika.bat` fix; copy still references Std 10. |
| Onboarding | `#/onboarding` | **`OUT_OF_SCOPE`** | Yes (`Standard 10`, `Class 10`) | 0 | Defaults new/demo students to Standard 10. |
| Student Dashboard | `#/student/dashboard` | **`PARTIAL`** | Yes (`Grade 10`, `Class 10`) | 0 | Loads cleanly; shows Grade 10 metadata (demo student enrolled in Std 10). |
| Subjects / Curriculum | `#/student/subjects` | **`DATA_BLOCKED`** | Yes (`Grade 10`, `Class 10`) | 0 | Runtime has 9 Std 10 subjects & `0` Std 11–12 learning contents. |
| Textbook Learning | `#/student/learning` | **`DATA_BLOCKED`** | Yes (`Grade 10`, `Class 10`) | 0 | `0` Std 11–12 `learning_contents`, `textbook_pages`, `textbook_regions` in runtime. |
| Chapter / CBT Exams | `#/student/exams` | **`DATA_BLOCKED`** | Yes (`Standard 10`, `Grade 10`, `Class 10`) | 0 | `0` approved Std 11–12 MCQs and `0` rights-cleared PYQs in runtime. |
| PYQ Archive | `#/student/pyqs` | **`PARTIAL`** | Yes (redirected) | 0 | **Silently redirected** demo student back to `#/student/dashboard` (`router.ts:204-208`). |
| Concept Lab | `#/student/concept-lab` | **`PARTIAL`** | Yes (`Grade 10`, `Class 10`) | 0 | Shell loads; Std 11–12 approved content empty. |
| Knowledge Checkpoints | `#/student/checkpoints` | **`OUT_OF_SCOPE`** | Yes (`Grade 10`, `Class 10`) | 0 | `longitudinal.py:199` & `research_pilot_readiness_service.py` hardcode Grade 10 Science. |
| Revision Planner | `#/student/revision` | **`PARTIAL`** | Yes (`Standard 10`, `Grade 10`, `Class 10`) | 0 | Loads cleanly; zero learning events in runtime DB. |
| Practice | `#/student/practice` | **`DATA_BLOCKED`** | Yes (`Standard 10`, `Grade 10`, `Class 10`) | 0 | `0` approved Std 11–12 MCQs (`146` drafts are all Std 10). |
| AI Learning Copilot | Drawer / API | **`NOT_TESTED`** | — | — | Not invoked live during bounded audit (Ollama offline). |
| Teacher Dashboard | `#/teacher/dashboard` | **`PARTIAL`** | Yes (`Grade 10`) | 0 | Loads cleanly; displays Grade 10 metadata. |
| **Academic Review Portal** | `#/teacher/review` | **`BROKEN`** | Yes (`Grade 10`) | **`72` x `403`** | **CRITICAL:** Infinite `403` retry loop calling `GET /api/v1/academic-review/queue` (`72` calls in `<1s`) when accessed by `TEACHER`. |
| Admin / Reviewer Portal | `admin/*` | **`NOT_TESTED`** | — | — | No `admin/*` routes in `router.ts`; `0` `ADMIN`/`REVIEWER` users in runtime DB. |

---

## 3. Critical Defects Found
1. **`BROKEN` — Infinite `403` Retry Loop in `AcademicContentReviewPanel.ts`:** Visiting `#/teacher/review` as a `TEACHER` hammers `GET /api/v1/academic-review/queue` (`72` requests in `<1s`) because error state triggers `rerender()` which re-triggers fetch without a terminal error flag.
2. **`OUT_OF_SCOPE` — `14/15` Screens Display Standard/Grade/Class 10:** Driven by hardcoded Grade 10 defaults in `auth.py`, `security.py`, `exams.py`, `longitudinal.py`, `authService.ts`, `Login.ts`, `LandingView.ts`, `AppShell.ts`, and `router.ts`.
3. **`DATA_BLOCKED` — Zero Std 11–12 Operational Content in Runtime DB:** `1,715` Std 11–12 passages stay stranded in `ce3b_staging.db`; runtime has `0` Std 11–12 learning contents and `0` Std 11–12 MCQs.
4. **Role-Routing Gap in `router.ts`:** No `admin/*` or `reviewer/dashboard` routes; `REVIEWER` login lands on missing `reviewer/dashboard` fallback.
5. **Silent Write Side-Effect on Student Longitudinal Overview:** Loading student checkpoints/dashboard auto-creates `longitudinal_cycles` + `5` round records.

---

## 4. Proposed Centralized Product-Scope Policy (Design Only — Not Implemented)
Create a single shared contract (`backend/app/domain/product_scope.py` + mirrored `frontend/src/utils/productScope.ts`):
- `SUPPORTED_GRADES = (11, 12)` — reject `grade_number` outside `(11, 12)` in registration, onboarding, and APIs (fail closed; **no default to Grade 10**).
- `EXAM_SUBJECT_ELIGIBILITY`:
  - `JEE_MAIN`: `["Physics", "Chemistry", "Mathematics"]`
  - `JEE_ADVANCED`: `["Physics", "Chemistry", "Mathematics"]`
  - `NEET_UG`: `["Physics", "Chemistry", "Biology"]`
- `DEFAULT_DEMO_GRADE = 11` (explicit, never silent fallback for unknown user grades).
- Standard 10 retained **only** as archived read-only historical reference (`is_active = False` in runtime DB; never surfaced in active UI/APIs/research).

---

## 5. Prioritized Remediation Plan (Await Authorization)

| Phase | Priority | Files / Scope | Acceptance Criteria |
|---|---|---|---|
| **PR-03A: Fix `AcademicContentReviewPanel` 403 Loop & Role Routes** | **P0** | `AcademicContentReviewPanel.ts`, `router.ts` | Single `403` error rendered cleanly (0 retry storm); `REVIEWER` routes to `#/teacher/review`; hide review link from unauthorized roles. |
| **PR-03B: Centralized Std 11–12 Scope Policy & Remove Grade 10 Defaults** | **P0** | `product_scope.py`, `auth.py`, `security.py`, `exams.py`, `longitudinal.py`, `authService.ts`, `Login.ts`, `LandingView.ts`, `AppShell.ts` | `0` visible Standard 10 strings on active landing/auth/onboarding/dashboard/exams/pyqs; demo student migrated/updated to Grade 11 (backup-first); `#/student/pyqs` loads cleanly without redirect. |
| **PR-03C: Promote Std 11–12 Staging Content & Draft Initial MCQs** | **P0** | `ce3b_staging.db` → `data/edunavika_runtime.db` | Approved/reviewed Std 11–12 Physics/Chemistry/Biology/Maths passages promoted with provenance; initial Std 11–12 `DRAFT` MCQs created for reviewer QA. |
| **PR-03D: Re-Anchor Longitudinal Pilot & Remove Read Side-Effect** | **P1** | `research_pilot_readiness_service.py`, `longitudinal.py` | Pilot topics anchored to Std 11–12; `GET` overview endpoints are strictly read-only. |
| **PR-03E: PYQ Hygiene & Official Topic Mapping** | **P1** | `data/edunavika_runtime.db` (backup-first) | `228` dup legacy rows superseded (`29` unmatched kept); `JEE_ADV_2025_P1_EN` relabeled `P2`; `exam_subjects` / `exam_topics` populated. |

---

## 6. Database Integrity Check (Untouched During PR-02)
- `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `D:\EduNavika\data\edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
