# EduNavika — SYNC-02R.4 Preflight Report

**Stage:** SYNC-02R.4 (Controlled Implementation Reconciliation)  
**Timestamp:** 2026-12-31  
**Workspace:** `D:\EduNavika_Integration`  
**Result:** `PREFLIGHT_PASSED`

## 1. Repository & Worktree Verification

| Item | Verified Value | Status |
|---|---|---|
| Integration workspace | `D:\EduNavika_Integration` | PASS |
| Integration branch | `integration/isha-tushar-sync` | PASS |
| Integration HEAD | `4b830fb3fcdb22a4c7a945bffbf3ca4a7be8ea44` | PASS |
| Integration working tree (initial) | Clean (`nothing to commit, working tree clean`) | PASS |
| Original workspace | `D:\EduNavika` | PASS |
| Original branch | `feat/isha-curriculum-intelligence` | PASS |
| Original HEAD (BASE) | `a60d96ec500cb7462e390ac47d1066c3857d21f5` | PASS |
| Incoming commits (`BASE..INCOMING`) | `36` commits, all ancestors of integration HEAD (`merge-base --is-ancestor` exit code `0`) | PASS |
| Existing stash | `stash@{0} 4108105a7610801906c70026d065ea12cd84b2da On feat/longitudinal-assessment-engine: pre-pull-pr04-pr041-local-work` | PASS |

## 2. Backup Manifest Revalidation

- **Backup Root:** `D:\EduNavika_Sync_Backups\20261231_140713`
- **Manifest:** `D:\EduNavika_Sync_Backups\20261231_140713\backup_manifest.json`
- **Total entries verified:** `287` (`15` tracked modified + `272` untracked)
- **Discrepancy between `git status --porcelain=v1 -uall` and manifest:** `0`
- **Missing files in backup:** `0`
- **Missing files in original workspace:** `0`
- **Backup SHA-256 mismatches:** `0`
- **Original source SHA-256 mismatches:** `0`
- **Tracked modified files overlapping incoming (`a60d96e..4b830fb`):** `4`
  - `.env.example`
  - `backend/app/core/config.py`
  - `frontend/src/routes/router.ts`
  - `frontend/src/services/api.ts`
- **Tracked modified files without incoming overlap:** `11`
- **Untracked files overlapping incoming:** `0`

## 3. Environment & Isolation Checks

| Check | Result |
|---|---|
| Drive C: free space | `62,159,437,824` bytes (~57.89 GiB) |
| Drive D: free space | `218,529,103,872` bytes (~203.52 GiB) |
| Symlinks / junctions / reparse points in `D:\EduNavika_Integration` | `0` |
| `.env*` files in `D:\EduNavika_Integration` (initial) | `['.env.example']` (no real `.env` present) |
| System Python | `Python 3.11.9` (`C:\Users\ikaka\AppData\Local\Programs\Python\Python311\python.exe`) |
| Original venv interpreter | `D:\EduNavika\.venv\Scripts\python.exe` (`Python 3.11.9`, read-only execution only) |
| Node.js / npm | `v24.12.0` / `11.6.2` |
| `D:\EduNavika\frontend\node_modules` | Present (not copied, not modified) |
| `D:\EduNavika_Integration\frontend\node_modules` | Absent (no installs performed) |

## 4. Protected Database Baseline

`56` SQLite database, WAL, and SHM files were discovered and checksummed (SHA-256, byte size, mtime) in `D:\EduNavika` before any edits were made. Key protected files:

| Relative Path | Size (bytes) | SHA-256 |
|---|---:|---|
| `edunavika.db` | `5,541,888` | `993f218f5bf15fdcfb2a9f3bfd19b4debb4f77d94eb9c35490bc09894f70af4c` |
| `edunavika.db-shm` | `32,768` | `fd4c9fda9cd3f9ae7c962b0ddf37232294d55580e1aa165aa06129b8549389eb` |
| `edunavika.db-wal` | `0` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `data/edunavika_runtime.db` | `5,574,656` | `f9790b9f60fe624b9178cac48f499357a2c86cc488e29188b312d1d46109e68a` |
| `data/edunavika_runtime.db-shm` | `32,768` | `8800978200771bf72a4b51de116c6595ef5774aa734a1a78efad8d6fe2665723` |
| `data/edunavika_runtime.db-wal` | `111,272` | `52b28c6929458bad5f68d966f8400a1e697dd46e141536ab584565e10cd17397` |
| `data/ce3b_staging.db` | `33,206,272` | `ce1f44b4f5e4908d57f67f57b5ac91443276db5e6d7eab933f456a94b4b54b15` |
| `data/ce3b_staging_candidate.db` | `33,206,272` | `ce1f44b4f5e4908d57f67f57b5ac91443276db5e6d7eab933f456a94b4b54b15` |
| `data/demo/edunavika_final_rc.db` | `32,116,736` | `96307e67dbf545ae0aa8f1e91f6c06ce1b62a0884f42518059063fdf455334c6` |
| `data/demo/edunavika_final_rc.db-shm` | `32,768` | `0811bcafca3bc862f678443941b0d763bc5a6c6c4e4e20206c58d2083d19db3e` |
| `data/demo/edunavika_final_rc.db-wal` | `53,592` | `96aba8413ad9646d32a07d76fa49d1f34c6eeb6c87d2b65e3926646894128363` |

Full 56-file baseline checksums are captured and re-verified in `docs/SYNC02R4_PRESERVATION_AUDIT.json`.
