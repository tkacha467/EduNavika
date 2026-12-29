# EduNavika — Architecture Gap Analysis

**Date:** 2026-12-29

## 1. Confirmed Architectural & Operational Gaps

| Area | Gap / Risk | Severity | Recommended Action |
| :--- | :--- | :---: | :--- |
| **Local GGUF Model** | `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` is a `1,028`-byte zero-padded stub; Ollama (`11434`) is offline | **HIGH** | Document clearly that local LLM runs deterministic fallback until real weights or Ollama are supplied |
| **Corpus Completeness** | `Std-11_Physics Part 2` (`1` passage), `Std-12_Physics Part-2` (`1` passage), `Std-12_Maths-Part2` (`23` passages) in `ce3b_staging.db` | **HIGH** | Re-run targeted extraction in isolated staging copy only |
| **PYQ Data Integrity** | `JEE_ADV_2025_P1_EN` in `edunavika_runtime.db` references `2025_2_English.pdf` (Paper 2); `0` JEE Main PDFs; `neet-2020.pdf` missing `3` pages | **HIGH** | Verify stored 48 questions against both PDFs before relabelling; acquire official JEE Main papers |
| **Test Portability** | `18` tests require git-ignored `data/*` artifacts and `4` tests hardcode another machine's `edunavika.db` SHA-256 (`AA32CC3F...` vs local `993F218F...`) | **MEDIUM** | Apply explicit `EDUNAVIKA_REQUIRE_RESEARCH_FIXTURES`-style gating and env-configured historical checksum baseline |
| **Optional Research ML** | `joblib` / `scikit-learn` / `xgboost` / `lightgbm` absent in `.venv` (now cleanly isolated in `requirements-research.txt`) | **LOW** | Install only in dedicated research-validation environments |
| **Curriculum Hygiene** | `CHE11` OCR casing & exercise-stem topics; `MAT11`/`MAT12` chapter-level/sparse topics; `146/146` runtime MCQs are retired Grade 10 | **MEDIUM** | Author/review Std 11–12 PCMB bank separately (never repurpose Grade 10) |
| **Frontend Bundle** | `main-B7MmhVVT.js` is `659.27 kB` (Vite `> 500 kB` chunk warning) | **LOW** | Add dynamic route code-splitting in a future UI performance batch |
| **Deprecation Warnings** | `114` warnings in full pytest (`on_event` deprecated in FastAPI, `HTTP_422_UNPROCESSABLE_ENTITY` deprecated in Starlette, Alembic `path_separator`) | **LOW** | Migrate to FastAPI `lifespan` and `path_separator = os` in maintenance batch |

## 2. Authoritative Environment Database Architecture
- **Production:** PostgreSQL `17` (mandatory; `config.py` fails closed on non-PostgreSQL URLs or `<32`-char `SECRET_KEY`).
- **Development / Local Runtime:** `data/edunavika_runtime.db` (SQLite, WAL mode, Alembic head `n0c1d2e3f4a5`).
- **Local Demo Launcher (`run_edunavika.bat`):** `data/demo/edunavika_final_rc.db` (`ENV=demo`, `ALLOW_DEV_DEMO_FIXTURES=true`).
- **Automated Testing:** Disposable temp SQLite DBs via `conftest.py` (hard-guarded by `db_guard.py`) + live PG `17` via `EDUNAVIKA_PG_TEST_URL` / `EDUNAVIKA_PG_ADMIN_URL` (`NOT_SET` in this session; `18/18` portability & isolation tests passed).
- **Staging Corpus:** `data/ce3b_staging.db` (read-only staging passages; rights `UNVERIFIED`).
- **Protected Historical Asset:** `edunavika.db` (never migrated or written).

## 3. Security & Isolation Strengths (Verified Green)
- `ED-ARCH-01` CORS/CSRF/`ALLOW_DEV_DEMO_FIXTURES` hardening tests passed inside full suite.
- `PR-03A`, `PR-03B.2A`, `PR-03B.2D` Std 11–12 scope isolation passed.
- `PR-04`, `PR-04.1`, `EI-6S` transaction rollback, durable idempotency, and concurrent write safety passed.
- `ENABLE_RESEARCH_ADAPTIVE_API=False` and `ALLOW_DEV_DEMO_FIXTURES=False` enforced by default.
