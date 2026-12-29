# EduNavika — RC-01 Data Lineage & Curriculum Mapping

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only

## Lineage Chain
`GSEB-Dataset PDFs (93 files, 92 unique)` → `data/ce3b_staging.db (13 volumes, 2,803 pages, 1,715 passages)` → `data/edunavika_runtime.db (99 chapters, 464 active Std 11–12 topics, 0 Std 11–12 MCQs)` → `Learning/Assessment/RAG APIs`

## Key Integrity Metrics
- **Orphaned passages in `ce3b_staging.db`:** **`0`**
- **Distinct topics covered by staged passages:** **`254 / 464` (54.7%)** — `210` topics (`45.3%`) uncovered.
- **Unmapped PYQ `topic_id` in runtime `questions`:** **`0 / 602`** (all rows link to a topic row, though `JEE_ADV` 2023–2025 row counts are corrupted).
- **Missing `source_content_id` on runtime `mcq_questions`:** `80 / 146` (`54.8%`, all retired Grade 10).
- **Grade 10 contamination in `ce3b_staging.db`:** **`0`** passages.
- **Curriculum naming issues:** `CHE11` OCR casing/exercise-stem topics; `MAT11`/`MAT12` chapter-level/sparse topics.
