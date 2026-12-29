# EduNavika — PR-05.7 JEE Advanced Paper Validation

**Date:** 2026-12-28  
**Mode:** Strictly Read-Only

## 1. Corpus Check
- **Total PDFs in `GSEB-Dataset/Dataset/Dataset/jee/`:** **`52`** (`2007`–`2025`, Paper 1 & Paper 2; bilingual EN+HI for `2019`–`2025`).
- **Readable PDFs (`pages > 0`):** **`52 / 52`** (some older PDFs trigger benign `pypdf` xref/object-stream warnings).

## 2. Confirmed Defect — `JEE_ADV_2025_P1_EN` Source Mapping Mismatch
Direct read-only PDF header inspection proves **beyond doubt**:

| File | Pages | Actual Page-1 Header Text |
| :--- | ---: | :--- |
| **`2025_1_English.pdf`** | `31` | **`JEE (Advanced) 2025 Paper 1 1/9 SECTION 1 (Maximum Marks: 12)...`** |
| **`2025_2_English.pdf`** | `21` | **`JEE (Advanced) 2025 Paper 2 1/6 SECTION 1 (Maximum Marks: 12)...`** |

In `data/edunavika_runtime.db`, `exam_papers` row **`JEE_ADV_2025_P1_EN`** (`paper_code = 'P1'`, `total_questions = 48`) is currently linked to **`2025_2_English.pdf` (Paper 2!)**.  
**Recommended remediation (separate authorized batch):** Re-verify extracted question texts for `JEE_ADV_2025_P1_EN` against both PDFs before relabelling either `paper_code` or `source_pdf_path` — never blindly swap the path without checking which paper the 48 stored questions actually came from.

## 3. Rights Status
All `52` PDFs remain **`UNVERIFIED`** for redistribution/research reuse.
