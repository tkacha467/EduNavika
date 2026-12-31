# EduNavika Final Screen & Route Inventory (UI-12)

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Architecture:** Vanilla TypeScript + Vite 6.4.6 SPA (`frontend/src/routes/router.ts`, `frontend/src/layouts/AppShell.ts`)

---

## 1. Public & Authentication Routes
| Route / Hash | View / Entrypoint | Role Access | Verification Status |
|---|---|---|---|
| `#/landing` | Public Landing Page | Public (unauthenticated) | Verified in UI-02, UI-12 (`01_landing_1440.png`) |
| `#/login` | Sign-In View | Public | Verified live across Student, Teacher, Reviewer |
| `#/register` | Student Registration | Public | Verified in UI-02 |
| `#/onboarding` | Class 11–12 & Exam Goal Setup | Authenticated Student | Verified in UI-02, UI-07 |

---

## 2. Student Workspace Routes
| Route | Sidebar Group | Primary Function | Verification Status |
|---|---|---|---|
| `student/dashboard` | Home | Simple Daily Home, Today's Revision, Progress Summary, AI Tutor Card | Verified (UI-03, UI-12, 14 viewports) |
| `student/learning` | Learn | Class 11–12 Subject -> Chapter -> Lesson Workspace | Verified (UI-04, UI-12) |
| `student/concept-lab` | Learn | Interactive Simulations & Grounded Learning Copilot | Verified (UI-09, UI-12) |
| `student/practice` | Practice | Adaptive Practice & Interactive Question Learning | Verified (UI-06, UI-12) |
| `student/knowledge` | Practice / Progress | Simplified Topic-by-Topic Progress (`studentKnowledge`) | Verified (UI-08, UI-12) |
| `student/mistakes` | Practice | Mistake Notebook with Filter & Evidence Status | Verified (UI-08, UI-12) |
| `student/revision` | Revise | Capacity-Constrained Revision Planner & Calendar | Verified (UI-05, UI-12) |
| `student/pyqs` | Exams | Previous-Year Papers Archive & Syllabus Explorer | Verified (UI-07, UI-12) |
| `student/exams` | Exams | Timed Exam Builder, Instructions Gate, Mobile CBT & Results | Verified (UI-07, UI-08, UI-12) |
| `student/analytics` | Progress | My Progress, Subject Performance, Attention Topics & Exam History | Verified (UI-08, UI-12) |
| `student/settings` / `student/profile` | Profile | Class 11–12 Scope, Language (`en`/`hi`/`gu`), Account Settings | Verified (UI-02, UI-12) |
| Topbar `AI Tutor` Drawer | Global | Textbook-Grounded AI Tutor (`openAIPanel`, CBT-isolated) | Verified (UI-09, UI-12) |

---

## 3. Teacher, Reviewer & Administrator Routes
| Route | Role Access | Primary Function | Verification Status |
|---|---|---|---|
| `teacher/dashboard` | `teacher`, `admin` | Class Overview, Cohort Selector, Topic Performance, Roster, Drilldown, Assignments | Verified (UI-10, UI-12) |
| `teacher/classes` | `teacher`, `admin` | Assigned Institutional Class Sections | Verified (UI-10) |
| `teacher/students` | `teacher`, `admin` | Searchable/Filterable Enrolled Student Roster & Drilldown | Verified (UI-10) |
| `teacher/assessments` | `teacher`, `admin` | Teacher Assessments Overview | Verified (UI-10) |
| `teacher/analytics` | `teacher`, `admin` | Cohort Analytics & Participation | Verified (UI-10) |
| `teacher/review` | `reviewer`, `teacher`, `admin` | Question & Diagram Verification Gate + Academic Content Review + MCQ QA Gate | Verified (UI-11, UI-12) |
| `teacher/research-adaptive` | `admin` (RBAC-gated) | Research & Diagnostics View | Role-gated (`AppShell.ts`, `router.ts`) |
