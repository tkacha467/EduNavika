# EduNavika — Stage 1.7.14: Candidate-Only Migration Report

**Date:** 2026-12-30  
**Mode:** OWNER-AUTHORIZED CANDIDATE MIGRATION (NO staging promotion, NO Git commit/push)  
**Final Verdict:** **`CANDIDATE MIGRATION SUCCESSFULLY VALIDATED`**

> [!IMPORTANT]
> Original `data/ce3b_staging.db` was **never modified**, **never replaced**, and remains byte-identical to its backup. Staging promotion requires a separate explicit owner authorization.

---

## 1. Paths & Final SHA-256 Checksums

| Role | Path | SHA-256 | Status |
|---|---|---|---|
| **Protected Historical** | `D:\EduNavika\edunavika.db` | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` | **UNCHANGED** |
| **Protected Runtime** | `D:\EduNavika\data\edunavika_runtime.db` | `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` | **UNCHANGED** |
| **Protected Source Staging** | `D:\EduNavika\data\ce3b_staging.db` | `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` | **UNCHANGED** |
| **Verified Backup** | `D:\EduNavika\backups\ce3b_staging_pre_stage17128.db` | `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` | **BYTE-IDENTICAL TO SOURCE** |
| **Migrated Candidate** | `D:\EduNavika\data\ce3b_staging_candidate.db` | `CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15` | **VALIDATED** |

---

## 2. Pre-Execution Checks (Phase A)
- `D:\EduNavika\data\ce3b_staging.db`: exists (`28,954,624` bytes), no WAL/SHM files.
- `backups/ce3b_staging_pre_stage17128.db` and `data/ce3b_staging_candidate.db`: neither pre-existed.
- Free disk space on `D:\`: **`218.87 GB`** free / `242.7 GB` total.

---

## 3. Exact Migration Command Executed (Phase D)
```powershell
D:\EduNavika\.venv\Scripts\python.exe -m backend.app.ingestion.textbook_corpus_migration --db-path D:\EduNavika\data\ce3b_staging_candidate.db --apply --backup-path D:\EduNavika\backups\ce3b_staging_pre_stage17128.db
```

---

## 4. Before / After Table Counts & Phase Results (Phases D & E)

| Metric | Pre-Migration (Backup / Source) | Post-Migration (Candidate) | Expected |
|---|---:|---:|---:|
| `chapters` | `99` | **`100`** | `100` |
| `topics` | `464` | **`528`** | `528` |
| `learning_contents` | `1,715` | **`2,187`** | `2,187` |
| `textbook_pages` FK updated | `0` | **`485`** | `485` |
| `textbook_id` populated | `1,715` | **`2,187`** | `2,187` |
| `explanation_eligible_body` (`VERIFIED` + `BODY`) | `0` *(unclassified)* | **`1,701`** | `1,701` |
| `PRAGMA integrity_check` / `foreign_key_check` | `ok` / `0` | **`ok` / `0`** | `ok` / `0` |
| Orphans / Duplicates / Invalid `ContentType` | `0` / `0` / `0` | **`0` / `0` / `0`** | `0` |
| `meta_null` / `meta_malformed` / `false_verified_glyph` | `0` / `0` / `0` | **`0` / `0` / `0`** | `0` |

- **Provenance methods:** `ALREADY_POPULATED: 1,715`, `CHAPTER_PAGE_FK_UNIQUE: 472`, `conflicts: 0`, `unresolved: 0`.
- **Section-role distribution:** `BODY: 1,701`, `GLYPH_CORRUPTED: 265`, `EXERCISES: 123`, `SUMMARY: 46`, `ANSWERS: 17`, `POINTS_TO_PONDER: 15`, `NOTES: 7`, `UNKNOWN: 6`, `INDEX: 5`, `BIBLIOGRAPHY: 2`.
- **Classification statuses:** `VERIFIED: 1,916`, `UNRESOLVED: 271`.

---

## 5. Idempotency Results (Phase F — Read-Only `--dry-run` + `--verify-only` on Candidate)
- **Reconciliation:** `ch_inserted=0`, `tp_inserted=0`, `pages_updated=0`, `lc_inserted=0`, `lc_skipped_existing=472`.
- **Provenance backfill:** `updated=0`, `conflicts=0`, `unresolved=0` (`ALREADY_POPULATED: 2,187`).
- **Section-role classification:** `updated=0`, `unchanged=2,187`, `malformed_skipped=0`.
- **`--verify-only`:** **`ok=True`**, `failures=[]`.

---

## 6. Real BM25 30-Query Cross-Volume Evaluation (Phase G — Against Candidate, Read-Only)

| Mode | Top-1 Volume Accuracy | Cross-Volume Contamination | Total Latency (30 queries) | Section-Role Leakage |
|---|---:|---:|---:|---:|
| `UNRESTRICTED` | `27/30 (90.0%)` | `25/150 (16.7%)` | `793.2 ms` | **`0`** |
| **`EXPLICIT_TEXTBOOK_ID`** | **`30/30 (100.0%)`** | **`0/150 (0.0%)`** | **`403.2 ms`** | **`0`** |

*FAISS remains unavailable in this Windows sandbox (`_swigfaiss` DLL init block); no mocked Dense/Hybrid results are substituted for real retrieval evidence.*

---

## 7. Failure-Recovery Evidence (Phase H)
Previously executed on isolated disposable clones in `backend/tests/test_stage1_7_12_8_unified_migration.py` (all 4 stages: `reconcile`, `backfill`, `classify`, `validate` verified rollback + byte-parity restore; source/candidate untouched).

---

## 8. Known Limitations & Stop Condition
- `265` `GLYPH_CORRUPTED` chunks remain intentionally `UNRESOLVED`.
- Cosmetic drop-cap spaces in Physics titles (`'O scillations'`, `'M echanical'`, `'T hermal'`, `'K inetic'`, `'W aves'`).
- **STOPPED:** `data/ce3b_staging.db` has **not** been replaced or promoted. Both candidate and backup remain preserved for owner review.
