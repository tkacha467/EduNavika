# NL-STABILIZE — Consolidated Engineering Report

- **Generated:** 2026-12-24T12:02:08.646174+00:00
- **Repository:** `D:\EduNavika` (`feat/longitudinal-assessment-engine` @ `6d7915d`)

## 1. Source Manifest & Isolated Corpus Reconstruction (Workstreams B & C)
- Reconstructed `data/processed/reports/ce3a_13_textbooks_staging_manifest.json` from the 13 verified GSSTB PDFs (`2,812` pages vs `2,803` historical).
- Fixed duplicate `(topic_id, title)` `CurriculumConcept` insertion bug in `backend/app/ingestion/textbook_pilot_service.py`.
- Executed `scripts/run_ce3b_corpus_staging.py` against isolated `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: **13/13** books staged (`2,812/2,812` pages, `3,286` regions, `1,498` `learning_contents`, `365` `curriculum_concepts`, `integrity_check=ok`, `foreign_key_check=[]`, Alembic `n0c1d2e3f4a5`).
- Region statuses: `AUTOMATICALLY_VALIDATED=110`, `RECOVERED_UNVERIFIED=1368`, `QUARANTINED=1604`, `FAILED=204`. Human-reviewed=`0`, rights-cleared=`0`.

## 2. NumPy Vector Store, Embeddings, Retrieval & RAG (Workstreams F, G, H, I)
- Hardened `NumpyVectorStore` (`backend/app/retrieval/vector_store/numpy_store.py`) and added `get_vector_store(backend='auto')` fallback; `2/2` unit tests passed.
- Scale benchmark (`dim=384`): `100` vecs `0.38ms`, `1,000` vecs `1.46ms`, `10,000` vecs `12.89ms`.
- Retrieval benchmark (preliminary 8-passage set): `BM25`, `Hash-Dense`, and `Hybrid RRF` achieved `MRR=1.0`, `Recall@3=1.0`.
- `sentence-transformers` deferred after `--dry-run` showed `torch 2.16.0` + `transformers 5.27.1` (~2+ GB native DLLs with AppControl risk).
- Integrated local GGUF RAG (`qwen2.5-0.5b-instruct-q4_k_m.gguf`) answered supported factual and cross-subject-blocked cases cleanly, but echoed `[chunk_id]` on an out-of-scope query when low-score RRF hits were passed.

## 3. Backend Stabilization, Frontend & Database Protection (Workstreams D, E, J, K, L, M, N)
- Controlled baseline: `701 passed, 112 failed, 26 skipped` (`560.08s`).
- Migrated `test_adaptive_practice.py` fixture from retired Std 10 to Std 11 Physics (`12 passed, 7 failed`, down from `13 failed`).
- Post-stabilization targeted suite (`vector_store`, `scanner`, `pr03*`): **14 passed, 1 skipped**.
- Frontend: `tsc --noEmit` **PASSED**, Vitest **82/82 passed**, `vite build` **PASSED**; `pip check` clean (`106` packages).
- `edunavika.db` SHA-256 unchanged: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`.
- `data/edunavika_runtime.db` unchanged: `integrity_check=ok`, `foreign_key_check=[]`, `106` chapters, `624` topics, `0` questions, `0` `learning_contents`.

## 4. Final Verdicts
- **SOURCE_MANIFEST_RECONSTRUCTION:** `PASS`
- **TEXTBOOK_EDITION_RECONCILIATION:** `PASS`
- **TEXTBOOK_CORPUS_RECONSTRUCTION:** `PASS`
- **CHECKPOINT_AND_RESUME:** `PASS`
- **STAGING_DATABASE_INTEGRITY:** `PASS`
- **CURRICULUM_MAPPING_QUALITY:** `PARTIAL`
- **SCIENTIFIC_CONTENT_VALIDATION:** `PARTIAL`
- **PUBLICATION_ELIGIBILITY:** `BLOCKED`
- **BACKEND_REGRESSION_BASELINE:** `PASS`
- **BACKEND_IMPLEMENTATION_STABILIZATION:** `PARTIAL`
- **RETIRED_SCOPE_ENFORCEMENT:** `PASS`
- **NUMPY_VECTOR_STORE_CORRECTNESS:** `PASS`
- **NUMPY_PRODUCTION_INTEGRATION:** `PASS`
- **FAISS_COMPATIBILITY:** `BLOCKED`
- **HASH_EMBEDDING_FALLBACK:** `PASS`
- **SEMANTIC_EMBEDDING_READINESS:** `BLOCKED`
- **RETRIEVAL_BENCHMARK_STATUS:** `PARTIAL`
- **LOCAL_LLM_FUNCTIONALITY:** `PASS`
- **INTEGRATED_RAG_FUNCTIONALITY:** `PARTIAL`
- **FRONTEND_REGRESSION_STATUS:** `PASS`
- **DEPENDENCY_REPRODUCIBILITY:** `PASS`
- **LIVE_DATABASE_PROTECTION:** `PASS`
- **HISTORICAL_DATABASE_PROTECTION:** `PASS`
- **NL03B_LIVE_RESTORATION_READINESS:** `BLOCKED`
- **MIGRATION_COMPLETION_READINESS:** `PARTIAL`
