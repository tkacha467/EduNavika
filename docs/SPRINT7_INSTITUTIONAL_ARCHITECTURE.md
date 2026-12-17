# EduNavika — Sprint 7A: Teacher & Institutional Intelligence Architecture

**Date:** 2026-12-17
**Branch:** `feat/longitudinal-assessment-engine`
**Baseline Commit:** `ce66fba` (`732` backend passed, `5` skipped; `72` frontend passed)
**Sprint 7 Final Alembic Head:** `j6e7f8a9b0c1`
**Protected Historical Asset (`edunavika.db`):** `b2c3d4e5f6a7`, SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged)

---

## 1. Executive Summary & Architectural Principles

Sprint 7A defines the **Teacher & Institutional Intelligence Architecture** before any database migration or feature code is written. It bridges EduNavika's validated student intelligence engines (Sprint 1–6) with multi-tenant institutional classrooms while enforcing:

1. **Zero Service Duplication:** Reuse `LearningNavigatorService`, `ChapterExamService` (Mistake Notebook, Concept Performance Map), `CurriculumPromotionService`, `AcademicReviewService`, and `RevisionPlan` rather than building parallel analytics or scoring engines.
2. **Fail-Closed Tenant & Assignment Isolation:** Teachers may only inspect cohorts, students, mistakes, and revisions for `(institution_id, academic_year_id, section_id, subject_id)` assignments explicitly granted to them. Institutional Admins are scoped strictly to their own `institution_id`.
3. **Epistemic Honesty:** Never fabricate classroom averages, mastery scores, or retention probabilities. Strictly separate **Observed Learning Evidence**, **Deterministic Indicators**, and **Scientific ML Predictions (`NOT_READY`)**.
4. **Consent & Research Separation:** Ordinary classroom teaching and intervention logging operate under institutional enrollment authorization, completely separate from `STRICT_RESEARCH` longitudinal consent (`ResearchPseudonym` / `LongitudinalCycle`).

---

## 2. Existing Architecture Audit & Capability Matrix

### 2.1 Audit Findings
- **Data Models (`backend/app/models/core_models.py`, `adaptive_models.py`):**
  - `TeacherProfile` (`teacher_profiles`: `id`, `user_id`, `employee_id`) and `TeacherAction` (`teacher_actions`: `teacher_id`, `student_id`, `topic_id`, `action_type`, `note`, `completed_at`) exist.
  - `StudentProfile` (`student_profiles`) only stores flat `standard_id`, nullable string `division`, and `enrollment_number`. There are **no** `institutions`, `academic_years`, `classrooms`, `sections`, `teacher_assignments`, or `student_enrollments` tables.
- **RBAC & Security (`backend/app/core/security.py`, `teacher_actions.py`):**
  - `get_current_teacher`, `get_current_reviewer`, `get_current_admin`, and `verify_teacher_ownership()` are implemented.
  - **Demonstrated Gap:** `POST /api/v1/teacher-actions` checks `verify_teacher_ownership(current_user, teacher)` and verifies `StudentProfile` exists, **but does not verify that the teacher is assigned to that student's institution or section** (cross-cohort/cross-institution IDOR risk once multi-tenant institutions exist). Similarly, `verify_curriculum_standard_access()` grants teachers blanket access across all standards.
- **Reviewer Workflows (`academic_review.py`, `AcademicContentReviewPanel.ts`, `ReviewerView.ts`):**
  - Live API-backed academic review for staged passages, PYQs, and version-bound templates (`TemplateApprovalRecord`) is already implemented.
- **Teacher Frontend (`TeacherViews.ts`, `teacherData.ts`):**
  - `TeacherViews.ts` currently reads empty static arrays (`TEACHER_CLASSES = []`, `TEACHER_STUDENTS = []`, `CLASS_FORGETTING = []`, `TEACHER_ASSESSMENTS = []`, `TEACHER_CONTENT = []`) and has no live teacher API service. Legacy copy references `"forgetting events"` and `"knowledge health"` without distinguishing observed evidence from `NOT_READY` ML predictions.

### 2.2 Capability Matrix

