# EduNavika — Stage 1.7.12.7: Full Staging Promotion Readiness Audit

**Date:** 2026-12-30  
**Scope:** Verification-only audit & disposable-clone rehearsal before any owner-approved promotion into `data/ce3b_staging.db`.  
**Final Verdict:** **`CONDITIONALLY READY — SPECIFIC MIGRATION RISKS REMAIN`**

> [!IMPORTANT]
> No protected database was modified, no production migration or promotion was executed, and no Git commit, push, reset, or stash operation was performed.

---

## 1. Exact Migration Scope (`data/ce3b_staging.db` → Reconciled Clone)

Independently queried in read-only URI mode (`mode=ro`) against protected `data/ce3b_staging.db`, `stage1711_clone.db`, and `stage17125_rehearsal_clone.db`:

| Table | Protected Staging | `stage1711_clone.db` | `stage17125_rehearsal_clone.db` | Delta |
|---|---:|---:|---:|---:|
| `standards` | `2` | `2` | `2` | `0` |
| `subjects` | `8` | `8` | `8` | `0` |
| `textbook_volumes` | `13` | `13` | `13` | `0` |
| `textbook_pages` | `2,803` | `2,803` | `2,803` | `0` (`485` FK rows updated) |
| `chapters` | `99` | `100` | `100` | **`+1`** |
| `topics` | `464` | `528` | `528` | **`+64`** |
| `learning_contents` | `1,715` | `2,187` | `2,187` | **`+472`** |

### Exact Additional Records
- **Added Chapters (`+1`, `0` removed):**
  - `id=459c733f-f266-4022-b0da-8374147aab00` | `PHY11` | `ch_num=13` | `title='O scillations'` | `ref='Std 11 Physics (Part 2) | Ch 13: NCERT TOC Entry: CHAPTER 13'`
- **Added Topics (`+64`, `0` removed):**
  - `MAT12` Ch 7 (`Integrals`): `+8`
  - `MAT12` Ch 10 (`Vector Algebra`): `+3`
  - `MAT12` Ch 11 (`Three Dimensional Geometry`): `+2`
  - `MAT12` Ch 13 (`Probability`): `+2`
  - `PHY11` Ch 8 (`M echanical Properties of Solids`): `+5`
  - `PHY11` Ch 9 (`M echanical Properties of Fluids`): `+5`
  - `PHY11` Ch 10 (`T hermal Properties of Matter`): `+9`
  - `PHY11` Ch 11 (`T hermodynamics`): `+10`
  - `PHY11` Ch 12 (`K inetic Theory`): `+6`
  - `PHY11` Ch 13 (`O scillations`): `+8`
  - `PHY11` Ch 14 (`W aves`): `+6`
- **Added `learning_contents` (`+472`, `0` removed, all `content_type='TEXT'`):**
  - `Std 11 Physics (Part 2)`: **`+148`**
  - `Std 12 Mathematics (Part 2)`: **`+201`**
  - `Std 12 Physics (Part 2)`: **`+123`**

---

## 2. Reconciliation Script Audit & Exact INSERT / UPDATE / SKIP Counts

Scripts audited:
- `stage14_textbook_reconcile.py` (currently in scratch, not in repo `backend/app/ingestion/`)
- `backend/app/ingestion/provenance_backfill.py` (dry-run by default, protected-DB path guard, explicit `BEGIN IMMEDIATE` + `ROLLBACK`, `setdefault` idempotency)

| Step | Run | Inserted / Added | Updated | Matched / Skipped | Conflicts / Unresolved |
|---|---|---:|---:|---:|---:|
| Corpus Reconciliation (`reconcile`) | **Run 1** | `ch=1`, `tp=64`, `lc=472` | `pages=485` | `ch_matched=18`, `tp_matched=18` | `ch_unresolved=0` |
| Provenance Backfill (`apply=True`) | **Run 1** | `0` | `2,187` (`1,715 ALREADY_POPULATED`, `472 CHAPTER_PAGE_FK_UNIQUE`) | `0` | `0` / `0` |
| Corpus Reconciliation (`reconcile`) | **Run 2** | `ch=0`, `tp=0`, `lc=0` | `pages=0` | `ch_matched=19`, `tp_matched=82` | `ch_unresolved=0` |
| Provenance Backfill (`apply=True`) | **Run 2** | `0` | **`0`** | `2,187 ALREADY_POPULATED` | `0` / `0` |

