# EI-2 — Textbook-Aware Retrieval, Citation & Grounded MCQ Verification

**Date:** 2026-12-19  
**Branch:** `feat/longitudinal-assessment-engine`  
**Scope:** Reuses existing `BM25Retriever`, `CurriculumPromotionService`, `QuestionQualityValidator`, `LearningCopilotService._build_ollama_runner`, and `SymPy` (no duplicate architectures, no new downloads, no persistent DB writes).

---

## 1. Implementation Summary (`backend/app/services/textbook_rag_service.py`)
- **Structure-Aware Chunking (`chunk_textbook_passage`):** Splits textbook text at paragraph boundaries (`max_chars=1200`), preserves inline formulas and chapter boundaries, computes SHA-256 `source_fingerprint` per chunk, and leaves missing metadata (`textbook_title`, `edition`, `pdf_page_number`, `printed_page_number`, `chapter_id`, `topic_id`) as `None` (never fabricated).
- **Quarantine & Corruption Filter (`is_passage_technically_clean`):** Blocks `BLANK`, `NEEDS_OCR`, `NEEDS_MATH_REVIEW`, `QUARANTINED_MATH_REGIONS`, `MATH_RECOVERED_UNVERIFIED`, `QUARANTINED`, `FAILED`, replacement chars (`\ufffd`), and PUA glyphs (`[\ue000-\uf8ff]`).
- **Dual-Policy BM25 Retrieval (`TextbookRAGService.retrieve`):**
  - Strict filtering by `standard_grade`, `subject_code`, `chapter_id`, `topic_id`, `language`, and `edition`.
  - **`REVIEWER_DRAFTING`:** Technically clean, non-quarantined authorized passages.
  - **`STUDENT_LEARNING`:** Strictly `HUMAN_APPROVED` AND `purpose_eligibility.student_learning == True` (via `CurriculumPromotionService.is_learning_content_approved`).
  - Falls back to scoped token-overlap only for tiny subsets (`N <= 3`) where `BM25Okapi` IDF collapses to `<= 0`; returns `INSUFFICIENT_EVIDENCE` when no eligible passage matches.
- **Grounded `DRAFT`-Only MCQ Generation (`generate_grounded_draft_mcq`):**
  - Uses local Ollama `gemma3:4b` via `LearningCopilotService._build_ollama_runner` (`timeout_seconds=90.0`).
  - Enforces strict JSON schema parsing, `QuestionQualityValidator.validate_candidate()`, normalized exact + Jaccard (`>= 0.85`) duplicate screening, and optional `SymPy` equality verification (`lhs == rhs`).
  - Output is strictly `status = "DRAFT"` and `formal_assessment_eligible = False` (never auto-approved or published).

---

## 2. Focused Test & Static Analysis Results
- **Pytest (`backend/tests/test_ei2_textbook_rag.py`):** **`3 passed, 7 warnings in 7.85s`** (exit code `0`; FastAPI `on_event` & SwigPy deprecation warnings).
  - `test_ei2_dual_policy_quarantine_isolation_and_citations` — PASS (approval enforcement, quarantine exclusion, strict subject/topic/edition isolation, exact citations)
  - `test_ei2_chunking_does_not_fabricate_missing_metadata` — PASS
  - `test_ei2_grounded_draft_generation_validation_duplicate_and_sympy` — PASS (valid `DRAFT`, malformed JSON rejection, wrong `SymPy` equality rejection, exact duplicate rejection)
- **Ruff Check:** **`All checks passed!`** on `backend/app/services/textbook_rag_service.py` and `backend/tests/test_ei2_textbook_rag.py`.
- **Protected Historical Database (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

---

## 3. Bounded Live Gemma 3 4B Smoke Test Evidence
- **Source Passage (Read-Only `data/ce3b_staging.db`):** `Std 11 Physics (Part 2)` | `GSEB/NCERT (2025)` | `pdf_page_number = 1` | `printed_page_number = None` | `486` chars | `EXTRACTED_NO_CORRUPTION_DETECTED`.
- **Latency:** **`33.18s`**
- **Status:** **`DRAFT_READY_FOR_HUMAN_REVIEW`** (`question_status: "DRAFT"`, `formal_assessment_eligible: false`).
- **Generated Question:** *"According to the passage, what is the primary sentiment expressed towards one's country?"* (`correct_option: "B"` — *"A feeling of love and pride."*).
- **Citation Provenance:** `source_fingerprint: "cd7fad29d24ff4ed32a75b743f63c08a2350884849351581625546620e46e3a5"`, `printed_page_number: null` (not fabricated).
- **Important Quality Finding:** Because the smoke query ordered by `pdf_page_number ASC` without filtering `chapter_id IS NOT NULL`, it selected **front-matter page 1** (the National Pledge). Gemma faithfully stayed grounded to the passage (zero hallucination), demonstrating that **batch question generation must filter `chapter_id IS NOT NULL`** to exclude front-matter, TOC, and copyright pages.

---

## 4. Remaining Blockers
1. **Front-Matter Exclusion Filter:** Require `chapter_id IS NOT NULL` when sampling `data/ce3b_staging.db` for academic MCQ drafting.
2. **Dense Semantic Embeddings:** `sentence_transformers` and `torch` are not installed; retrieval remains lexical BM25.
3. **Human Academic Approval:** Runtime DB still has `0` `HUMAN_APPROVED` Class 11–12 passages and `0` `APPROVED` MCQs.
