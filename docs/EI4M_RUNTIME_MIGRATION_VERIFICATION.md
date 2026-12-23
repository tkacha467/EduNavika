# EI-4M — Controlled Runtime Migration Verification

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Target Database:** `D:\EduNavika\data\edunavika_runtime.db`
**Migration Applied:** `l8a9b0c1d2e3` -> `m9b0c1d2e3f4`
**Status:** **`MIGRATION_AND_VERIFICATION_PASS`**

> PostgreSQL and protected historical database `D:\EduNavika\edunavika.db` were **not** modified. No live LLM generation, automatic approvals, full regression, commit, or push were performed.

## 1. Pre-Migration Safety Checks
- **Active EduNavika database writers:** `0` running (`Get-CimInstance Win32_Process` verified).
- **Runtime baseline SHA-256 matched preflight:** `599D54306F2AE1E74ABB0F223B90330D83476787D8D42506979975612958C3A9` (revision `l8a9b0c1d2e3`).
- **Rollback backup SHA-256 verified:** `943FA0BA0C723B4FC5CB3420347C3DC72FD12416E71633CBABDDDF118DBE2544` (`D:\EduNavika\backups\edunavika_runtime_pre_ei4m_20261221_212411.db`).
- **Historical DB SHA-256 verified:** `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

## 2. Post-Migration Verification Evidence

| Metric | Value |
|---|---|
| Path | `D:\EduNavika\data\edunavika_runtime.db` |
| Revision before -> after | `l8a9b0c1d2e3` -> `m9b0c1d2e3f4` |
| Size after | `5,566,464` bytes |
| SHA-256 after | `15182D6403E5D3EE6E027881C0F06C4DC08AC36EE799D5A05152A661A28809A4` |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | `0` errors |
| Tables before -> after | `51` -> `53` |
| All 50 pre-existing non-alembic table row counts preserved | `True` |
| `mcq_draft_batches` | `39` cols (`orm_exact_match: true`), `7` indexes, `uq_mcq_draft_batches_idempotency_key`, `4` FKs, `0` rows |
| `mcq_draft_batch_slots` | `7` cols (`orm_exact_match: true`), `2` indexes, `uq_mcq_draft_batch_slot`, `2` FKs, `0` rows |
| Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256 | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**) |

## 3. Bounded Read-Only API Smoke Test
Run with `DATABASE_URL=sqlite:///file:D:/EduNavika/data/edunavika_runtime.db?mode=ro&uri=true` and `DISABLE_BACKGROUND_FINALIZER=1`:
- `GET /health` -> **`200`**
- `GET /api/v1/curriculum/catalog` (unauth) -> **`401`** (auth guard active)
- `GET /api/v1/academic-review/mcq/batches` (unauth) -> **`401`** (RBAC guard active)
- `GET /api/v1/academic-review/mcq-queue` (unauth) -> **`401`** (RBAC guard active)
- Result: **`EI-4M READ-ONLY API SMOKE TEST: PASS`**

## 4. Rollback Asset Retained
- Verified backup remains intact at `D:\EduNavika\backups\edunavika_runtime_pre_ei4m_20261221_212411.db` (SHA-256 `943FA0BA0C723B4FC5CB3420347C3DC72FD12416E71633CBABDDDF118DBE2544`).
- Controlled downgrade to `l8a9b0c1d2e3` was previously verified on a disposable clone in EI-4R.

## 5. Remaining Items
- PostgreSQL test database (`edunavika_pg_test`) has not yet been upgraded to `m9b0c1d2e3f4`.
- Live LLM batch execution remains disabled by default (`EDUNAVIKA_ALLOW_LIVE_BATCH_LLM=false`).