| Capability | Status | Existing Artifacts | Sprint 7 Action |
|---|---|---|---|
| Teacher Profile & Intervention Persistence | **Implemented** | `TeacherProfile`, `TeacherAction`, `teacher_actions.py` | Add institution/assignment scope guard before logging/reading |
| Teacher Ownership & Role Guards | **Implemented** | `get_current_teacher`, `verify_teacher_ownership` | Extend with `verify_institution_access` & `verify_student_cohort_access` |
| Academic Content & PYQ Review | **Implemented** | `academic_review.py`, `AcademicContentReviewPanel.ts` | Coordinate within Teacher/Reviewer navigation (`teacher/review`) |
| Student Learning & Navigator Engines | **Implemented** | `LearningNavigatorService`, `ChapterExamService`, `CurriculumPromotionService` | Aggregate per-section/per-subject in `TeacherIntelligenceService` |
| Institution & Academic Year Hierarchy | **Missing** | None (`StudentProfile.division` string only) | Add normalized relational hierarchy in Sprint 7B |
| Teacher Subject Assignments & Enrollments | **Missing** | None | Add `teacher_assignments` & `student_enrollments` in Sprint 7B |
| Live Teacher Analytics & Cohort Dashboard | **Placeholder** | `TeacherViews.ts` + empty `teacherData.ts` | Replace static arrays with live `teacherService.ts` API calls |
| Teacher Assessment & Revision Coordination | **Partially Implemented** | `assessments.py`, `RevisionPlan` | Scope to assigned sections & expose cohort revision compliance |

---

## 3. Organization Hierarchy & Proposed Database Design

### 3.1 Logical Hierarchy
```text
Institution
 └── AcademicYear (e.g., 2026-2027, is_active)
      └── InstitutionalClass (Standard / Grade 10, 11, 12)
           └── Section (e.g., "11-A Science", capacity, is_active)
                ├── TeacherAssignment (teacher_id, subject_id, role: PRIMARY | CO_TEACHER)
                └── StudentEnrollment (student_id, roll_number, status: ACTIVE | TRANSFERRED | WITHDRAWN)
```

### 3.2 Proposed Tables (Additive Forward Migration from `h4c5d6e7f8a9`)

1. **`institutions`**
   - `id` (PK, `String(36)`), `code` (`String(40)`, unique, indexed), `name` (`String(255)`), `board` (`String(60)`, e.g. `GSEB` / `CBSE` / `NCERT`), `is_active` (`Boolean`, default `True`), timestamps.
2. **`academic_years`**
   - `id` (PK), `institution_id` (`FK -> institutions.id`, `CASCADE`), `label` (`String(32)`, e.g. `"2026-2027"`), `starts_on` (`Date`), `ends_on` (`Date`), `is_current` (`Boolean`).
   - UniqueConstraint: `(institution_id, label)`.
3. **`class_sections`**
   - `id` (PK), `institution_id` (`FK -> institutions.id`, `CASCADE`), `academic_year_id` (`FK -> academic_years.id`, `CASCADE`), `standard_id` (`FK -> standards.id`, `RESTRICT`), `name` (`String(64)`, e.g. `"Section A"`), `stream` (`String(40)`, nullable, e.g. `"Science"`), `is_active` (`Boolean`).
   - UniqueConstraint: `(academic_year_id, standard_id, name)`.
4. **`teacher_assignments`**
   - `id` (PK), `institution_id` (`FK -> institutions.id`, `CASCADE`), `teacher_id` (`FK -> teacher_profiles.id`, `CASCADE`), `section_id` (`FK -> class_sections.id`, `CASCADE`), `subject_id` (`FK -> subjects.id`, `RESTRICT`), `assignment_role` (`Enum: PRIMARY | CO_TEACHER`), `is_active` (`Boolean`).
   - UniqueConstraint: `(teacher_id, section_id, subject_id)`.
5. **`student_enrollments`**
   - `id` (PK), `institution_id` (`FK -> institutions.id`, `CASCADE`), `student_id` (`FK -> student_profiles.id`, `CASCADE`), `section_id` (`FK -> class_sections.id`, `CASCADE`), `roll_number` (`String(40)`, nullable), `status` (`Enum: ACTIVE | TRANSFERRED | WITHDRAWN`), `enrolled_at` (`DateTime(timezone=True)`).
   - UniqueConstraint: `(student_id, section_id)` + check ensuring at most one `ACTIVE` enrollment per `(student_id, academic_year_id)` enforced at service layer.
6. **`institution_memberships`** (Admin & Reviewer institution binding)
   - `id` (PK), `institution_id` (`FK -> institutions.id`, `CASCADE`), `user_id` (`FK -> users.id`, `CASCADE`), `institutional_role` (`Enum: INSTITUTION_ADMIN | TEACHER | REVIEWER`), `is_active` (`Boolean`).
   - UniqueConstraint: `(institution_id, user_id)`.
7. **Profile & Action Extensions (Nullable FKs for Backward Compatibility):**
   - `teacher_profiles.primary_institution_id` (`FK -> institutions.id`, nullable, `SET NULL`).
   - `student_profiles.primary_institution_id` (`FK -> institutions.id`, nullable, `SET NULL`).
   - `teacher_actions.institution_id` (`FK -> institutions.id`, nullable, `SET NULL`) and `section_id` (`FK -> class_sections.id`, nullable, `SET NULL`).

