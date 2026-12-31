# EduNavika — Stage 1.7.12.2: Provenance-Aware Retrieval & Cross-Volume Evaluation

**Date:** 2026-12-30 | **Mode:** Strictly Read-Only (zero production source edits, zero DB writes, zero commits/pushes)  
**Final Verdict:** **`PARTIALLY READY — PROVENANCE OR DATASET GAPS`**

## 1. Provenance Completeness Audit (`2,617` SQLAlchemy-Loaded Chunks, `stage1711_clone.db`)

| Metadata Field | Present | Total | Coverage | Status |
| :--- | ---: | ---: | ---: | :---: |
| `topic_id` | `2,617` | `2,617` | **`100.0%`** | OK |
| `chapter_id` | `2,617` | `2,617` | **`100.0%`** | OK |
| `verification_status` (`!= UNVERIFIED`) | `2,617` | `2,617` | **`100.0%`** | OK |
| **`textbook_title`** | **`482`** | `2,617` | **`18.4%`** | **GAP** |
| **`pdf_page_number`** | **`482`** | `2,617` | **`18.4%`** | **GAP** |
| **`printed_page_number`** | **`272`** | `2,617` | **`10.4%`** | **GAP** |

## 2. Physics (`PHY11`) Cross-Volume Availability Breakdown
- `total`: **`320`** chunks
- `Std 11 Physics (Part 2)` (`textbook_title` populated): **`157`** chunks
- `Std 11 Physics (Part 1)` (`textbook_title` populated): **`0`** chunks (`163` chunks have **`textbook_title = None`**!)
- **Root cause:** Original `1,715` `TEXT` rows stored `source_document` as a **PDF filename/path** rather than `textbook_volumes.title`, so joining on `lc.source_document = v.title` left all `1,715` original rows without `textbook_title` / `pdf_page_number` / `printed_page_number`.
- **Cross-volume BM25 benchmark status:** Blocked from comparing `P1` vs `P2` by `textbook_title` until all `1,715` original rows receive authoritative `textbook_id` / `textbook_title` provenance via `chapter_id → textbook_pages.textbook_id → textbook_volumes.id` (or basename match against `textbook_volumes.local_file_path`).

## 3. Recommended Production Provenance Architecture
1. **Authoritative Source Key:** `textbook_volumes.id` (joined via `textbook_pages.chapter_id`, never fragile title string matching).
2. **Pre-Index Scope Filter:** Filter chunks by `(standard_grade, subject_code, textbook_id/volume_part, chapter_id)` **before** building the BM25/Dense index.
3. **Fail-Closed Provenance Rule:** Reject or quarantine rows with missing/contradictory `textbook_id` when an explicit volume scope is requested.
4. **Evidence Sufficiency:** Combine **Policy E** (`nq >= 3`, `score >= 5.0`, `coverage >= 0.40`) with explicit volume/chapter scoping; trigger clarification for `AMBIGUOUS` queries.

## 4. Protected DB Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
