# EduNavika — SYNC-04A Development Dependency Security Report

- **Production npm vulnerabilities (`npm audit --omit=dev`):** **`0`** (exit `0`).
- **Development-only advisories:** **`6`** (`3` moderate, `3` critical), **all rooted in the `vitest` 2.x tree** (`vitest`, `tinypool`, `vite` via vitest, `@vitest/mocker`, `esbuild`, `vite-node`).
- **Remediation requirement:** `npm` reports every advisory requires **`vitest@5.1.2` (`isSemVerMajor: true`)** — a 3-major-version jump (`2.x` → `5.x`).
- **Decision (SYNC-04A):** Per hard restrictions, **no** `vitest@5.1.2` install and **no** `npm audit fix --force` was executed.
- **Mitigation:** Bind Vite/Vitest UI dev servers strictly to `127.0.0.1`.
- **Migration plan (separate PR):**
  1. Create branch `chore/upgrade-vitest-5`.
  2. Upgrade `vitest` to `5.x` and update any deprecated mocking/config APIs.
  3. Re-run `npm run typecheck`, `npm test`, `npm run build`, and `npm audit`.
