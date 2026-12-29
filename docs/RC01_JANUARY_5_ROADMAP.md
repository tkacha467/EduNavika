# EduNavika — RC-01 Roadmap (29 December 2026 – 5 January 2027)

| Date | Target Work | Exit Criteria |
| :--- | :--- | :--- |
| **29 Dec 2026** | *(Complete)* RC-01 deep audit, `run_edunavika.bat` demo-dir fix, Sprint 5/6 hash test fix, full baseline (`868/26/16` + `4/4` fixed = `872` effective) | All 5 `RC01_*.md` docs delivered |
| **30 Dec 2026** | Resolve **B4** (`JEE_ADV_2025_P1_EN` question-to-PDF check) & **B3** (re-extract 3 Part-2 textbooks in isolated staging copy) | Verified counts on isolated DB; zero runtime mutations |
| **31 Dec 2026** | Execute **B7** live PostgreSQL 17 integration tests (`test_sprint10b2_postgresql_integration.py`) with user-supplied interactive env vars | `5/5` PG 17 tests x2 consecutive runs pass |
| **1 Jan 2027** | Resolve **B1**: supply real GGUF weights **or** run Ollama `gemma3:4b`; verify grounded RAG citation output end-to-end | Non-stub model verified; deterministic fallback intact |
| **2 Jan 2027** | Clean `CHE11` OCR casing & `MAT11`/`MAT12` placeholders in staging; expand human-reviewable Std 11 PCMB draft queue (**B2**) | Balanced, provenance-linked drafts queued (`DRAFT` only) |
| **3 Jan 2027** | Add explicit artifact-availability policy for remaining `18` `data/*`-dependent tests (**B10**); trim Vite chunk / FastAPI `lifespan` warnings | Clean reproducible CI profile |
| **4 Jan 2027** | Run full RC-01 backend + frontend (`tsc`, `vitest`, `vite build`) + live Playwright E2E vertical slice | All supported tests green; zero console/network errors |
| **5 Jan 2027** | RC-01 release candidate sign-off review (keeping `ENABLE_RESEARCH_ADAPTIVE_API=False`, `HEURISTIC_ONLY`, and explicit `UNVERIFIED` / `NOT_READY` labels) | Release-candidate package ready for demonstration |
