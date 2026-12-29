# EduNavika — RC-01 Feature Traceability Matrix

**Audit Date:** 2026-12-29  
**Allowed Classifications:** `IMPLEMENTED_AND_VERIFIED` | `IMPLEMENTED_BUT_UNVERIFIED` | `PARTIALLY_IMPLEMENTED` | `NOT_IMPLEMENTED` | `BLOCKED`

| Feature Area | Key Evidence | Status |
| :--- | :--- | :--- |
| **Auth, JWT, Refresh Rotation, CSRF, RBAC** | `ED-ARCH-01` (`7/7`), `test_real_http_auth_integration.py`, full suite pass | `IMPLEMENTED_AND_VERIFIED` |
| **CORS & Production Config Fail-Closed** | `config.py` enforces PG + 32-char `SECRET_KEY`; `ED-ARCH-01` pass | `IMPLEMENTED_AND_VERIFIED` |
| **Std 11–12 Product Scope Isolation** | `PR-03A`, `PR-03B.2A`, `PR-03B.2D` pass; `ProductScopePolicy` enforced | `IMPLEMENTED_AND_VERIFIED` |
| **Learning Event Persistence & Idempotency** | `PR-04`, `PR-04.1`, `EI-6S`, SQLite `BEGIN` guard, `(timestamp DESC, id DESC)` | `IMPLEMENTED_AND_VERIFIED` |
| **Frontend Build & Component Tests** | `tsc --noEmit` 0 errors, Vitest `15/15` (`84/84`), `vite build` `1.71s` | `IMPLEMENTED_AND_VERIFIED` |
| **SQLite Migrations & Portability** | `24` migrations, single head `n0c1d2e3f4a5`, `18/18` portability/isolation pass | `IMPLEMENTED_AND_VERIFIED` |
| **PostgreSQL 17 Live Integration** | Service running on `5432`; `EDUNAVIKA_PG_TEST_URL` unset in this session | `IMPLEMENTED_BUT_UNVERIFIED` |
| **BM25 / NumPy / FAISS / Hybrid RRF RAG** | `faiss 1.13.2` + BM25 + RRF tests pass in full backend suite | `IMPLEMENTED_AND_VERIFIED` |
| **Textbook Corpus Staging (`ce3b_staging.db`)** | `1,715` passages (`0` Grade 10), **but** `Physics P2` (`1`/`1`), `Maths P2` (`23`) under-extracted | `PARTIALLY_IMPLEMENTED` |
| **Std 11–12 PCMB Approved Practice Bank** | `146/146` runtime MCQs are retired Grade 10; `8` Std 11 drafts in `data/research_drafts/pr05_5/` | `PARTIALLY_IMPLEMENTED` |
| **JEE Advanced PYQ Integration** | `52/52` readable PDFs; **`JEE_ADV_2025_P1_EN` → `2025_2_English.pdf` defect** | `PARTIALLY_IMPLEMENTED` |
| **NEET UG PYQ Integration** | `12` PDFs (`7/12` need OCR, `3/12` `aglasem.com`, `neet-2020` missing `3` pages) | `PARTIALLY_IMPLEMENTED` |
| **JEE Main PYQ Integration** | **`0` PDFs**, **`0` examinations** in runtime DB | `NOT_IMPLEMENTED` |
| **Local GGUF / Ollama Live Inference** | `qwen2.5-0.5b-instruct-q4_k_m.gguf` is **`1,028`-byte zero stub**; Ollama `11434` offline | `BLOCKED` |
| **39-Feature Longitudinal Contract** | `39/39` unique columns; `ENABLE_RESEARCH_ADAPTIVE_API=False` | `IMPLEMENTED_AND_VERIFIED` |
| **Domain Knowledge-Decay ML Training** | Runtime `learning_events = 0`, `0` approvals, `0` pseudonyms; `joblib` absent | `BLOCKED` |
| **Teacher Intelligence & Interventions** | Sprint 7 tests pass inside full backend suite (`868` passed) | `IMPLEMENTED_AND_VERIFIED` |
| **Academic Review RBAC Workflow** | Implemented & tested; `0` human-reviewed Std 11–12 items yet | `IMPLEMENTED_AND_VERIFIED` |
| **Rights & Redistribution Clearance** | All raw PDFs remain `UNVERIFIED` | `BLOCKED` |
