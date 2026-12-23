# EI-1 — Deep Textbook Knowledge & RAG Readiness Audit

**Date:** 2026-12-19  
**Branch:** `feat/longitudinal-assessment-engine`  
**Scope:** Read-only audit & architecture design (no model downloads, no DB writes, no fabricated content, no approval bypasses).

---

## 1. Textbook & Curriculum Inventory (Measured Read-Only)

### 1.1 Class 11–12 Staged Textbook Volumes (`data/ce3b_staging.db`)
Total: **`13` volumes, `2,803` physical pages, `598` scientific regions, `464` curriculum concepts** (all `publication_stage = QUALITY_ASSESSED`).

| Volume | Pages | Edition | Status |
|---|---|---|---|
| Std 11 Biology (Combined/Single) | 266 | NCERT (2020) | `QUALITY_ASSESSED` |
| Std 11 Chemistry (Part 1) | 254 | NCERT (2022) | `QUALITY_ASSESSED` |
| Std 11 Chemistry (Part 2) | 110 | NCERT (2020) | `QUALITY_ASSESSED` |
| Std 11 Mathematics (Combined/Single) | 376 | GSEB/NCERT (2025) | `QUALITY_ASSESSED` |
| Std 11 Physics (Part 1) | 186 | GSEB/NCERT (2025) | `QUALITY_ASSESSED` |
| Std 11 Physics (Part 2) | 164 | GSEB/NCERT (2025) | `QUALITY_ASSESSED` |
| Std 12 Biology (Combined/Single) | 240 | NCERT (2020) | `QUALITY_ASSESSED` |
| Std 12 Chemistry (Part 1) | 172 | NCERT (2020) | `QUALITY_ASSESSED` |
| Std 12 Chemistry (Part 2) | 164 | NCERT (2020) | `QUALITY_ASSESSED` |
| Std 12 Mathematics (Part 1) | 236 | **UNVERIFIED** | `QUALITY_ASSESSED` |
| Std 12 Mathematics (Part 2) | 248 | **UNVERIFIED** | `QUALITY_ASSESSED` |
| Std 12 Physics (Part 1) | 235 | GSEB/NCERT (2024) | `QUALITY_ASSESSED` |
| Std 12 Physics (Part 2) | 152 | GSEB/NCERT (2024) | `QUALITY_ASSESSED` |

### 1.2 Runtime Curriculum Hierarchy (`data/edunavika_runtime.db`, Alembic `l8a9b0c1d2e3`)
- **Grade 10 (GSEB):** `9` subjects, `38` chapters, `47` topics (`SCI-10`: `1` ch / `1` topic; `science_and_technology`: `18` ch / `27` topics; `mathematics`: `9` ch / `9` topics; `english_literature_and_language`: `4` ch / `4` topics; `computer_studies`: `2` ch / `2` topics; `10_black-buck_supplementry_reader`, `commerce_and_economics`, `sanskrit`, `shrimad_bhagwat_gita`: `1` ch / `1` topic each).
- **Grade 11 (Science):** `4` subjects, `54` chapters, `233` topics (`BIO11`: `19/100`, `CHE11`: `8/23`, `MAT11`: `14/41`, `PHY11`: `13/69`).
- **Grade 12 (Science):** `4` subjects, `45` chapters, `231` topics (`BIO12`: `9/54`, `CHE12`: `10/83`, `MAT12`: `13/19`, `PHY12`: `13/75`).
- **Runtime Content & MCQs:** `473` `learning_contents` passages (Grade 10 only; **`0` Class 11–12 passages promoted**); **`146` `DRAFT` `mcq_questions`** (`0` `APPROVED`/`PUBLISHED`).

---

## 2. Extraction Quality, Equations, Diagrams & Mapping Deficiencies
- **Page Classification (`2,803` pages):** `1,888` `MACHINE_READABLE`, `728` `MIXED_LAYOUT`, `176` `SCANNED_OR_VECTOR_GLYPH`, `11` `BLANK`.
- **Page Verification Status:** `1,455` `EXTRACTED_NO_CORRUPTION_DETECTED` (`51.9%`), **`986` `NEEDS_MATH_REVIEW` (`35.2%`)**, **`176` `NEEDS_OCR` (`6.3%`)**, **`123` `QUARANTINED_MATH_REGIONS` (`4.4%`)**, `52` `MATH_RECOVERED_UNVERIFIED`, `11` `BLANK`.
- **Multimodal Density:** `2,201` pages flagged with math regions, `583` with diagrams, `197` with tables.
- **Scientific Regions (`598` total: `526` `MATHEMATICAL_EXPRESSION`, `72` `TEXT`):** **`239` `QUARANTINED`**, **`287` `RECOVERED_UNVERIFIED`**, **`55` `FAILED`**, only **`17` `AUTOMATICALLY_VALIDATED` (`2.8%`)**.
- **Concepts (`464` total):** `320` `AUTOMATICALLY_VALIDATED`, `144` `NEEDS_REVIEW`.
- **Edition & Mapping Gaps:** Std 12 Mathematics P1 & P2 editions are `UNVERIFIED`; Grade 10 `SCI-10` vs `science_and_technology` alias split remains in runtime DB; only `31/86` Grade 10 PDFs are present locally.

---

