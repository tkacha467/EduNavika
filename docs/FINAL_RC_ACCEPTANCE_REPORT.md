# FINAL-RC — Integrated Product Consolidation & Acceptance Report

**Date:** 2026-12-28  
**Branch / Baseline:** `main` @ `13fa232` (under `K.3` engineering freeze)  
**Verdict:** `FINAL_RC_CONSOLIDATED_AND_VERIFIED / HUMAN_APPROVAL_GATE`  
**Active Production Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`, `0` enrolled participants)

---

## 1. One-Command Launch & Demo Accounts

### Launch Command
```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_release_candidate.ps1
```
- Starts **Backend** at `http://127.0.0.1:8013` (`ENV=demo`, `ALLOW_DEV_DEMO_FIXTURES=true`, `DATABASE_URL=sqlite:///./data/demo/edunavika_final_rc.db`).
- Starts **Frontend** at `http://127.0.0.1:3013`.

### Demo Accounts (Local Demo DB Only)
| Role | Email | Password | Portal Access |
|---|---|---|---|
| Student | `student_demo@edunavika.local` | `DemoPass123!` | Student Dashboard, Learning, Practice, CBT, Revision, Knowledge Analytics |
| Teacher | `teacher_demo@edunavika.local` | `DemoPass123!` | Teacher Cohorts & Institutional Intelligence (`403` on Reviewer Queue) |
| Reviewer | `reviewer_demo@edunavika.local` | `DemoPass123!` | Academic Review Queue |

---

## 2. Consolidated Database Inventory (`data/demo/edunavika_final_rc.db`)

Consolidated from `edunavika_content04_rc.db` (`47` LCs, `126` MCQs) + `edunavika_ce6_rc.db` (`11` CE.6 generated `DRAFT` variants):
- **Size:** `2,646,016` bytes | **Alembic Revision:** `n0c1d2e3f4a5` (`55` SQLite tables)
- **Curriculum:** `106` active chapters, `1,249` active Std 11–12 PCMB topics (`0` Std 9–10)
- **Content & Assessments:** **`47`** learning contents (`ED-CONTENT-04`), **`137`** MCQs (`126` `ED-CONTENT-04` + `11` `CE.6` variants)
- **Eligibility & Research Isolation:** **`0`** `formal_assessment_eligible` MCQs, **`0`** non-`DRAFT` MCQs, **`0`** overlap with the `120`-item research bank (`research_bank_stem_overlap = 0`)
- **Integrity:** `PRAGMA integrity_check = ok`, `foreign_key_check = 0`

---

## 3. Integrated Browser Verification (`data/processed/reports/final_rc_e2e_report.json`)

Executed on `2026-12-28` in headless Microsoft Edge (`13s`, `0` network failures) against a disposable copy of `edunavika_final_rc.db`:
- **Cold-Start & Registration:** `POST /api/v1/auth/register` (`201`), `login` (`200`), `knowledge-profile` (`total_topics_tracked = 0`), `exams/navigator` (`consistency_status = "INACTIVE_7D"`, `scientific_ml_predictions = "NOT_READY"`).
- **Curriculum & Adaptive Practice:** `GET /api/v1/curriculum/hierarchy?grade=11` (`200`, `4` subjects), `adaptive-mcq/next` (`200`), `submit` (`200`), duplicate replay (`200`).
- **Revision, CBT & Knowledge Analytics:** `complete-assessment` (`200`), `schedule` (`200`, `high_count = 1`), `exams/start` `FULL_MOCK` (`200`), `mistake-notebook` (`200`), `learning-profile` (`200`).
- **Database Persistence Confirmed:** `learning_events = 1` (replay deduplicated), `revision_plans = 1`, `competitive_assessment_sessions = 1`.
- **Teacher & Reviewer Portals + RBAC:** Teacher `my-cohorts` (`200`), Teacher → `academic-review/queue` (`403`), Reviewer `academic-review/queue` (`200`).
- **Screenshots (`data/processed/reports/screenshots_final_rc/`):** `01_student_dashboard.png`, `02_cbt_exam_workspace.png`, `03_knowledge_analytics.png`, `04_teacher_portal.png`, `05_reviewer_portal.png`.

---

## 4. Protected Databases & Release Gates

- **Protected Databases:** `edunavika.db`, `data/edunavika_runtime.db`, `ce3b_staging_reconstructed.db`, and `ce3b_staging_work.db` all verified `sha256_match: true`, `PRAGMA integrity_check: ok`.
- **Remaining Gates:** Human academic review (`0` approved items, `0` `CLEARED_PUBLICATION_RIGHTS`), institutional/guardian approvals (`0` enrolled participants), Docker/PostgreSQL 17 host provisioning, post-freeze `python-jose` → `PyJWT` migration, and `pymupdf` AGPL/publisher clearance.
