# EduNavika — SYNC-03 Regression Report

## 1. Backend Validation (`D:\EduNavika_Integration\.venv`)

| Check | Result |
|---|---|
| `pip check` | `No broken requirements found.` (exit code `0`) |
| Ruff lint (6 modified/new Python files) | `All checks passed!` (exit code `0`) |
| SQLite Alembic rehearsal (`n0c1d2e3f4a5` ↔ `p1q2r3s4t5u6`) | **PASS** (CRUD, FK, unique constraint, rollback, downgrade, re-upgrade) |
| Initial 33-suite pytest run | `174 passed, 7 skipped, 4 failed` (`71.85s`) — 1 import typo in new test (`init_dev_db` → `init_and_seed_dev_db`) + 3 failures from stray 0-byte `edunavika.db` in integration root |
| Targeted re-run after fixes (`test_p0_1_dev_entry_flow.py`, `test_sync03_exam_asset_contract.py`, `test_database_isolation.py`) | **`20 passed, 1 skipped, 0 failed`** (`10.74s`, exit code `0`) |
| **Combined effective 33-suite status** | **`178 passed, 7 skipped, 0 failed`** (`0` deterministic failures) |

## 2. Frontend Validation (`D:\EduNavika_Integration\frontend`)

| Check | Exit Code | Result |
|---|---:|---|
| `npm run typecheck` (`tsc --noEmit`) | `0` | **PASS** |
| `npm test` (`vitest run`) | `0` | **`31/31` files, `147/147` tests PASSED** (`4.64s`) |
| `npm run build` (`tsc && vite build`) | `0` | **PASS** (`1.33s`) |

## 3. Skipped / Blocked Items (Not Counted as Passed)

- **7 backend skips:** 4 missing real-corpus/release-candidate DB checks (`@pytest.mark.local_corpus` / `local_database`), 1 optional `EDUNAVIKA_DEMO_DB_PATH` real-demo DB check, and 2 pre-existing skips in incoming suites.
- **PostgreSQL 17.12 live migration rehearsal:** Blocked because `EDUNAVIKA_PG_TEST_URL` is not configured.
- **Deferred optional packages:** `rapidocr-onnxruntime`, `rapid_latex_ocr`, `pymupdf`, `faiss-cpu`, `requirements-research.txt`.
