# EduNavika — Frontend Route Status Matrix

| Route | Role / Access | Backend Integration | Status | Notes |
|---|---|---|---|---|
| `#/landing` | Public | N/A | **Implemented** | Hero, exam scopes, workflow, honest status |
| `#/login` | Public | `POST /auth/login`, `/auth/forgot-password` | **Implemented** | Password toggle, zero hardcoded credentials |
| `#/register` | Public | `POST /auth/register` + `/auth/login` | **Implemented** | 12-char password validation |
| `#/onboarding` | Authenticated Student | `examService` + user context | **Implemented** | Enforces Std 10 vs Class 11–12 boundary |
| `#/reset-password` | Public | `POST /auth/reset-password` | **Implemented** | Token + password confirmation |
| `#/review1` | Public / Authenticated | Read-only static showcase | **Implemented** | 9 academic sections, zero PII/local paths |
| `#/student/dashboard` | Student | `AdaptiveService` | **Implemented** | Next practice, mastery, revision queue |
| `#/student/learning` | Student | `CurriculumService`, `ContentService` | **Implemented** | Subject -> Chapter -> Topic -> Study |
| `#/student/practice` | Student | `AdaptiveService`, `ExplanationService` | **Implemented** | Adaptive MCQ solving & explanations |
| `#/student/pyqs` | Class 11–12 Student | `CompetitiveService` | **Implemented** | Blocked for Class 10 in router & backend |
| `#/student/assessments` | Student | `CompetitiveService` (`/assessments/*`) | **Implemented** | Server-authoritative timed CBT |
| `#/student/analytics` | Student | `AdaptiveService` (`/progress`) | **Implemented** | Includes Planned Research Enhancements card |
| `#/student/revision` | Student | `AdaptiveService` (`/revision-plan`) | **Implemented** | Rule-based spaced revision queue |
| `#/student/knowledge`, `skills`, `weak`, `timeline`, `achievements` | Student | `AdaptiveService` | **Implemented** | Telemetry-driven views |
| `#/student/timetable`, `notifications` | Student | Static reference fallback (`studentData.ts`) | **Partial** | No dedicated backend timetable/notif table |
| `#/teacher/review` | Teacher / Reviewer | `GET/POST /competitive/questions/*` | **Implemented** | Live PYQ verification & audit logs |
| `#/teacher/dashboard`, `classes`, `students`, `analytics`, `assignments`, `attendance`, `content` | Teacher | Empty static arrays (`teacherData.ts`) | **Partial** | Honest empty states; awaits teacher cohort schema |
