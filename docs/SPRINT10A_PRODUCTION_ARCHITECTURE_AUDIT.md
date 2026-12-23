# Sprint 10A — Production Architecture & Performance Audit

**Date:** 2026-12-18  
**Branch:** `feat/longitudinal-assessment-engine`  
**Baseline Commit:** `4983da1`  
**Protected Historical Database (`edunavika.db`):** SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged)

---

## 1. Current Architecture Summary
EduNavika is currently structured as a **modular monolith**:
- **Backend:** FastAPI + SQLAlchemy 2.x + Alembic (`l8a9b0c1d2e3`, 50 ORM tables) with domain-separated routers (`auth`, `curriculum`, `adaptive`, `exams`, `longitudinal`, `teacher`, `academic_review`, `content`, `analytics`) and service modules (`LearningNavigatorService`, `ChapterExamService`, `CompetitiveAssessmentService`, `TeacherIntelligenceService`, `TeacherInterventionService`, `LearningCopilotService`, `CurriculumPromotionService`, `PYQProcessingEngine`).
- **Database:** Local development/staging uses SQLite (`data/edunavika_runtime.db`, WAL mode + `PRAGMA foreign_keys=ON`); `backend/app/core/config.py` enforces fail-closed production guards (`ENV=production` rejects `sqlite:///` URLs and `SECRET_KEY < 32` chars). Static textbook staging (`data/ce3b_staging.db`) and historical `edunavika.db` are accessed strictly via read-only SQLite URIs (`?mode=ro&uri=true`).
- **Frontend:** Pure-DOM TypeScript + Vite SPA (`frontend/src/`), compiled to `dist/assets/main-U-BZRKAL.js` (`583.50 kB`, `145.62 kB` gzip).
- **Local AI:** `LearningCopilotService` connects to local Ollama (`0.34.1`, `gemma3:4b`) at `127.0.0.1:11434` with deterministic grounded fallback (`DETERMINISTIC_GROUNDED`).

---

## 2. Measured Test Performance Findings (`output/sprint9r_regression.xml`)
- **Suite Totals (Measured):** `suite_time = 6671.512s` (`1:51:11`), `sum_case_time = 6665.92s`, `764` collected cases (`759 passed, 5 skipped, 0 failed, 86 warnings`).
- **Top 20 Slowest Tests (Measured):** `5,781.62s` cumulative (**`86.7%`** of total runtime). Top 7 alone consume **`5,654.07s` (`84.8%`)**:
  1. `test_ocr_engine_benchmark::test_ocr_engine_initialization` — **`2674.11s`** (44.6 min)
  2. `test_ocr_engine_benchmark::test_ocr_benchmark_runner_structure` — **`1104.24s`** (18.4 min)
  3. `test_phase_ce2r_recovery_and_safety::test_bounded_resumable_107_page_recovery_and_safe_retrieval` — **`615.19s`**
  4. `test_phase_ce3a_batch3_staging::test_std11_maths_controlled_staging_idempotency_and_publication_gate` — **`524.73s`**
  5. `test_phase_ce3a_batch2_formula_recognition::test_rapid_latex_ocr_provider_on_bounded_quarantined_sample` — **`505.82s`**
  6. `test_phase_ce2_batch2_batch3_pilot::test_std11_physics_part1_complete_pilot_ingestion_idempotency_and_retrieval` — **`134.62s`**
  7. `test_phase_ce3b_batch3_resume::test_interrupted_recovery_resume_and_multipart_subject_sharing` — **`95.36s`**
  8–20. Remaining 13 tests (`test_real_http_auth_integration`, `test_exam_topic_applicability`, `test_phase_1_3l_adversarial_audit`, `test_phase_e5_sync_audit`, `test_phase_b1_security_remediation`, `test_curriculum_seeding`, `test_phase_c1r_schema_parity_and_workflows`) range from `14.13s` down to `8.05s`.
  - Remaining **744 tests** complete in **`884.30s`** (~`1.19s`/test).