**Migration Strategy:** Purely additive forward Alembic migration (`i5d6e7f8a9b0`, parent `h4c5d6e7f8a9`) targeting `data/edunavika_runtime.db` only. Existing independent students (with `primary_institution_id = NULL`) continue working without forced institutional enrollment. Never run against protected `edunavika.db`.

---

## 4. Institution Isolation, RBAC, Privacy & Consent Boundaries

1. **Tenant Isolation Dependency (`verify_institution_membership`):**
   - Every institutional endpoint extracts `institution_id` from the caller's active `InstitutionMembership` (or validates explicit `institution_id` path/query parameter against membership). Cross-institution access returns `403 Forbidden` (never `404` leakage of existence where avoidable, or uniform `403` on unauthorized scope).
2. **Teacher Cohort Authorization (`verify_teacher_cohort_access`):**
   - A `TEACHER` can only view or act on `student_id` if there exists an active `StudentEnrollment(student_id, section_id, status='ACTIVE')` AND an active `TeacherAssignment(teacher_id, section_id, subject_id, is_active=True)` in the same `institution_id`.
   - `POST /api/v1/teacher-actions` and `GET /api/v1/teachers/{id}/actions` must enforce `verify_teacher_cohort_access` whenever the student belongs to an institution (and block teachers from logging actions for unassigned or cross-institution students).
3. **Student Privacy & Assessment Confidentiality:**
   - Teachers see **aggregated section mastery, topic-level gap counts, unresolved mistake counts, and due revision counts** for their assigned subject(s) only.
   - Teachers cannot access a student's private `ResearchPseudonym` mapping, raw longitudinal research dataset exports, or another teacher's unassigned subjects.
   - Active CBT question snapshots remain protected against premature answer-key leakage.
4. **Consent Boundaries:**
   - **Institutional Learning Authorization:** Covered by school enrollment (`ACTIVE` `StudentEnrollment`) for classroom analytics and `TeacherAction` pedagogical notes.
   - **Longitudinal Research Consent:** Remains strictly opt-in via `LongitudinalCycle` (`STRICT_RESEARCH`) with separate guardian/institutional approval refs; teachers cannot silently enroll students into `STRICT_RESEARCH` cycles.

---

## 5. Teacher Intelligence Features & Epistemic Contract

### 5.1 Three-Tier Evidence Epistemology
Every teacher analytics payload must tag metrics under one of three explicit tiers:
1. **`OBSERVED_EVIDENCE`:** Submitted exam accuracy, attempt counts, unresolved/repeated mistakes from `ChapterExamService.get_mistake_notebook()`, completed vs due `RevisionPlan` items. When `attempt_count == 0`, return `null` accuracy and `evidence_sufficiency = "INSUFFICIENT_OBSERVED_EVIDENCE"` (never `0%` mastery).
2. **`DETERMINISTIC_INDICATORS`:** Rule-based `LearningNavigatorService` priority actions, `CurriculumPromotionService.compute_chapter_readiness()` content availability, and concept gap flags (`NEEDS_PRACTICE` when observed accuracy `< 60%`).
3. **`SCIENTIFIC_ML_PREDICTIONS`:** Explicitly reported as `model_status: "NOT_READY"` (`0` authorized longitudinal observations) until Phase G models are scientifically validated. Zero invented forgetting probabilities or predicted forgetting dates.

### 5.2 Teacher Intelligence Capabilities (Reusing Existing Services)
- **Classroom Performance Analytics:** Aggregates `ChapterExamService` submitted session outcomes + `TopicPerformance` across `ACTIVE` students in `(section_id, subject_id)`.
- **Concept-Wise Learning Gaps:** Aggregates `ChapterExamService.get_concept_performance_map()` per topic in the assigned `subject_id`, surfacing topics with highest `NEEDS_PRACTICE` / unresolved mistake counts.
- **Student Progress Tracking:** Per-student drill-down reusing `LearningNavigatorService.recommend_pathway()` (read-only view for teacher) + `MistakeNotebook` summary + `RevisionPlan` adherence.
- **Observed-Evidence Intervention Recommendations:** Deterministic teacher suggestions (e.g., *"5 students have unresolved mistakes in Projectile Motion — schedule targeted concept review"*) backed by `supporting_evidence` counts and logged via `TeacherAction`.
- **Assessment Management:** Scoped to assigned `(section_id, subject_id)` reusing `ChapterExamService` / `CurriculumPromotionService` readiness checks so teachers cannot assign unapproved/quarantined content.
- **Revision Support:** Displays section-level `RevisionPlan` due/overdue counts and completion rate.
- **Academic Review Coordination:** Links `REVIEWER`-authorized faculty directly to `AcademicContentReviewPanel.ts` (`teacher/review`) with chapter readiness counts.

