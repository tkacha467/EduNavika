# PR-05.7 — Educational Corpus Validation & Controlled Ingestion Report

**Date:** 2026-12-29  
**Branch / Baseline:** `main` @ `7d68281`  
**Verdict:** `PR05_7_CORPUS_VALIDATED / CONTENT_DRAFT_GATED`  
**Active Production Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`, `0` formally approved items)

---

## 1. Educational PDF Corpus Validation (`data/processed/reports/pr05_7_corpus_audit.json`)

Validated file identity, byte size, SHA-256 checksums, and `pypdf` readability (`pages > 0`):
- **Std 11–12 PCMB Textbooks:** **`13 / 13`** readable (`100%`).
- **JEE Advanced PDFs (`2007`–`2025`):** **`52 / 52`** readable (`100%`).
- **NEET UG PDFs:** **`12 / 12`** readable (`100%`).
- **Rights Status:** All PDFs remain `UNVERIFIED` / `LOCAL_PDF_ONLY` for public redistribution.

---

## 2. Curriculum & Staged Passage Reconciliation

- **Curriculum Reconciliation:**
  - `data/edunavika_runtime.db`: `624` active topics, **`0`** active Std 9–10 topics.
  - `data/curriculum/canonical_curriculum_manifest_v2.json`: **`1,297`** semantic topics (`1,249` active visible, `0` Std 9–10), preserving valid UUIDs.
- **Staged Textbook Passages (`data/staging/ed_content_02_staging.db`):**
  - Historical `1,715`-passage count belongs to the original laptop's `ce3b_staging.db`; on this workspace's reconstructed staging DB (`ed_content_02_staging.db`), **`1,498`** `learning_contents`, **`3,286`** `textbook_regions`, and **`365`** staging topics exist.
  - **Provenance & Quality:** `1,498 / 1,498` (`100%`) have `source_document` + `source_page`, `38` contain formula markers, `24` short/empty (`< 20` chars, quarantined), and `6` duplicate `content_text` entries.

---

## 3. JEE Advanced 2025 Paper 1 / Paper 2 Source Mismatch Verification

- Direct `pypdf` page-1 header inspection verified:
  - `2025_1_English.pdf` → `"JEE (Advanced) 2025 Paper 1"`
  - `2025_2_English.pdf` → `"JEE (Advanced) 2025 Paper 2"`
- `sprint2_pyq_granular_manifest.json` and `ce4r_granular_manifest.json` already map `JEE_ADV_2025_P1_EN` → `2025_1_English.pdf` (`563a68eb...`) and `JEE_ADV_2025_P2_EN` → `2025_2_English.pdf` (`bdc7e174...`). Neither `edunavika_runtime.db` nor `edunavika_final_rc.db` contains the historical mislinked `exam_papers` row (`[]`).
- Implemented and verified idempotent repair logic in `backend/tests/test_pr05_7_corpus_validation.py` on a disposable SQLite DB (`1` fixed on first run, `0` on second run).

---

## 4. Regressions, Dataset Separation & Remaining Blockers

- **PR-05.7 Regression Suite (`backend/tests/test_pr05_7_corpus_validation.py`):** **`4 passed`**.
- **Dataset Separation:** Textbooks, JEE Main, JEE Advanced, NEET UG, original practice (`DRAFT`), and ASSISTments longitudinal research datasets remain strictly isolated; `0` unreviewed items promoted.
- **Remaining Blockers:** Human academic review & `CLEARED_PUBLICATION_RIGHTS` clearance, `pymupdf._extra` Windows Application Control DLL block, and missing standalone official answer keys for historical JEE Advanced papers.