- **Sprint 8 (`1074.07s`) vs Sprint 9 (`6671.68s`) Comparison:**
  - **Measured:** `test_ocr_engine_benchmark` (`test_ocr_engine_initialization` + `test_ocr_benchmark_runner_structure`) alone consumed **`3,778.35s`** (~63 min), which accounts for `67.5%` of the `+5,597.61s` increase over Sprint 8. Both tests instantiate `OCREngine()` (`backend/tests/test_ocr_engine_benchmark.py`).
  - **Suspected Cause (Unmeasured in Isolation):** Running `OCREngine()` / PaddleOCR / RapidOCR initialization with `BypassSandbox: true` on Windows likely triggered heavy CPU model loading or external model-check/network-timeout stalls compared to sandboxed/cached Sprint 8 runs, alongside CPU/memory contention across the CE2R/CE3A/CE3B OCR tests (`+1,875.72s`).
  - **Recommendation:** Separate `pytest` profiles (`fast` unit/API < 3 min, `integration` < 10 min, `ocr`/`heavy` on-demand/nightly) via `@pytest.mark.ocr` / `@pytest.mark.slow`.

---

## 3. Production Architecture & Scalability Bottlenecks
1. **Database Pooling (`backend/app/core/database.py`):** `create_engine()` omits PostgreSQL pool settings (`pool_size`, `max_overflow`, `pool_pre_ping=True`, `pool_recycle=1800`).
2. **In-Process Exam Finalizer (`backend/app/main.py`):** `_periodic_exam_finalizer()` runs inside every Uvicorn worker every `60s` unless `DISABLE_BACKGROUND_FINALIZER=1` is set; multi-worker web deployments will duplicate `finalize_expired_sessions_batch` sweeps.
3. **Auth Rate-Limit Contention (`backend/app/services/authentication_service.py`):** `AuthRateLimit` uses DB `with_for_update()` row locks. Multi-worker safe at low/moderate traffic, but becomes a write-lock hotspot under login bursts; should move to Redis sliding-window counters at higher scale.
4. **Local Ollama Concurrency (`backend/app/services/learning_copilot_service.py`):** `_INFERENCE_SEMAPHORE = threading.Semaphore(1)` is process-local, `127.0.0.1` only, and synchronous (`urllib.request.urlopen`, `90s` timeout, `6.0 GB` RAM gate). Multiple Uvicorn workers can bypass the per-process semaphore and exhaust host RAM, and ~28s inference cannot scale synchronously to concurrent classrooms.
5. **Frontend Bundle & Dashboard Request Fan-Out:**
   - `dist/assets/main-U-BZRKAL.js` is **`583.50 kB`** (`145.62 kB` gzip), triggering Vite's `> 500 kB` chunk warning due to eager loading of all student/teacher/reviewer/exam modules.
   - Playwright E2E network trace (`browser_e2e_sprint9f_integrated.py`) measured **~11+ API calls** on `#/student/dashboard` load, including duplicate `/adaptive/revision-plan/...` and `/longitudinal/*` requests across dashboard widgets.

---

## 4. Target Modular Production Architecture
Prefer a **modular monolith** (single deployable backend codebase with clean service boundaries) over premature microservices:
- **Web/API Tier:** Stateless Uvicorn/Gunicorn workers behind a reverse proxy (TLS termination, gzip/brotli, static SPA CDN/serving) with `DISABLE_BACKGROUND_FINALIZER=1`.
- **Primary Database:** **PostgreSQL 15/16** (`psycopg` + SQLAlchemy `pool_size=20`, `max_overflow=20`, `pool_pre_ping=True`, `pool_recycle=1800`) + **PgBouncer** (transaction pooling) when worker count grows.
- **Cache & Coordination:** **Redis** for auth rate limiting, short-TTL read-through caching of approved curriculum hierarchies, and distributed worker locks/queues.
- **Dedicated Background Worker:** Separate worker process/container running `finalize_expired_sessions_batch`, async AI Copilot / question-generation jobs, and scheduled study/research exports.
- **Object Storage:** S3-compatible bucket (behind signed/authenticated proxy `/api/v1/exams/assets/*`) for PYQ/textbook diagrams instead of local disk.
- **Observability & Backups:** Structured JSON logs, Prometheus/OpenTelemetry latency & pool metrics, health/readiness probes (`/health`, `/ready`), and automated daily PostgreSQL `pg_dump`/WAL archiving with verified restore drills.