---

## 6. API Structure & Frontend Navigation

### 6.1 Proposed Backend Endpoints (`/api/v1/institutional/*` & `/api/v1/teacher/*`)
- `POST /api/v1/institutional/institutions` & `POST /api/v1/institutional/academic-years` (`ADMIN` only)
- `POST /api/v1/institutional/sections`, `POST /api/v1/institutional/assignments`, `POST /api/v1/institutional/enrollments` (`INSTITUTION_ADMIN` scoped to own `institution_id`)
- `GET /api/v1/teacher/my-cohorts` (assigned sections, subjects, active enrollment counts)
- `GET /api/v1/teacher/cohorts/{section_id}/analytics?subject_id=...` (observed accuracy, evidence sufficiency, concept gaps, revision compliance, `ml_prediction_status: "NOT_READY"`)
- `GET /api/v1/teacher/cohorts/{section_id}/students/{student_id}/intelligence?subject_id=...` (student observed summary, unresolved mistakes, navigator recommendation, `TeacherAction` history)
- `POST /api/v1/teacher/interventions` (wrapper/extension of `teacher_actions.py` enforcing `verify_teacher_cohort_access`)

### 6.2 Teacher Frontend Navigation (`AppShell.ts` & `TeacherViews.ts`)
Organize `NAV.teacher` around cohesive live-backed views (retiring empty `teacherData.ts` mocks):
- **Overview:** `teacher/dashboard` (Cohort Navigator + At-a-Glance Observed Evidence + `NOT_READY` ML notice)
- **Classrooms:** `teacher/classes` (Assigned Sections & Subjects), `teacher/students` (Roster & Individual Intelligence Drill-down)
- **Curriculum & Review:** `teacher/assessments` (Approved-Content-Gated Assessment Builder), `teacher/review` (`AcademicContentReviewPanel.ts`), `teacher/content` (Readiness & Coverage via `CurriculumPromotionService`)
- **Insights & Support:** `teacher/analytics` (Concept-Wise Gaps), `teacher/revision` (Section Revision Compliance), `teacher/profile`

---

## 7. Security Test Matrix (Sprint 7B–7F)
1. Cross-institution admin access (`Inst A` admin creating/reading `Inst B` section/enrollment) → `403`.
2. Unassigned teacher access (Teacher in `Section A` querying `Section B` student or logging `TeacherAction`) → `403`.
3. Wrong-subject isolation (Physics teacher querying Chemistry student gaps in same section) → `403`.
4. Student calling any `/api/v1/teacher/*` or `/api/v1/institutional/*` endpoint → `403`.
5. Unassessed cohort / zero attempts → `INSUFFICIENT_OBSERVED_EVIDENCE` (`null` accuracy, no `0%` mastery fabrication, `ml_prediction_status: "NOT_READY"`).
6. Teacher cannot enroll students into `STRICT_RESEARCH` longitudinal cycles or read `ResearchPseudonym` mappings → `403`.

---

## 8. Bounded Sprint 7B–7F Implementation Roadmap

| Sprint | Scope | Dependencies | Acceptance Criteria |
|---|---|---|---|
| **Sprint 7B** | Institutional Schema (`i5d6e7f8a9b0`), RBAC & Cohort Isolation | Sprint 7A | 6 new tables + nullable FKs, `verify_institution_membership` & `verify_teacher_cohort_access`, `teacher_actions.py` hardened, 8+ isolation/migration tests pass |
| **Sprint 7C** | `TeacherIntelligenceService` & Live Cohort APIs | Sprint 7B | Reuses `LearningNavigatorService`, `ChapterExamService`, `CurriculumPromotionService`; returns `OBSERVED_EVIDENCE` + `NOT_READY` ML status; API tests pass |
| **Sprint 7D** | Live Teacher Dashboard, Cohort & Student Drill-Down UI | Sprint 7C | `teacherService.ts` + `TeacherViews.ts` wired to live APIs (retiring empty `teacherData.ts`), honest unassessed states, Vitest + `tsc` pass |
| **Sprint 7E** | Assessment Readiness Gating, Revision Compliance & Intervention Logging | Sprint 7C, 7D | Teachers can assign approved-content-only assessments, view section revision compliance, log `TeacherAction` interventions; Playwright Teacher E2E pass |
| **Sprint 7F** | Integrated Teacher + Student Validation & Release Checkpoint | Sprint 7B–7E | Cross-role Playwright E2E (`browser_e2e_sprint7f_integrated.py` PASS), `738 passed, 0 failed, 5 skipped` backend regression, `76/76` Vitest, `vite build` PASS, Alembic head `j6e7f8a9b0c1`, historical DB SHA-256 unchanged |
