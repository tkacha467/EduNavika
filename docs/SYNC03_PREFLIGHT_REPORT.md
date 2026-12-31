# EduNavika — SYNC-03 Preflight Report

**Stage:** SYNC-03 (Unified Environment, Schema and Contract Stabilization)  
**Timestamp:** 2026-12-31  
**Workspace:** `D:\EduNavika_Integration`  
**Result:** `PREFLIGHT_PASSED`

## 1. Repository & Recovery Checkpoint

| Item | Verified Value | Status |
|---|---|---|
| Integration branch / HEAD | `integration/isha-tushar-sync` @ `4b830fb3fcdb22a4c7a945bffbf3ca4a7be8ea44` | PASS |
| Incoming ancestry (`BASE..INCOMING`) | `36` commits, `merge-base --is-ancestor` exit code `0` | PASS |
| Original workspace | `D:\EduNavika` (`feat/isha-curriculum-intelligence` @ `a60d96ec500cb7462e390ac47d1066c3857d21f5`) | PASS |
| Existing stash | `stash@{0} 4108105a7610801906c70026d065ea12cd84b2da` | PASS |
| SYNC-02 287-file backup mismatches | `0` (backup) / `0` (original) | PASS |
| Protected DB/WAL/SHM baseline | `56/56` unchanged | PASS |
| Original venv freeze SHA-256 | `fd881afe9a71ae2733f8e34d3249be772317d391b184e98552a0b527a56be12d` | PASS |
| External recovery checkpoint | `D:\EduNavika_Sync_Backups\sync03_checkpoint_20261231` (`CHECKPOINT_VERIFIED`) | PASS |
| Tracked patch (`tracked_changes.patch`) | `17` modified files, `50,617` bytes, SHA-256 `2a8a85e9fab207100ead7fb23884440ea00ebea5fcfe2c113161a440a58abf7c` | PASS |
| Untracked checkpoint | `283` files verified, `0` errors | PASS |

## 2. Environment Resources

- **Disk free:** Drive C: `62,118,232,064` bytes (~57.85 GiB); Drive D: `218,505,580,544` bytes (~203.50 GiB).
- **Python:** `3.11.9`
- **Node.js / npm:** `v24.12.0` / `11.6.2`
- **PostgreSQL:** `psql (PostgreSQL) 17.12` binary installed (`postgresql-x64-17` service present); `EDUNAVIKA_PG_TEST_URL` not set.
- **Note:** CIM RAM query returned access denied in shell context; disk and tool checks passed.