### Performance Targets & Staged Load-Testing Strategy (Unmeasured — Targets Only)
- **Targets:** API p95 `< 250ms` (read) / `< 500ms` (exam submit); `0%` 5xx under target classroom burst; Vite initial JS chunk `< 300 kB` gzipped/split.
- **Staged Load Testing (k6 / Locust):** Stage 1: single-classroom burst (50 concurrent students starting/submitting CBT); Stage 2: multi-school soak (250–500 concurrent users across dashboard + CBT + teacher analytics); Stage 3: failure-injection (PostgreSQL pool saturation, Redis outage fallback, Ollama timeout fallback).

---

## 5. PostgreSQL Migration Strategy
1. **Engine & Pool Hardening:** Add conditional PostgreSQL pooling (`pool_pre_ping=True`, `pool_size`, `max_overflow`, `pool_recycle`) in `backend/app/core/database.py`.
2. **Schema & Alembic Verification:** Run `alembic upgrade head` (`l8a9b0c1d2e3`) on a clean PostgreSQL 15/16 instance; verify `Enum` types, `JSON`/`JSONB` columns, `DateTime(timezone=True)`, `users.role` (`VARCHAR(8)`), and partial unique indexes (`postgresql_where` already defined on `teacher_actions` and `student_enrollments`).
3. **Data Cutover (If Migrating Runtime Seeded Curriculum):** Export/transform clean runtime curriculum & verified PYQs (`scripts/` ETL), validate row counts and foreign keys, and keep `edunavika.db` and `ce3b_staging.db` strictly read-only/offline.

---

## 6. Technical Debt Audit (Prioritized)
| Priority | Finding | Location / Evidence |
|---|---|---|
| **P0** | Multi-worker duplicate background finalizer sweeps unless disabled per worker | `backend/app/main.py` (`_periodic_exam_finalizer`) |
| **P1** | Missing PostgreSQL connection pool configuration (`pool_pre_ping`, `pool_size`, `pool_recycle`) | `backend/app/core/database.py` |
| **P1** | Deprecated `@app.on_event("startup"/"shutdown")` lifecycle hooks | `backend/app/main.py:48,72` |
| **P1** | Frontend dashboard duplicate API fetches + `583.50 kB` unsplit JS bundle | `StudentViews.ts`, `router.ts`, `vite build` |
| **P1** | `test_ocr_engine_benchmark` (`3,778.35s`) & unprofiled OCR tests inflating CI regression time | `backend/tests/test_ocr_engine_benchmark.py`, `pyproject.toml` |
| **P2** | Starlette `HTTP_422_UNPROCESSABLE_ENTITY` & `cookies=` deprecations; Alembic `path_separator` warning | `backend/app/`, `backend/alembic.ini` |
| **P2** | Incomplete Playwright click coverage for live CBT submission & revision completion transitions | `backend/tests/browser_e2e_sprint9f_integrated.py` |
| **P3** | Markdown trailing whitespace (`  ` line breaks) in `docs/SPRINT9*.md` & `RapidLaTeXOCR` / pytest class-fixture warnings | `docs/SPRINT9*.md`, `test_mathematical_adversarial_suite.py` |

---

## 7. Sprint 10B Implementation Plan
1. Migrate `backend/app/main.py` from `@app.on_event` to FastAPI `lifespan` context manager and gate `_periodic_exam_finalizer` cleanly for multi-worker vs dedicated worker mode.
2. Add PostgreSQL pooling configuration (`pool_pre_ping=True`, `pool_size`, `max_overflow`, `pool_recycle`) in `backend/app/core/database.py` + `backend/alembic.ini` `path_separator = os`.
3. Add `pytest` markers (`ocr`, `slow`) in `pyproject.toml` so default CI runs fast (`< 5 min`) while preserving full OCR benchmarks on demand.
4. Implement route-level dynamic `import()` code-splitting in `frontend/src/routes/router.ts` (bringing main chunk `< 500 kB`) and deduplicate dashboard `/adaptive/revision-plan` + `/longitudinal/*` fetches in `StudentViews.ts`.
5. Extend Playwright E2E to cover live CBT submission + revision completion clicks, and clean up `HTTP_422_UNPROCESSABLE_ENTITY` / `cookies=` deprecation warnings.
