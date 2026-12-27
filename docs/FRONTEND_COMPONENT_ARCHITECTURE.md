# EduNavika Frontend Component Architecture (`ED-UI-01`)

- **Stack:** Vanilla TypeScript + Vite 6 + Vitest (`frontend/package.json`).
- **Shell & Routing:** `frontend/src/layouts/AppShell.ts` (role-aware sidebar, breadcrumbs, global search, exam/language selectors, mobile bottom nav, skip-link) + `frontend/src/routes/router.ts` (hash router with role guards).
- **Feature Modules:**
  - `features/auth/` (`LandingView.ts`, `Login.ts`)
  - `features/student/` (`StudentViews.ts`, `ExamWorkspace.ts`, `AdaptivePracticeCard.ts`, `LearningProfileCard.ts`, `MistakeNotebook.ts`, `ConceptLab.ts`, `CopilotDrawer.ts`)
  - `features/teacher/` (`TeacherViews.ts`, `ReviewerView.ts`, `AcademicContentReviewPanel.ts`)
  - `features/research/` (`ResearchAdaptiveDashboard.ts` — gated behind `ENABLE_RESEARCH_ADAPTIVE_API=False`).
