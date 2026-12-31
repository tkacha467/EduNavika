# EduNavika — Stage 1.7.12.6: Final Backfill Change-Set Audit & Recovery Verification

**Date:** 2026-12-30 | **Final Verdict:** **`READY FOR OWNER APPROVAL`**

## 1. Exact Field-Level Change-Set Audit (`2,187` Rows)
- `record_ids_preserved`: **`True`** (`2,187 / 2,187`)
- `source_document_changed`: **`0`**
- `content_text_changed`: **`0`**
- **`changed_existing_metadata_keys`: `{}`** *(zero existing keys overwritten!)*
- **`added_metadata_keys` (explaining why `updated = 2,187`):**
  - `provenance_method`: **`2,187`** (all rows)
  - `pdf_page_number`: **`1,715`** (all original rows missing it)
  - `textbook_title`: **`1,715`** (all original rows missing it)
  - `volume_part`: **`1,715`** (all original rows missing it)
  - `printed_page_number`: **`703`** (where present in `textbook_pages`)
  - `textbook_id`: **`472`** (all reconciled Part-2 rows missing it)

## 2. Source-Clone Authenticity
- Protected `data/ce3b_staging.db`: `chapters=99, topics=464, learning_contents=1,715`
- Pre-backfill clone `stage1711_clone.db`: `chapters=100, topics=528, learning_contents=2,187` *(post-reconciliation, pre-backfill)*

## 3. Backup & Restore Rehearsal
- Backup SHA-256: `9BCFA80F61890A6E5EE620CD3EB85ACC6FFA017D03AE0A2753B0155286D5D8A2`
- Restored SHA-256: `9BCFA80F61890A6E5EE620CD3EB85ACC6FFA017D03AE0A2753B0155286D5D8A2` (**`BYTE_PARITY=True`**)
- `PRAGMA integrity_check`: **`ok`** | `PRAGMA foreign_key_check`: **`0`** | `restored_lc_count`: **`2,187`**

## 4. Retrieval Evidence Boundary
- **Real BM25 via `TextbookRAGService.retrieve()`:** Validated (`30/30` top-1 volume accuracy, `0/150` cross-volume contamination, `0` section-role leakage).
- **Dense / Hybrid retrieval:** Deterministic mocked integration tests only.
- **FAISS real embedding evaluation:** Pending (Windows sandbox DLL block).

## 5. Protected Database Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
