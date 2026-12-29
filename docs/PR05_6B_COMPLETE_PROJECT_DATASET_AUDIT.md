# EduNavika — PR-05.6B Complete Project-Wide Dataset Directory Verification

**Date:** 2026-12-28  
**Scope:** Entire `D:\EduNavika` tree (read-only), excluding only `.git/`, `.venv/`, `venv/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `dist/`, `__MACOSX/`, and `._*`.  
**Machine-readable newly discovered list:** [PR05_6B_NEWLY_DISCOVERED_ASSETS.csv](file:///D:/EduNavika/docs/PR05_6B_NEWLY_DISCOVERED_ASSETS.csv) (`72` rows)

---

## 1. Reconciliation With PR-05.6 (`767` vs. `1,086` Project-Wide Files)

- **Was PR-05.6's `767`-file inventory complete for *raw textbook & JEE/NEET exam PDFs*?** **YES** — all `93` educational PDFs live exclusively inside `GSEB-Dataset/`.
- **Was it complete for *all* matching files across `D:\EduNavika`?** **NO** — `1,086` matching files exist project-wide (`319` outside `data/` + `GSEB-Dataset/`). The `72` non-doc/non-PNG newly catalogued entries are primarily database backups (`14` `.db` files under `backups/`), `edunavika.db`, historical reports under `backups/milestone_2_pre_cleanup/reports/`, `output/` (`2` `.docx`, `1` `.pdf`), and `docs/` (`1` `.pdf`, `2` `.csv`).
- **Unreadable entries:** `0`.

## 2. File Counts by Top-Level Directory (`1,086` Total)

| Directory | Total | Breakdown by Extension |
| :--- | ---: | :--- |
| `<ROOT>` | 7 | `.md`: 3, `.db`: 1 (`edunavika.db`), `.txt`: 3 |
| `GSEB-Dataset/` | 95 | `.pdf`: 93, `.csv`: 1, `.json`: 1 |
| `MD's/` | 18 | `.md`: 18 |
| `backend/` | 41 | `.png`: 41 |
| `backups/` | 41 | `.db`: 14, `.json`: 15, `.md`: 10, `.txt`: 2 |
| `data/` | 675 | `.png`: 389, `.json`: 268, `.md`: 10, `.db`: 3, `.jsonl`: 3, `.csv`: 2 |
| `docs/` | 179 | `.md`: 175, `.csv`: 2, `.json`: 1, `.pdf`: 1 |
| `frontend/` | 3 | `.json`: 3 (`frontend/public/` exists, no target dataset files) |
| `output/` | 27 | `.png`: 21, `.md`: 3, `.docx`: 2, `.pdf`: 1 |

## 3. Searched Target Directory Names
- **Present:** `data/`, `GSEB-Dataset/`, `frontend/public/`.
- **Not present:** `dataset/`, `datasets/`, `GSEB_Dataset/`, `JEE/`, `NEET/`, `JEE-NEET/`, `question_bank/`, `question-bank/`, `textbooks/`, `books/`, `resources/`, `assets/`, `raw/`, `processed/`, `staging/`, `research/`, `training_data/`, `test_data/`, `backend/data/`, `backend/datasets/`.

## 4. Duplicate PDF Groups (Size + Full SHA-256)
**Total duplicate PDF groups:** **`1`**
- `45,273,805` bytes | SHA-256 `7a6e43c4632fb53f...`
  - `GSEB-Dataset/STD-11th/Std-11_Maths_EnglishMedium.pdf`
  - `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Maths_EnglishMedium.pdf`

## 5. Git Tracking & Ignore Status
- **`data/*`** and **`GSEB-Dataset/`** and **`backups/`** and **`*.db`** are excluded from version control via `.gitignore`.
- No secrets or `.env` contents were read or exposed.

## 6. Protected Database Checksums (Unchanged)
- `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `D:\EduNavika\data\edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `D:\EduNavika\data\ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
