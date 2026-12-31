# EduNavika — SYNC-04 Final Regression Report

No application source code was modified between the final SYNC-03 validation run and SYNC-04 acceptance; all live runtime and browser checks ran directly against the post-SYNC-03 candidate state.

| Validation Area | Result |
|---|---|
| Backend 33-suite regression (`D:\EduNavika_Integration\.venv`) | **`178 passed, 7 skipped, 0 failed`** (`0` deterministic failures) |
| Frontend `tsc --noEmit` | **PASS (`0` errors)** |
| Frontend Vitest (`31` files) | **`147 / 147` PASS** |
| Frontend `vite build` | **PASS (`1.33s`)** |
| Ruff lint (SYNC-03/04 modified Python files) | **PASS** |
| `pip check` | **PASS (`No broken requirements found.`)** |
| `npm audit --omit=dev` | **PASS (`0` production vulnerabilities)** |
| Isolated live API E2E + restart persistence (`156` OpenAPI routes) | **PASS** (`16/16` API & security assertions) |
| Playwright responsive E2E (`msedge`, `7` captures) | **PASS** (`0` overflows, `0` console errors, `0` page errors) |
| SQLite Alembic rehearsal (`n0c1d2e3f4a5` ↔ `p1q2r3s4t5u6`) | **PASS** |
| PostgreSQL 17.12 live rehearsal | **BLOCKED** (`EDUNAVIKA_PG_TEST_URL` unset) |
