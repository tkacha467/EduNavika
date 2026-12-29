# EduNavika — RC-01 Implementation Plan

**Deadline:** 5 January 2027  
**Audit Date:** 2026-12-29  
**Branch / HEAD:** `main` @ `7d68281` (read-only audit; zero source edits)

---

## 1. Smallest Complete End-to-End Student Workflow (RC-01 Vertical Slice)
1. Student registers / logs in (Std 11–12 Science enforced by `ProductScopePolicy`).
2. Selects **Standard 11/12 → Subject (PCMB) → Chapter → Topic**.
3. Studies a grounded textbook passage (with source document + page citation) or deterministic copilot response.
4. Attempts **approved** practice MCQs / chapter CBT with server-authoritative scoring.
5. Event is durably persisted in `learning_events` (SQLite `BEGIN` guard + unique `idempotency_key`).
6. Student sees updated **observed** performance metrics + revision queue (`HEURISTIC_ONLY`; forgetting forecast honestly marked `NOT_READY`).
7. Student returns in Session 2 and sees continuous history ordered deterministically (`timestamp DESC, id DESC`).

## 2. Dependency-Ordered Implementation Sequence (Reuse Existing Code)
1. **Data Integrity & Corpus Fix (Isolated DB only):**
   - Inspect & reconcile `JEE_ADV_2025_P1_EN` (`exam_papers` points to `2025_2_English.pdf`).
   - Re-run existing `backend/app/ingestion/pipeline.py` on the `3` under-extracted Part-2 textbooks (`Std-11_Physics Part 2`, `Std-12_Physics Part-2`, `Std-12_Maths-Part2`) in a disposable copy of `ce3b_staging.db`.
2. **PostgreSQL 17 Live Verification:**
   - Supply `EDUNAVIKA_PG_TEST_URL` / `EDUNAVIKA_PG_ADMIN_URL` via interactive env and re-run `test_sprint10b2_postgresql_integration.py` (service `postgresql-x64-17` already running on `127.0.0.1:5432`).
3. **Local LLM Grounding Verification:**
   - Replace the `1,028`-byte zero-padded stub `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` with verified weights **or** run local Ollama `gemma3:4b` — keep deterministic fallback active when offline.
4. **Academic Bank & Demo Readiness:**
   - Human-review the `8` PR-05.5 draft Std 11 PCMB items in `data/research_drafts/pr05_5/` (do **not** auto-approve or repurpose retired Grade 10 MCQs).
5. **Final RC-01 Verification Gate:**
   - Full backend regression + frontend `tsc` / `vitest` / `vite build` + live Playwright E2E across the vertical slice.
   - Keep `ENABLE_RESEARCH_ADAPTIVE_API=False` and `ALLOW_DEV_DEMO_FIXTURES=False` in production.

## 3. Existing Code to Reuse (Do NOT Rewrite)
- Auth/RBAC/CORS/CSRF: `backend/app/core/security.py`, `backend/app/core/config.py`, `authentication_service.py`
- Scope Policy: `backend/app/domain/product_scope.py`, `frontend/src/utils/productScope.ts`
- Event Persistence & Pagination: `backend/app/services/event_recorder.py`, `backend/app/api/v1/endpoints/learning_events.py`
- Retrieval/RAG: `backend/app/retrieval/{lexical/bm25.py,hybrid.py,rrf.py,rag_guard.py,vector_store/*}`
- CBT & Scoring: `chapter_exam_service.py`, `competitive_assessment_service.py`, `pyq_processing_engine.py`
- Longitudinal Research Contract: `backend/app/domain/prediction/longitudinal_contracts.py` (`39/39` features)
