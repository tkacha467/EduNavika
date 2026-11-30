# EduNavika — Review 1 Five-Minute Faculty Demonstration Guide

## Pre-Demo Checklist
1. Start backend against a disposable/migrated demo DB (never expose secrets or mutate `edunavika.db`).
2. Start frontend (`npm run dev` or `npm run preview` in `frontend/`).

## 5-Minute Walkthrough Script

1. **Minute 0:00–1:00 — Landing Page (`#/landing`)**
   - Point out the hero: *"Learn Smarter. Remember Longer. Perform Better."*
   - Explain the 4 supported exam scopes (GSEB Standard 10, JEE Main, JEE Advanced, NEET UG) and strict Standard 10 vs. Class 11–12 isolation.
2. **Minute 1:00–2:15 — Review 1 Showcase (`#/review1`)**
   - Click **View Review 1 Showcase**.
   - Walk through: (1) System Architecture (`TypeScript + Vite -> FastAPI -> Services -> SQLAlchemy -> DB`), (2) Data Pipeline (`LearningEvents -> PointInTimeFeatureExtractor -> Rule-Based Mastery/Decay -> Revision Queue`), (3) Proposed 5-Round Protocol (clearly labeled *Planned Research Architecture*), and (4) Audit-Verified Implementation & Test Evidence.
3. **Minute 2:15–3:00 — Registration, Onboarding & Login (`#/register`, `#/onboarding`, `#/login`)**
   - Show clean credential forms with password visibility toggle (no hardcoded credentials).
   - Demonstrate Standard 10 vs. Class 11–12 onboarding (Standard 10 hides JEE/NEET).
4. **Minute 3:00–4:15 — Student Dashboard, Curriculum & Adaptive Practice (`#/student/dashboard`, `#/student/learning`, `#/student/practice`)**
   - Answer the 3 dashboard questions: *What should I study today? Which topics require improvement? What should I revise next?*
   - Open a chapter/topic and submit a practice question to show `LearningEvent` recording and textbook-grounded explanation.
5. **Minute 4:15–5:00 — Knowledge Analytics, Revision & CBT (`#/student/analytics`, `#/student/revision`, `#/student/assessments`, `#/teacher/review`)**
   - Show rule-based mastery distribution, decay signals, and the **"Rule-Based Engine & Planned Research Enhancements"** card.
   - Briefly show the timed CBT interface (`+4/-1` server-authoritative scoring) and the live PYQ `Question Review` portal (`#/teacher/review`).
