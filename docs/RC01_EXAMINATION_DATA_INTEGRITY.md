# EduNavika — RC-01 Examination Data Integrity Report

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only (`data/edunavika_runtime.db` + `GSEB-Dataset/Dataset/Dataset/jee/`)

## Confirmed CRITICAL Defect: `JEE_ADV_2025_P1_EN`
- **`exam_papers` metadata:** `paper_identifier = 'JEE_ADV_2025_P1_EN'`, `paper_code = 'P1'`, `total_questions = 48`, **`source_pdf_path = 'GSEB-Dataset\Dataset\Dataset\jee\2025_2_English.pdf'`**.
- **Actual stored `questions` count:** **`144` rows (`3x` the declared `48`!)**.
- **Cross-check against both actual PDFs:**
  - `2025_1_English.pdf` (`31`p, header `Paper 1`): matched **`4/5`** sampled stored stems.
  - `2025_2_English.pdf` (`21`p, header `Paper 2`): matched **`3/5`** sampled stored stems.
  - Duplicate stems directly observed (`Q1` and `Q3` both begin `'Let ℝ denote the set of all real numbers...'`).
- **Root cause hypothesis (Suspected):** Repeated ingestion runs appended both Paper 1 and Paper 2 questions into the single `JEE_ADV_2025_P1_EN` row without paper-level idempotency/deduplication.

## Current Exam Coverage
- **JEE Main:** **`0`** PDFs, **`0`** DB examinations.
- **JEE Advanced:** **`52/52`** readable PDFs (`2007–2025`); `3` DB `exam_papers` (`2023 P1`, `2024 P1`, corrupted `2025 P1`).
- **NEET UG:** **`12`** PDFs (`5/12` text-extractable p.1, `7/12` OCR-needed, `3/12` `aglasem.com` branding, `neet-2020.pdf` `21/24` pages); `1` DB `exam_papers` (`NEET_2021_M4`, `200` Qs).

**Recommended Resolution:** Re-ingest `2025_1_English.pdf` (`P1`) and `2025_2_English.pdf` (`P2`) separately into a **disposable clone** with unique `(exam_paper_id, paper_question_number)` constraints verified before touching runtime data.
