# EduNavika — Stage 1.7.15: Candidate Quality Review & Promotion Readiness Audit

**Date:** 2026-12-30  
**Mode:** STRICT READ-ONLY AUDIT (`sqlite3` URI `mode=ro`)  
**Target:** `D:\EduNavika\data\ce3b_staging_candidate.db`  
**Final Verdict:** **`READY FOR OWNER-APPROVED STAGING PROMOTION`** *(non-blocking P2/P3 quality & future-work items logged below; STOP condition observed — NO promotion executed)*

---

## 1. Phase A & I — Five-Database SHA-256 Verification (Before == After)

| Database | SHA-256 | Status |
|---|---|---|
| `edunavika.db` (Historical) | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` | **MATCH** |
| `data/edunavika_runtime.db` (Runtime) | `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` | **MATCH** |
| `data/ce3b_staging.db` (Original Staging) | `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` | **MATCH** |
| `backups/ce3b_staging_pre_stage17128.db` | `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1` | **MATCH** |
| `data/ce3b_staging_candidate.db` | `CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15` | **MATCH** |

- **Schema diff (Source vs Candidate):** `TABLES_ADDED = []`, `TABLES_REMOVED = []`.

---

## 2. Phase B — Audit of All `265` `GLYPH_CORRUPTED` Records

- **Total inspected:** **`265`** | **`VERIFIED_LEAK = 0`** | **`ELIGIBLE_LEAK = 0`**
- **Corruption category:** **`265 / 265` (`100%`) are `ASCII_GLYPH_ESCAPE (/cNN)`** (e.g., `/c80/c72/c89/c83/c73/c67/c83` = `"PHYSICS"`). Zero `U+FFFD` replacement characters, zero drop-cap-only false positives.
- **By volume:**
  - `Std 12 Physics (Part 2)`: `124`
  - `Std 11 Mathematics (Combined/Single)`: `72`
  - `Std 12 Chemistry (Part 1)`: `29`
  - `Std 11 Physics (Part 2)`: `14`
  - `Std 11 Physics (Part 1)`: `13`
  - `Std 12 Physics (Part 1)`: `6`
  - `Std 12 Chemistry (Part 2)`: `4`
  - `Std 12 Mathematics (Part 2)`: `3`
- **Representative IDs:** `d6f32c22-792d-4fe8-820f-5d9828e029fb` (Phy11 P1 p.49, `2,573` `/cNN` hits), `77614c6a-162b-435f-8bdd-f05cd400bec9` (p.54, `1,684` hits), `7be73f5d-2f2f-4273-a152-09b892298a35` (p.59, `2,491` hits), `b2a1bc73-5ea3-4359-a180-58f5b152ac16` (p.71, `2,742` hits), `5bcf04e7-7ed8-4916-988e-16db410da084` (p.72, `3,046` hits).
- **`'O scillations'` diagnosis:** **Not** `GLYPH_CORRUPTED` and **not** a classifier false positive. It is a **source-PDF drop-cap spacing artifact** in `chapters.title` (`89b62f4a-80b8-45e9-aae0-e8786680f4e0`, Ch 13); its underlying pages (`109, 110, 111, ...`) are cleanly `BODY / VERIFIED`.

---

## 3. Phase C — Audit of All `6` `UNKNOWN` Records (Diagnostic Only)

| Record ID | Volume / Chapter | Page | Len | Current Role | Evidence | Suggested Role | Confidence |
|---|---|---:|---:|---|---|---|---|
| `59a07550-baf9-4be1-b55d-30b43c0d102b` | Chem11 P1 Ch 101 | `247` | `40` | `UNKNOWN` | `'Notes Answer.indd 234 8/24/2022 14:05:44'` | `NOTES` / `ANSWERS` | High |
| `ac108afd-d2c9-40b5-9571-8257b0d8eb60` | Chem11 P1 Ch 101 | `252` | `39` | `UNKNOWN` | `'Notes Index.indd 239 8/24/2022 14:07:18'` | `NOTES` / `INDEX` | High |
| `efb0ec1e-9772-481f-a558-d6ac3c9926d2` | Chem11 P1 Ch 101 | `253` | `39` | `UNKNOWN` | `'Notes Index.indd 240 8/24/2022 14:07:18'` | `NOTES` / `INDEX` | High |
| `b86a8b15-13f6-4bc4-b945-7cd9dc76ce2f` | Chem11 P2 Ch 3 | `109` | `41` | `UNKNOWN` | `'Notes Answers.indd 332 12/1/2022 11:01:10'` | `NOTES` / `ANSWERS` | High |
| `34922799-2d02-42c1-bf5e-134edfe75b59` | Math12 P1 Ch 6 | `236` | `22` | `UNKNOWN` | `'MA THEMA TICS224 NOTES'` | `NOTES` | High |
| `c363dac7-d9fc-4184-830e-49607a7ff0ba` | Math12 P2 Ch 7 | `247` | `91` | `UNKNOWN` | `'4. 5. 27 6. 128,,15 5 15 ... 11. A 12. C 13. B'` | `ANSWERS` | High |

**Zero** `UNKNOWN` rows contain instructional `BODY` prose.

---

## 4. Phase D & E — `UNRESOLVED` Reconciliation & Full Provenance Audit (`2,187` Rows)

- **`classification_status`:** `VERIFIED = 1,916`, `UNRESOLVED = 271` (`265 GLYPH_CORRUPTED + 6 UNKNOWN`). **`UNRESOLVED_ELIGIBLE_LEAK = 0`**.
- **Provenance (all `2,187` rows):** `ALREADY_POPULATED = 1,715`, `CHAPTER_PAGE_FK_UNIQUE = 472`.
  - `missing_tb = 0` | `unknown_tb = 0` | `missing_page = 0` | `ambiguous_ch_fk = 0` | `cross_vol_mismatch = 0`.

---

## 5. Phase F & G — Retrieval Eligibility & BM25 Regression (Read-Only Candidate)

- Fail-closed gate (`ContentEligibilityPolicy.is_textbook_explanation_eligible`) requires `classification_status == "VERIFIED"` AND `section_role == "BODY"`.

| Mode | Top-1 Volume Accuracy | Cross-Volume Contamination | Latency (30 queries) | Role Leakage |
|---|---:|---:|---:|---:|
| `UNRESTRICTED` | `27/30 (90.0%)` | `25/150 (16.7%)` | `1,467.9 ms` | **`0`** |
| **`EXPLICIT_TEXTBOOK_ID`** | **`30/30 (100.0%)`** | **`0/150 (0.0%)`** | **`717.5 ms`** | **`0`** |

*(Matches Stage 1.7.14 accuracy and zero-contamination / zero-leakage exactly; latency variance reflects cold filesystem/BM25 cache.)*

---

## 6. Phase H — FAISS / Dense Diagnostics

- **Python:** `3.11.9` (64-bit WindowsPE) | **NumPy:** `1.26.4` | **`faiss-cpu`:** `1.13.2`
- **Live import result:** **`FAISS_IMPORT_OK: 1.13.2`** *(previous DLL failure did not reproduce in this shell; however, **real Dense/Hybrid embedding index evaluation has NOT yet been run** — do not treat Dense/Hybrid retrieval as validated until an embedding benchmark is executed).*

---

## 7. Risk Register

| Risk | Severity | Evidence | Impact | Recommended Action |
|---|---|---|---|---|
| `265` `/cNN` ASCII glyph-corrupted chunks | **P2** | `100%` of `GLYPH_CORRUPTED` rows; `ELIGIBLE_LEAK=0` | Reduces recall on affected pages (especially `Phy12 P2`: `124` pages) | Keep excluded; build dedicated `/cNN` decoder / OCR recovery stage later |
| Pre-existing garbled Chem11 chapter titles (`ch=101`, `ch=3`) & Physics drop-cap spacing (`'O scillations'`) | **P2** | Observed in read-only audit | Cosmetic UX / search issue | Normalize titles in a separate curated pass |
| `6` `UNKNOWN` back-matter stubs | **P3** | All are `Notes` / `Index` / `Answers` stubs | Correctly excluded (`ELIGIBLE_LEAK=0`) | Optional classifier rule update in future stage |
| Dense/Hybrid embedding evaluation pending | **P2** | `faiss-cpu 1.13.2` imports cleanly now, no real index eval yet | Only BM25 retrieval is empirically validated | Run real embedding benchmark in a later stage |

---

## 8. Final Verdict & Stop Condition

**Verdict: `READY FOR OWNER-APPROVED STAGING PROMOTION`**  
Every structural, provenance, classification, fail-closed eligibility, BM25 regression, and 5-database checksum check passed with **zero P0/P1 defects**.  
**STOPPED:** Zero DB writes, zero promotions, zero reclassifications, zero Git commits/pushes.
