# EduNavika — Stage 1.7.12.8: Unified Three-Step Migration Orchestrator Report

**Date:** 2026-12-30  
**Final Verdict:** **`READY FOR OWNER-APPROVED STAGING MIGRATION`**

> [!IMPORTANT]
> Clone-only implementation and rehearsal. Zero writes to protected databases, zero production migrations/promotions, zero Git commits, pushes, resets, or stash changes.

---

## 1. Architecture & Deliverables

Created:
- `backend/app/ingestion/textbook_corpus_migration.py` — Unified CLI + Python API (`--db-path`, `--dry-run`, `--apply`, `--verify-only`, `--backup-path`).
- `backend/tests/test_stage1_7_12_8_unified_migration.py` — Focused safety, backup-verification, idempotency, metadata-preservation, and 4-stage failure-injection tests.
- `docs/stage17128_unified_migration_report.md` — This report.

**Zero duplicated logic:**
- Reuses `PROTECTED_DB_NAMES` and `run_provenance_backfill()` from `backend/app/ingestion/provenance_backfill.py`.
- Reuses `classify_page_section_role()`, `merge_section_role_metadata()`, and `is_section_role_eligible_for_explanation()` from `backend/app/ingestion/section_role_classifier.py`.
- Promotes the reconciliation logic from `scratch/stage14_textbook_reconcile.py` into versioned repository code with `ContentType.TEXT.value`, `LOW_CONFIDENCE` overwrite guard, explicit `BEGIN IMMEDIATE` + `ROLLBACK`, and protected-DB path refusal.

### Transaction & Recovery Design
- Because `run_provenance_backfill()` opens and manages its own SQLite connection and `BEGIN IMMEDIATE` transaction (to remain independently callable without nested SQLite write locks), the orchestrator executes **three sequential atomic `BEGIN IMMEDIATE` transactions**:
  1. `run_corpus_reconciliation()` (`BEGIN IMMEDIATE` → commit/rollback)
  2. `run_provenance_backfill()` (`BEGIN IMMEDIATE` → commit/rollback)
  3. `run_section_role_classification()` (`BEGIN IMMEDIATE` → commit/rollback)
  4. `verify_corpus_state()` (read-only URI validation)
- `--apply` **strictly refuses to run** without `--backup-path` pointing to an existing, distinct, `PRAGMA integrity_check=ok` backup whose SHA-256 matches the pre-migration database byte-for-byte.
- `restore_from_backup()` verifies backup integrity before restoring with `shutil.copy2` and verifies post-restore SHA-256 byte parity.

### Command Examples
```powershell
# 1. Dry-run (default, read-only)
D:\EduNavika\.venv\Scripts\python.exe -m backend.app.ingestion.textbook_corpus_migration --db-path path\to\clone.db --dry-run

# 2. Create verified pre-migration backup & apply
Copy-Item path\to\clone.db path\to\clone_backup.db
D:\EduNavika\.venv\Scripts\python.exe -m backend.app.ingestion.textbook_corpus_migration --db-path path\to\clone.db --apply --backup-path path\to\clone_backup.db

# 3. Verify-only (read-only)
D:\EduNavika\.venv\Scripts\python.exe -m backend.app.ingestion.textbook_corpus_migration --db-path path\to\clone.db --verify-only
```

---

## 2. Fresh-Clone Rehearsal Statistics (Clone of `data/ce3b_staging.db`)