**Note on existing records:** Zero existing `chapters`, `topics`, or `learning_contents` rows are deleted or re-keyed. Existing `textbook_pages` rows have `chapter_id`/`topic_id` updated on `485` rows (`IS NOT` guarded). Existing `learning_contents.content_metadata` rows receive missing additive provenance keys only (`setdefault`).

---

## 3. Foreign-Key, ID Collision, Enum & Metadata Integrity

| Check | Protected Staging | `stage1711_clone.db` | Fresh Rehearsal After Run 1 |
|---|---|---|---|
| `PRAGMA integrity_check` | `ok` | `ok` | `ok` |
| `PRAGMA foreign_key_check` | `0` | `0` | `0` |
| Orphan `topics → chapters` | `0` | `0` | `0` |
| Orphan `chapters → subjects` | `0` | `0` | `0` |
| Orphan `learning_contents → topics` | `0` | `0` | `0` |
| Orphan `textbook_pages → chapters / topics` | `0 / 0` | `0 / 0` | `0 / 0` |
| Duplicate `(topic_id, source_page)` | `0` | `0` | `0` |
| Duplicate `chunk_identifier` | `0` | `0` | `0` |
| Duplicate `(subject_id, chapter_number)` | `0` | `0` | `0` |
| Duplicate `(chapter_id, topic_order)` | `0` | `0` | `0` |
| `content_type` distribution | `TEXT: 1,715` | `TEXT: 2,187` | `TEXT: 2,187` |
| Invalid `ContentType` enum values | `0` | `0` | `0` |
| `content_metadata` null / malformed | `0 / 0` | `0 / 0` | `0 / 0` |
| `textbook_id` populated / missing | `1,715 / 0` | `1,715 / 472` | **`2,187 / 0`** |
| `section_role` populated | `MISSING: 1,715` | `BODY: 1,701` (etc.) | **`MISSING: 2,187`** *(gap!)* |
| `classification_status` populated | `MISSING: 1,715` | `VERIFIED: 1,916 / UNRESOLVED: 271` | **`MISSING: 2,187`** *(gap!)* |

---

## 4. Full Fresh Migration Rehearsal & Idempotency

Executed on a fresh disposable clone (`stage17127_rehearsal_clone.db`) created from protected `data/ce3b_staging.db`:
- Pre-migration backup SHA-256 (`stage17127_backup.db`): `96C4925B3C5EA73ACA7B21BC02686419BBF36C41E9D008B6421375CF776A6889`
- After full **Run 1** (`reconcile` + `provenance_backfill`): `SHA_AFTER_FULL_RUN1 = B9211241F44874D8C0263BEC4D8D545D9455C326BFE559D884597476EA872522`
- After full **Run 2** (`reconcile` + `provenance_backfill`): `SHA_AFTER_FULL_RUN2 = B9211241F44874D8C0263BEC4D8D545D9455C326BFE559D884597476EA872522`
- **`FULL_IDEMPOTENCY_HASH_MATCH = True`**
- **`FULL_IDEMPOTENCY_ZERO_CHANGES = True`**
- Per-book final coverage (`ch_pages` / `tp_pages` / `total`):
  - `Std 11 Physics (Part 2)`: `148 / 148 / 164` (`7` chapters, `42` topics)
  - `Std 12 Physics (Part 2)`: `124 / 124 / 152` (`5` chapters, `5` topics)
  - `Std 12 Mathematics (Part 2)`: `233 / 220 / 248` (`7` chapters, `21` topics)

---

## 5. Failure & Rollback Simulations

| Scenario | Simulation | Outcome |
|---|---|---|
| **A. Mid-reconciliation failure** | Explicit `BEGIN IMMEDIATE` → insert chapter → exception → `ROLLBACK` | `pre=(99, 464, 1715)` == `post=(99, 464, 1715)`, `integrity=ok` |
| **B. Mid-backfill failure** | Explicit `BEGIN IMMEDIATE` → mutate `content_metadata` → exception → `ROLLBACK` | `meta_preserved=True`, `integrity=ok` |
| **C. Partial migration** (after reconcile, before backfill) | Restore from `stage17127_backup.db` | `mid_lc=2,187` → `restored_lc=1,715`, **`byte_parity=True`**, `integrity=ok` |
| **D. Post-migration validation failure** | Restore from `stage17127_backup.db` | `restored_lc=1,715`, **`byte_parity=True`**, `integrity=ok` |

