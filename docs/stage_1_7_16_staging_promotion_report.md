# EduNavika — Stage 1.7.16: Controlled Staging Promotion Report

**Date:** 2026-12-30 | **Promotion Timestamp:** `2026-12-30T15:48:10`  
**Mode:** OWNER-AUTHORIZED CONTROLLED PROMOTION  
**Final Verdict:** **`STAGING PROMOTION SUCCESSFULLY COMPLETED`**

> [!IMPORTANT]
> `edunavika.db` and `data/edunavika_runtime.db` were **never modified**. All backups and candidate artifacts remain preserved. No Git commit, push, reset, or stash operation was performed.

---

## 1. Pre-Promotion Safety Gate (Phase A)
- Free disk space on `D:\`: **`218.81 GB`**
- Unexpected WAL/SHM files on staging or candidate: **`False` (`0` found)**
- Pre-promotion SHA-256 verification: **`4/4 MATCH`** (`historical`, `runtime`, `source_staging`, `candidate`).

## 2. Fresh Timestamped Backup (Phase B)
- **Path:** `D:\EduNavika\backups\ce3b_staging_pre_promotion_20261230_154809.db`
- **Size:** `28,954,624` bytes | **Journal mode:** `delete`
- **SHA-256:** `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` (**exact match to pre-promotion staging**)
- **Verification:** `integrity=ok`, `fk_err=0`, `chapters=99`, `topics=464`, `learning_contents=1,715`.
- Previous Stage 1.7.14 backup (`backups/ce3b_staging_pre_stage17128.db`) was **preserved untouched**.

## 3. Replacement Method (Phases D & E)
- Copied `data/ce3b_staging_candidate.db` to same-volume temp file `data/.ce3b_staging_promote_tmp.db`.
- Verified temp file SHA-256 equaled audited candidate (`CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15`).
- Executed atomic same-volume `os.replace(STAGE_TMP, STAGING)`.
- **Candidate artifact preserved:** `D:\EduNavika\data\ce3b_staging_candidate.db`.
- **Rollback needed:** **`False`**.

## 4. Post-Promotion Metrics & Real BM25 30-Query Evaluation (Phase F)

| Metric | Pre-Promotion (Backup) | Post-Promotion (`data/ce3b_staging.db`) |
|---|---:|---:|
| `journal_mode` | `delete` | `delete` |
| `PRAGMA integrity_check` / `foreign_key_check` | `ok` / `0` | **`ok` / `0`** |
| `chapters` | `99` | **`100`** |
| `topics` | `464` | **`528`** |
| `learning_contents` | `1,715` | **`2,187`** |
| `provenance_complete` (`textbook_id` populated) | `1,715` | **`2,187`** |
| `VERIFIED` + `BODY` eligible | `0` *(unclassified)* | **`1,701`** |
| `unresolved_eligible_leaks` | `0` | **`0`** |

| BM25 Mode (30 Queries, Read-Only) | Top-1 Volume Accuracy | Cross-Volume Contamination | Latency | Role Leakage |
|---|---:|---:|---:|---:|
| `UNRESTRICTED` | `27/30 (90.0%)` | `25/150 (16.7%)` | `1,495.8 ms` | **`0`** |
| **`EXPLICIT_TEXTBOOK_ID`** | **`30/30 (100.0%)`** | **`0/150 (0.0%)`** | **`709.8 ms`** | **`0`** |

## 5. Final Five-Database SHA-256 Checksums (Phase G)

| Role | Path | SHA-256 | Status |
|---|---|---|---|
| **Historical** | `D:\EduNavika\edunavika.db` | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` | **MATCH (UNCHANGED)** |
| **Runtime** | `D:\EduNavika\data\edunavika_runtime.db` | `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` | **MATCH (UNCHANGED)** |
| **Promoted Staging** | `D:\EduNavika\data\ce3b_staging.db` | `CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15` | **MATCH CANDIDATE** |
| **Fresh Pre-Promotion Backup** | `D:\EduNavika\backups\ce3b_staging_pre_promotion_20261230_154809.db` | `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` | **MATCH PRE-PROMOTION** |
| **Preserved Candidate** | `D:\EduNavika\data\ce3b_staging_candidate.db` | `CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15` | **PRESERVED** |

## 6. Known Non-Blocking Limitations
- `265` `/cNN` ASCII glyph-corrupted chunks remain intentionally `UNRESOLVED` (`ELIGIBLE_LEAK = 0`).
- Pre-existing garbled `Chem11` titles (`ch=101`, `ch=3`) and Physics drop-cap spacing (`'O scillations'`).
- Dense/Hybrid embedding index evaluation has not yet been executed (BM25 only validated).
