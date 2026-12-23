# EI-6M — Controlled Runtime Migration Verification

**Date:** 2026-12-23  
**Target Database:** `D:\EduNavika\data\edunavika_runtime.db`  
**Upgrade:** `m9b0c1d2e3f4` → `n0c1d2e3f4a5`  
**Verdict:** **`MIGRATION_SUCCESS / VERIFIED`**

## 1. Preconditions Verified
- **Active writers:** `0` running `python`, `uvicorn`, `gunicorn`, or `sqlite` processes (verified via `Get-Process`). Note: `Get-CimInstance Win32_Process` was blocked by sandbox CIM access. Sidecars `edunavika_runtime.db-shm` (`32,768` bytes) and `edunavika_runtime.db-wal` (`0` bytes) were present from the read-only preflight WAL open with zero active writers.
- **Pre-migration runtime DB:**
  - SHA-256: `15182D6403E5D3EE6E027881C0F06C4DC08AC36EE799D5A05152A661A28809A4`
  - Size: `5,566,464` bytes
  - Alembic revision: `m9b0c1d2e3f4`
  - `PRAGMA integrity_check`: `ok`
  - `PRAGMA foreign_key_check`: `[]` (`0` errors)
- **Verified SQLite Backup (Backup API):**
  - Path: `D:\EduNavika\backups\edunavika_runtime_pre_ei6m_20261223_060900.db`
  - SHA-256: `E97F7F513A4355A1B70F166C1A69515AD5E6E25ECE499735A3DFC742759B6F6D`
  - Size: `5,566,464` bytes
  - Alembic revision: `m9b0c1d2e3f4`
  - `PRAGMA integrity_check`: `ok`, `PRAGMA foreign_key_check`: `[]`
  - **Record-content parity:** Exact SHA-256 match of sorted JSON row dumps across all **`53/53`** tables (`backup_record_content_parity_exact_match = true`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`):** SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

## 2. Migration Execution & Post-Upgrade Verification
Executed with explicit `DATABASE_URL=sqlite:///D:/EduNavika/data/edunavika_runtime.db` via Alembic (`m9b0c1d2e3f4` → `n0c1d2e3f4a5`).

| Check | Result |
|---|---|
| Target Alembic revision | **`n0c1d2e3f4a5`** |
| Post-upgrade size | `5,570,560` bytes |
| Post-upgrade SHA-256 | `282FBB2D7AC7B26E50D611B9A3010607B7FC62C6E4F1554CDCDA9E3AF0E4CB04` |
| `PRAGMA integrity_check` | **`ok`** |
| `PRAGMA foreign_key_check` | **`[]` (0 errors)** |
| Preserved table record-content hashes | **`52/52`** non-`alembic_version` tables exact SHA-256 match (`mismatched_tables = []`) |
| `learning_events.idempotency_key` | `VARCHAR(128)`, `nullable = true` |
| Unique index | `uq_learning_events_idempotency_key` (`unique = true`, `column_names = ["idempotency_key"]`) |
| ORM / schema parity | **`52/52`** ORM tables match **`52/52`** DB tables (`missing_in_db = []`, `extra_in_db = []`, `column_diffs = {}`) |
| Backup unchanged | SHA-256 `E97F7F513A4355A1B70F166C1A69515AD5E6E25ECE499735A3DFC742759B6F6D` |
| Protected historical DB unchanged | SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` |

## 3. Read-Only Application Smoke Test
Executed against `sqlite:///D:/EduNavika/data/edunavika_runtime.db` with `ENV=testing` and `DISABLE_BACKGROUND_FINALIZER=1` (no startup sweep or background finalizer writers):
- `GET /health` → **`200`**
- `GET /api/v1/curriculum/catalog` → **`401`** (authentication guard active)
- `GET /api/v1/curriculum/standards` → **`404`**
- ORM read-only queries succeeded: `standards=3`, `chapters=137`, `topics=511`, `mcq_questions=146`, `learning_events=0`, `learning_events_with_key=0` (confirms `LearningEvent.idempotency_key` is queryable cleanly).
- Runtime DB SHA-256 unchanged after smoke test: `282FBB2D7AC7B26E50D611B9A3010607B7FC62C6E4F1554CDCDA9E3AF0E4CB04`.
- Protected historical DB SHA-256 unchanged: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

## 4. Not Performed in EI-6M
- No changes to `D:\EduNavika\edunavika.db` or existing backups.
- No PostgreSQL migration or credential access.
- No full regression, model training, automatic approvals, commit, or push.

## 5. Rollback Reference
If rollback is ever required, preserve the current runtime file for forensic review and restore `D:\EduNavika\backups\edunavika_runtime_pre_ei6m_20261223_060900.db` (SHA-256 `E97F7F513A4355A1B70F166C1A69515AD5E6E25ECE499735A3DFC742759B6F6D`, revision `m9b0c1d2e3f4`), or run Alembic downgrade to `m9b0c1d2e3f4`.
