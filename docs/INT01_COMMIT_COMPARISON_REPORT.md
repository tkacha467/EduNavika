# EduNavika — INT-01 Five-Commit Semantic Review (`4b830fb..7cbf707`)

| Commit | Purpose | Files Changed | Interaction with Isha's Work |
|---|---|---|---|
| `861546b` | Route-level code splitting & listener-leak fixes | `LandingView.ts`, `Login.ts`, `GlobalSearch.ts`, `main.ts`, `router.ts`, `nav.ts`, `perf01Optimization.test.ts` | Auto-merged cleanly in `router.ts`; preserves async `logout()` |
| `5ccf169` | Login-intent shell prefetch & chunk retry guards | `Login.ts`, `main.ts`, `router.ts`, `nav.ts`, `perf02AuthLoading.test.ts` | Compatible with `authEpoch` logout-vs-refresh guard |
| `ab2d1b2` | HTTP security headers middleware & `feat/*` CI trigger | `.github/workflows/ci.yml`, `backend/app/main.py`, `test_sec01_security_headers_and_authz.py` | Zero overlap; strengthens runtime auth headers |
| `be25194` | Split `requirements-runtime.txt` vs `requirements-ocr.txt` & CI audit gates | `.github/workflows/ci.yml`, `requirements*.txt` | Zero overlap; isolates `pillow==13.0.0` (`CVE-2026-137940`) |
| `7cbf707` | Freeze checkpoint docs & `Dockerfile.backend` alignment | `Dockerfile.backend`, `FREEZE01_FINAL_ENGINEERING_CHECKPOINT.md`, `PROJECT_STATUS.md`, `ROADMAP.md` | Conflict only in `docs/PROJECT_STATUS.md` (resolved) |
