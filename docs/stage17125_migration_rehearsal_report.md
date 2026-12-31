# EduNavika — Stage 1.7.12.5: Controlled Migration Rehearsal & Retrieval Integration Audit

**Date:** 2026-12-30 | **Final Verdict:** **`READY FOR OWNER-APPROVED MIGRATION`**

## 1. Fresh Pre-Backfill Clone Rehearsal (`stage17125_rehearsal_clone.db`)
- **Pre-migration SHA-256:** `9BCFA80F61890A6E5EE620CD3EB85ACC6FFA017D03AE0A2753B0155286D5D8A2`
- **Dry-run (`apply=False`):** `total_rows=2187, updated=2187, conflicts=0, unresolved=0` (`ALREADY_POPULATED=1715, TITLE_MATCH_EXISTING=472`) — **`HASH_UNCHANGED=True`**
- **Apply Run 1 (`apply=True`):** `total_rows=2187, updated=2187, conflicts=0, unresolved=0` — **Post SHA-256:** `1D808FDD2B3A0A66135E42BDA51243B671FA96EEF192C0B47A0A268C7A1487B5`
- **Apply Run 2 (`apply=True`):** **`updated=0, conflicts=0, unresolved=0`** (`ALREADY_POPULATED=2187`) — **`IDEMPOTENT_HASH_MATCH=True`**
- **Rollback Simulation:** **`PASS`** (simulated mid-transaction failure rolled back cleanly, preserving `'1.6 Dimensional analysis and its (p. 18)'`).
- **Integrity:** `PRAGMA integrity_check = ok` | `PRAGMA foreign_key_check = 0`

## 2. 30-Query Cross-Volume Benchmark (Real `TextbookRAGService.retrieve()`)

| Mode | Top-1 Volume Accuracy | Cross-Volume Contamination | Latency (`30q`) | Section-Role Leakage |
| :--- | :---: | :---: | :---: | :---: |
| `UNRESTRICTED` | `27/30` (`90.0%`) | `25/150` (`16.7%`) | `3,276.9 ms` | **`0`** |
| **`EXPLICIT_TEXTBOOK_ID`** | **`30/30` (`100.0%`)** | **`0/150` (`0.0%`)** | **`1,010.3 ms` (`3.2×` faster)** | **`0`** |

## 3. Production Migration Plan (Zero Schema Changes; NOT Executed)
1. Confirm zero active writers on `data/ce3b_staging.db`.
2. Create timestamped SQLite-backup-API backup; record independent SHA-256; verify logical parity (`integrity_check=ok`, `fk_err=0`, `43` tables).
3. Run dry-run (`run_provenance_backfill(clone, apply=False)`) to confirm `conflicts=0, unresolved=0`.
4. With explicit owner authorization, execute reconciliation (`BEGIN IMMEDIATE ... COMMIT`, `ContentType='TEXT'`) + `provenance_backfill` (`apply=True`) + Run 2 idempotency check (`updated=0`).
5. Rollback = restore verified timestamped backup if any check fails.

## 4. Protected Database Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
