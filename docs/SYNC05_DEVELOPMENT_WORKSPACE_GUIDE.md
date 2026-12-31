# EduNavika — SYNC-05 Future Development Workspace Guide

## 1. Recommended Active Workspace

Use **`D:\EduNavika_Integration`** on branch **`integration/isha-tushar-sync`** as the active development workspace going forward. Keep `D:\EduNavika` (`feat/isha-curriculum-intelligence` @ `a60d96e`) intact and untouched until remote publishing and real-corpus restoration are complete.

## 2. Environment Locations

- **Python interpreter:** `D:\EduNavika_Integration\.venv\Scripts\python.exe` (`Python 3.11.9`, `55` core packages, `pip check` clean).
- **Frontend dependencies:** `D:\EduNavika_Integration\frontend\node_modules` (installed via `npm ci`).
- **Database configuration:** Use isolated disposable SQLite DBs for dev/testing or an owner-provisioned non-production `EDUNAVIKA_PG_TEST_URL` for PostgreSQL 17.12. Never point dev or test runs at `D:\EduNavika\edunavika.db`, `data/edunavika_runtime.db`, or `data/ce3b_staging.db`.
- **Read-only corpus assets:** `GSEB-Dataset/Dataset/Dataset/{jee,neet}/*.pdf` remain in `D:\EduNavika` (`52` JEE, `12` NEET).
- **Tracked manifest equivalent:** `data/manifests/canonical_curriculum_manifest_v2_proposed.json`.

## 3. Safe Remote Publishing (When Owner Approves)

```powershell
cd D:\EduNavika_Integration
git push -u origin integration/isha-tushar-sync
```

Open a PR into the target integration branch for final review. Do **not** force-push or merge into `main`/`master` directly.