- **Pre-migration clone SHA-256:** `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
- **Dry-run hash unchanged:** **`True`**
- **Apply Run 1 SHA-256:** `C2BD38D1BC98AF82D7F784099415C1A107DC17B41A1D41A63F0D0BDBC2E12249`
- **Verify-only:** **`ok = True`**
- **Apply Run 2 SHA-256:** `C2BD38D1BC98AF82D7F784099415C1A107DC17B41A1D41A63F0D0BDBC2E12249` (**`HASH_MATCH = True`**, **`ZERO_CHANGES = True`**)

| Step | Run 1 | Run 2 (Idempotency) |
|---|---|---|
| **1. Reconciliation** | `ch_matched=18`, `ch_inserted=1`, `tp_matched=18`, `tp_inserted=64`, `pages_updated=485`, `lc_inserted=472`, `lc_skipped=0` | `ch_matched=19`, `ch_inserted=0`, `tp_matched=82`, `tp_inserted=0`, `pages_updated=0`, `lc_inserted=0`, `lc_skipped=472` |
| **2. Provenance Backfill** | `total=2,187`, `updated=2,187`, `conflicts=0`, `unresolved=0` (`ALREADY_POPULATED=1,715`, `CHAPTER_PAGE_FK_UNIQUE=472`) | `total=2,187`, **`updated=0`**, `conflicts=0`, `unresolved=0` (`ALREADY_POPULATED=2,187`) |
| **3. Section-Role Classifier** | `total=2,187`, `updated=2,187`, `unchanged=0`, `malformed_skipped=0` | `total=2,187`, **`updated=0`**, `unchanged=2,187`, `malformed_skipped=0` |
| **4. Post-Migration Validation** | **`ok=True`**, `failures=[]`, `integrity=ok`, `fk_errors=0` | **`ok=True`** |

### Final Corpus State & Classification Coverage
- `chapters`: **`100`** | `topics`: **`528`** | `learning_contents`: **`2,187`**
- `orphans`: **`0`** | `duplicates`: **`0`** | `invalid_content_types`: **`{}`**
- `meta_null`: **`0`** | `meta_malformed`: **`0`**
- `textbook_id_present`: **`2,187 / 2,187`**
- `missing_section_role`: **`0`** | `missing_classification_status`: **`0`**
- `false_verified_glyph`: **`0`**
- **`explanation_eligible_body` (`VERIFIED` + `BODY`):** **`1,701`**
- **`section_role_dist`:** `BODY: 1,701`, `GLYPH_CORRUPTED: 265`, `EXERCISES: 123`, `SUMMARY: 46`, `ANSWERS: 17`, `POINTS_TO_PONDER: 15`, `NOTES: 7`, `UNKNOWN: 6`, `INDEX: 5`, `BIBLIOGRAPHY: 2`
- **`classification_status_dist`:** `VERIFIED: 1,916`, `UNRESOLVED: 271`

---

## 3. Failure-Injection & Recovery Verification (Fresh Clones)

| Injected Failure Stage | Mid-Failure Counts (`ch`, `tp`, `lc`) | `mid_ok` | Post-Restore SHA-256 Parity |
|---|---|---:|---|
| **`reconcile`** | `(99, 464, 1715)` *(rolled back cleanly)* | `False` | **`True`** |
| **`backfill`** | `(100, 528, 2187)` *(pre-backfill)* | `False` | **`True`** |
| **`classify`** | `(100, 528, 2187)` *(pre-classify, rolled back)* | `False` | **`True`** |
| **`validate`** | `(100, 528, 2187)` *(post-classify)* | `True` *(prior to injected fail)* | **`True`** |

---

## 4. Test, Lint & Retrieval Evidence Boundary

- **Pytest (6 suites: Stage 1.7.12.8 + 1.7.6, 1.7.7, 1.7.8, 1.7.9, 1.7.12.4):** **`35 passed, 4 warnings in 3.03s`** (`0` failed, `0` skipped; `4` pre-existing FastAPI `@app.on_event` warnings).
- **Ruff (`textbook_corpus_migration.py` + `test_stage1_7_12_8_unified_migration.py`):** **`All checks passed!` (`0` errors)**.
- **Retrieval evidence boundary:**
  - Real BM25 via `TextbookRAGService.retrieve()`: previously validated (`30/30` top-1 volume accuracy, `0/150` cross-volume contamination, `0` section-role leakage).
  - Dense / Hybrid: deterministic mocked integration tests only (not real FAISS embedding evaluations).
  - FAISS: blocked in Windows sandbox (`_swigfaiss` DLL init).

---

## 5. Protected Database Checksums (Unchanged)

- `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `D:\EduNavika\data\edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `D:\EduNavika\data\ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`

---

## 6. Unresolved Non-Blocking Limitations
- `265` `GLYPH_CORRUPTED` chunks remain intentionally `UNRESOLVED` (never auto-marked `VERIFIED`).
- Drop-cap spacing in newly inserted/matched Physics titles (`'O scillations'`, `'M echanical'`, `'T hermal'`, `'K inetic'`, `'W aves'`).
- Live PostgreSQL 17 integration tests unset; local GGUF is a dummy stub; FAISS DLL blocked in Windows sandbox.
