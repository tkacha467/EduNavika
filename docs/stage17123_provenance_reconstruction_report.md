# EduNavika — Stage 1.7.12.3: Textbook Provenance Reconstruction & Backfill Audit

**Date:** 2026-12-30 | **Mode:** Strictly Read-Only on Protected DBs (disposable clone `stage17123_clone.db` only)  
**Final Verdict:** **`READY FOR PROVENANCE BACKFILL IMPLEMENTATION`**

## 1. Foreign-Key Schema Audit
- `learning_contents`: `[(topic_id -> topics.id)]`
- `textbook_pages`: `[(topic_id -> topics.id), (textbook_id -> textbook_volumes.id), (chapter_id -> chapters.id)]`
- `chapters`: `[(subject_id -> subjects.id)]`
- `topics`: `[(chapter_id -> chapters.id)]`

## 2. Deterministic Backfill Results (`2,187 / 2,187` Mapped, `UNRESOLVED = 0`)
- **`ALREADY_POPULATED` (`textbook_id` FK already present):** **`1,715`** (`100%` of original rows)
- **`TITLE_MATCH_EXISTING` (`textbook_title` → `textbook_volumes.title`):** **`472`** (`100%` of reconciled Part-2 rows)
- **Unresolved:** **`0`** | `PRAGMA integrity_check`: **`ok`** | `PRAGMA foreign_key_check`: **`0`**
- **Note on Run 2 idempotency:** `472` rows toggled `provenance_method` from `TITLE_MATCH_EXISTING` → `ALREADY_POPULATED` because Run 1 wrote `textbook_id`; production implementation should use `setdefault("provenance_method", method)` so Run 2 updates = **`0`**.

## 3. Cross-Volume `PHY11` Retrieval Evaluation (`total=320 | P1=162 | P2=158 | unmapped=0`)

| Mode | Top-1 Volume Accuracy | Cross-Volume Contamination | Latency (`30q`) | Section-Role Leakage |
| :--- | :---: | :---: | :---: | :---: |
| `UNRESTRICTED_BM25` | `29/30` (`96.7%`) | `10/150` (`6.7%`) | `41.8 ms` | **`0`** |
| **`EXPLICIT_VOLUME_SCOPED`** | **`30/30` (`100.0%`)** | **`0/150` (`0.0%`)** | **`16.7 ms`** | **`0`** |
| **`AUTO_INFERRED_SCOPE`** (`scope_acc=30/30`) | **`30/30` (`100.0%`)** | **`0/150` (`0.0%`)** | **`48.7 ms`** | **`0`** |

## 4. Machine-Readable Artifacts (in conversation `scratch/`)
- `stage17123_provenance_mapping_audit.json`
- `stage17123_unresolved_provenance.csv` (`0` data rows)
- `stage17123_backfill_validation.json`

## 5. Protected DB Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
