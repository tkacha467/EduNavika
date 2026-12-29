# EduNavika — PR-05.7 Proposed Modular Ingestion Architecture

**Status:** Design Specification (no implementation changes made in PR-05.7)

## 13-Stage Controlled Pipeline
1. **Source registration** — immutable SHA-256, original filename, exam/board metadata.
2. **Rights & provenance validation** — gate downstream uses (`INTERNAL_STAGING`, `LEARNING_PRACTICE`, `STRICT_RESEARCH`, `REDISTRIBUTION`).
3. **PDF integrity validation** — page-count check vs. cover text, xref/object-stream check, large-PDF guard.
4. **Text extraction** — reuse `pdf_extractor.py` (with lazy `pymupdf` fallback).
5. **OCR fallback** — reuse `ocr/ocr_engine.py` + `math/formula_recognizer.py` only for flagged image/math regions.
6. **Structural parsing** — reuse `structure.py` + `structure_auditor.py` (block exercise-stem topic pollution).
7. **Chapter/topic mapping** — reuse `mapper.py` + `ProductScopePolicy` (active Std 11–12 only).
8. **Chunk generation** — reuse `chunker.py` + `chunk_auditor.py` with mandatory provenance fields.
9. **Embedding generation** — optional offline stage (`hash_embedding.py` / `sentence_transformer.py`).
10. **Retrieval indexing** — `bm25.py` (always available) + `numpy_store.py` / `faiss_store.py` / `pgvector_store.py`.
11. **Quality validation** — `quality.py`, `validator.py`, `provenance_auditor.py`, duplicate screening.
12. **Human approval** — explicit `REVIEWER` decision bound to SHA-256 content fingerprint.
13. **Controlled publication** — idempotent promotion to runtime tables only for cleared & approved items.

## Mandatory Chunk Provenance Contract
Every chunk must preserve: `source_document_id`, `original_filename`, `page_number_or_range`, `standard`, `subject`, `chapter`, `topic`, `language`, `extraction_method`, `processing_version`, and `provenance_status` (`UNVERIFIED` by default).
