# EduNavika — INT-01 Regression Report

Executed directly against the unified uncommitted candidate in **`D:\EduNavika_INT01`** (`integration/edunavika-unified-int01`, merge of `fd85fc24` + `7cbf707`).

| Check | Exit Code | Result | Duration |
|---|---:|---|---:|
| Backend 35-suite pytest (34 prior + `test_sec01_security_headers_and_authz.py`, `D:\EduNavika_Integration\.venv`, `-p no:cacheprovider`) | **`0`** | **`181 passed, 7 skipped, 0 failed, 8 warnings`** | `147.75s` |
| Frontend `npm ci` (`D:\EduNavika_INT01\frontend`) | **`0`** | **`54` packages installed** | `16s` |
| Frontend `npm run typecheck` (`tsc --noEmit`) | **`0`** | **PASS (`0` errors)** | — |
| Frontend `npm test` (`vitest run`) | **`0`** | **`33/33` files, `151/151` tests PASS** (includes `perf01`, `perf02`, `sync03AuthSecurity`) | `5.30s` |
| Frontend `npm run build` (`tsc && vite build`) | **`0`** | **PASS (code-split chunks: `LandingView` `7.72 kB`, `main` `14.17 kB`, `Login` `29.01 kB`, `router` `578.95 kB`)** | `1.68s` |

Skipped backend tests (`7`) remain explicitly documented as external-corpus / local-DB / optional-env checks and are **not** counted as passed.
