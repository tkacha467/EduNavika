# EduNavika — PR-05.7 Pipeline Gap Analysis

**Date:** 2026-12-28  
**Inspected Modules:** `34` files under `backend/app/ingestion/` + `16` files under `backend/app/retrieval/`.

## Reusable Strengths
- **Ingestion:** `pdf_extractor.py`, `cleaner.py`, `structure.py`, `chunker.py`, `mapper.py`, `content_eligibility.py`, `scientific_recovery_service.py`, `math/` symbolic & formula modules, `ocr/` audit/benchmark modules.
- **Retrieval:** `lexical/bm25.py`, `hybrid.py`, `rrf.py`, `rag_guard.py`, `vector_store/{faiss_store,numpy_store,pgvector_store}.py`.

## Confirmed Gaps & Risks
1. **Severe under-extraction on 3 Part-2 PDFs in `ce3b_staging.db`:** `Std-11_Physics Part 2` (`1` passage / `164`p), `Std-12_Physics Part 2` (`1` passage / `152`p), `Std-12_Maths-Part2` (`23` passages / `248`p).
2. **`JEE_ADV_2025_P1_EN` points to `2025_2_English.pdf` (Paper 2!)** in `data/edunavika_runtime.db`.
3. **NEET UG third-party/scanned assets:** `7/12` require OCR, `3/12` carry `aglasem.com` watermarks, `neet-2020.pdf` is missing `3` pages (`21/24`).
4. **Large PDF handling:** `Std-12_Biology_EnglishMedium.pdf` (`176.8 MB`) requires streaming/bounded page processing.
5. **Rights gating:** All raw PDFs remain `UNVERIFIED` — no automatic promotion allowed.
