# EduNavika Release Candidate Startup Guide (`ED-RC-01`)

> [!IMPORTANT]
> This guide starts an **isolated release candidate** backed by `data/demo/edunavika_release_candidate.db`. It is **not** production-ready and never connects to `data/edunavika_runtime.db` or `edunavika.db`.

## 1. One-Command Startup (Windows PowerShell)
```powershell
.\scripts\run_release_candidate.ps1
```
- **Backend:** `http://127.0.0.1:8013` (`ENV=demo`, `ALLOW_DEV_DEMO_FIXTURES=true`, `DATABASE_URL=sqlite:///./data/demo/edunavika_release_candidate.db`)
- **Frontend:** `http://127.0.0.1:3013` (proxying `/api` to `127.0.0.1:8013`)
- Press **Enter** in the terminal to stop both processes cleanly.

## 2. Demo Accounts (Isolated RC Database Only)
- **Student (Std 11):** `student_demo@edunavika.local` / `DemoPass123!`
- **Teacher:** `teacher_demo@edunavika.local` / `DemoPass123!`
- **Reviewer:** `reviewer_demo@edunavika.local` / `DemoPass123!`

## 3. Reproducible Browser E2E Verification
```powershell
.\.venv\Scripts\python.exe -u scripts/ed_rc_01_browser_e2e.py
```
Outputs `data/processed/reports/ed_rc_01_student_browser_lifecycle.json` and 5 screenshots in `data/processed/reports/screenshots_ed_rc_01/`.