---

## 6. Retrieval Regression Results

- **Pytest suite executed:** `test_stage1_7_6_section_role_eligibility.py`, `test_stage1_7_7_retrieval_leakage.py`, `test_stage1_7_8_production_enforcement.py`, `test_stage1_7_9_metadata_hydration.py`, `test_stage1_7_12_4_provenance_scoping.py`
  - Result: **`26 passed, 4 warnings in 7.12s`** (`0` failures, `0` skipped; `4` pre-existing FastAPI `@app.on_event` deprecation warnings).
- **Evidence boundary (kept strictly separate):**
  - **Real BM25 (`TextbookRAGService.retrieve()`):** Previously validated on `stage17125_rehearsal_clone.db` (`30/30` top-1 volume accuracy, `0/150` cross-volume contamination, `0` section-role leakage).
  - **Dense / Hybrid retrieval:** Deterministic mocked integration tests only (not real embedding evaluations).
  - **FAISS real embedding evaluation:** Pending (Windows sandbox DLL block on `_swigfaiss`).

---

## 7. Git Safety Check

- **Branch:** `main...origin/main` (at `a60d96e`)
- **Modified tracked files (`6`):** `content_eligibility.py`, `dense.py`, `hybrid.py`, `bm25.py`, `service.py`, `textbook_rag_service.py` (`+246 / -20`)
- **Untracked files preserved:** `provenance_backfill.py`, `section_role_classifier.py`, `5` Stage 1.7.6–1.7.12.4 tests, `6` Stage 1.7.12.1–1.7.12.6 docs, `17` pre-existing screenshot directories.
- **Stash preserved:** `stash@{0}: On feat/longitudinal-assessment-engine: pre-pull-pr04-pr041-local-work`
- **No resets, stashes, commits, or pushes executed.**

---

## 8. Protected Database Checksums (Verified Unchanged)

| Protected Database | SHA-256 |
|---|---|
| `D:\EduNavika\edunavika.db` | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` |
| `D:\EduNavika\data\edunavika_runtime.db` | `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` |
| `D:\EduNavika\data\ce3b_staging.db` | `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` |

---

## 9. Specific Risks Found & Final Recommendation

**Verdict: `CONDITIONALLY READY — SPECIFIC MIGRATION RISKS REMAIN`**

Why **Conditionally Ready** instead of unconditionally Ready:
1. **Critical Pipeline Gap (`section_role_classifier.py` omitted from 2-step migration):** Running only `reconcile` + `provenance_backfill` on a fresh staging clone leaves `section_role` and `classification_status` as **`MISSING` on all `2,187` rows**. Fail-closed explanation retrieval (`retrieve_for_explanation()`) would return `0` chunks until Step 3 (`section_role_classifier.py`) is executed as part of the unified promotion script.
2. **Operational Hardening Gap in `stage14_textbook_reconcile.py`:** The script currently resides in `scratch/` (not in versioned repo `backend/app/ingestion/`), lacks a built-in protected-DB path guard (unlike `provenance_backfill.py`), and relies on SQLite's implicit transaction instead of an explicit `BEGIN IMMEDIATE` + `try/except/rollback`.
3. **Cosmetic Drop-Cap Title Spacing:** Newly inserted Chapter 13 title is `'O scillations'` (and several matched/inserted Physics titles contain PDF drop-cap spaces: `'M echanical'`, `'T hermal'`, `'T hermodynamics'`, `'K inetic'`, `'W aves'`). Safe for FK/ID integrity, but should be normalized later for UX/search cleanliness.
4. **Deferred Corpus/Env Items:** `265`–`289` `/cNN` glyph-corrupted chunks, `Ch 12 p.105` unresolved prose, FAISS Windows DLL block, live PostgreSQL 17 test env unset, and dummy local GGUF stub.

### Preconditions Before Executing Owner-Approved Promotion
1. Package the migration as a single versioned 3-step command in `backend/app/ingestion/`: **Reconcile → Provenance Backfill → Section-Role Classification**, with explicit `BEGIN IMMEDIATE`, `ROLLBACK`, and mandatory backup-first SHA-256 verification.
2. Re-run that unified 3-step command once more on a fresh clone and verify `section_role` / `classification_status` / `textbook_id` are all populated with `0` changes on Run 2.