## 3. Retrieval, Embeddings, RAG & Learning Copilot Audit
- **Existing Modules:** `backend/app/retrieval/` (`bm25.py`, `dense.py`, `hybrid.py`, `rrf.py`, `faiss_store.py`, `pgvector_store.py`, `sentence_transformer.py`) and `backend/app/rag/` (`context_builder.py`, `prompt_builder.py`, `retriever.py`, `generator.py`, `validator.py`, `pipeline.py`).
- **Installed Runtime Libraries (Measured):** `faiss: True`, `rank_bm25: True`, `sympy: True`, **`sentence_transformers: False`**, **`torch: False`**, **`transformers: False`**, **`llama_cpp: False`**.
- **Impact:** Dense semantic retrieval is **unavailable**; runtime retrieval operates strictly on **BM25 lexical search** (`DETERMINISTIC_GROUNDED` / keyword overlap).
- **Citation & Approval Guards:** `LearningCopilotService` enforces approved-content allowlists (`HUMAN_APPROVED` + `student_learning=True`), active-exam blocking, prompt-injection sanitization, and citation validation. Because runtime DB currently has `0` `HUMAN_APPROVED` Class 11–12 passages, Class 11–12 RAG answers fall back to empty/insufficient-content notices until reviewed content is promoted.

---

## 4. Local Gemma 3 4B Readiness Assessment
- **Measured Availability (`http://127.0.0.1:11434/api/tags`):** `gemma3:4b` (`3.34 GB`, `Q4_K_M`, `4.3B` parameters) is **online and ready**.
- **Suitability for Grounded Question Generation:**
  - **Suitable for:** Offline/batch `DRAFT` MCQ & worked-explanation drafting grounded in a single verified textbook passage (`num_ctx=1024`, `num_predict=256`, `6.0 GB` RAM gate, `90s` timeout, concurrency `1`).
  - **Not suitable for:** Real-time classroom generation (~`28s`/response), unverified answer keys, multi-chapter synthesis beyond `1024`-token context, or auto-approval without human academic review + `SymPy` quantitative verification.

---

## 5. Target Textbook-Aware RAG Pipeline Design
1. **Structure-Aware Chunking:** Chunk verified `textbook_pages` + `curriculum_concepts` at topic/sub-heading boundaries (`250–400` tokens, preserving `textbook_id`, `chapter_id`, `topic_id`, `pdf_page_number`, `printed_page_number`, `edition`, `verification_status`). Never chunk `QUARANTINED` or `FAILED` math regions into student retrieval indexes.
2. **Dual-Path Retrieval (Phase-Gated):**
   - **Immediate (No new ML installs):** Metadata-filtered **BM25** scoped by `(standard_id, subject_id, chapter_id, topic_id)` + explicit `equation`/`diagram` reference flags and page provenance.
   - **Future (When approved):** Add lightweight ONNX/CPU sentence embeddings into existing `faiss_store.py` / `pgvector_store.py` with RRF (`rrf.py`).
3. **Multimodal Grounding & Citations:** Return `{textbook_title, edition, pdf_page_number, printed_page_number, chapter_title, topic_title, has_diagrams, math_status}` on every retrieved chunk; block `NEEDS_MATH_REVIEW`/`QUARANTINED` regions from student answers unless explicitly flagged as unverified for reviewers.
4. **Grounded Draft Generation:** `Gemma 3 4B` generates structured JSON `DRAFT` MCQs from a single clean chunk → `QuestionQualityValidator` (`12` checks) + `SymPy` equivalence check + duplicate screening → Academic Reviewer queue (never auto-published).

---

## 6. Competitive Examination Catalogue Audit (Runtime DB)
- **`JEE_ADVANCED`:** `3` papers (`2023–2025`), **`402` questions (`0` `VERIFIED`)** — answer-key verification pending.
- **`NEET_UG`:** `1` paper (`2021`), **`200` questions (`187` `VERIFIED`, `13` visual quarantine)**.
- **`JEE_MAIN`:** **`0` papers, `0` questions** in runtime DB (only `TEST_ONLY` fixture ingestion exists in unit tests).

---

## 7. Gaps Blocking Adaptive MCQ, Pattern Detection & Validation
1. **Zero approved Class 11–12 passages** in runtime DB (all `1,715` extracted passages remain in `ce3b_staging.db`).
2. **Zero `APPROVED` MCQs** in runtime DB (`146` `DRAFT` only).
3. **No dense embedding runtime** (`sentence_transformers` / `torch` not installed).
4. **No live `DRAFT` MCQ generator wired to `Gemma 3 4B` + `QuestionQualityValidator` + `SymPy`** for textbook-grounded batch drafting.
5. **Scientific ML training remains `NOT_READY`** (`0` consented longitudinal observations).

---

## 8. Implementation Roadmap (Next Bounded Task)
- **Next Bounded Task (`EI-2`):** Build the **Textbook-Aware Chapter/Topic Retrieval & Citation Service** (`safe_only=True` BM25 over verified `ce3b_staging.db` / approved runtime passages, filtering out `QUARANTINED`/`FAILED` math regions, returning exact textbook/page/chapter/topic/diagram citations) + one bounded `Gemma 3 4B` grounded `DRAFT` MCQ generation smoke test (persisted strictly as `DRAFT`, never auto-approved).
- **Subsequent Tasks:** `EI-3` Academic Review Batch Workflow (Std 10 Ch. 2 + Class 11 Physics P1 clean pages); `EI-4` Competitive PYQ verification (`JEE_ADVANCED` answer keys + `JEE_MAIN` official paper ingestion); `EI-5` Adaptive difficulty calibration & student pattern detection once real assessment logs accrue.
