# EduNavika — SYNC-04 Dependency Security Audit

## 1. Python Dependencies

- `d:\EduNavika_Integration\.venv\Scripts\python.exe -m pip check`: **`No broken requirements found.`** (exit code `0`).
- Zero unauthorized upgrades or heavy DL package installs.

## 2. Frontend Dependencies (`npm audit --json`)

| Scope | Exit Code | Info | Low | Moderate | High | Critical | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Production (`--omit=dev`)** | **`0`** | `0` | `0` | `0` | `0` | `0` | **`0`** |
| **All (including `devDependencies`)** | `1` | `0` | `0` | `3` | `0` | `3` | **`6`** |

### Detailed Dev-Only Advisories (Root Cause: `vitest` 2.x tree)

| Package | Severity | Direct? | Vulnerable Range | Key Advisory IDs | Fix Available |
|---|---|---|---|---|---|
| `vitest` | **critical** | Yes | `<=4.1.10` | `GHSA-5xrq-8626-4rwp`, `GHSA-82fw-gwwq-j7x9` | `vitest@5.1.2` (`isSemVerMajor: true`) |
| `tinypool` | **critical** | No | `<=2.1.1` | `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr` | `vitest@5.1.2` (major) |
| `vite` | **critical** | No (via `vitest`) | `<=6.4.5` | `GHSA-p4f5-76q4-ffq7`, `GHSA-4w7w-66w2-5vf9`, `GHSA-fx2h-pf6j-xcff` (+ `launch-editor` advisories) | `vitest@5.1.2` (major) |
| `@vitest/mocker` | moderate | No | `<=4.1.11` | `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8` | `vitest@5.1.2` (major) |
| `esbuild` | moderate | No | `<=0.24.2` | `GHSA-67mh-4wv8-2f99` | `vitest@5.1.2` (major) |
| `vite-node` | moderate | No | `<=2.2.0-beta.2` | (via `vite`) | `vitest@5.1.2` (major) |

## 3. Exposure & Remediation Decision

- **Production runtime bundle:** **Zero known npm vulnerabilities** (`npm audit --omit=dev` exits `0`).
- **Development exposure:** Applies only when running Vite/Vitest UI servers exposed to untrusted networks or sites. Keep dev servers bound strictly to `127.0.0.1` (`--host 127.0.0.1`).
- **Why not auto-upgraded in SYNC-04:** Every fix requires a **major version upgrade (`vitest` 2.x → 5.1.2)**; uncontrolled major upgrades and `npm audit fix --force` are prohibited in SYNC-04.
- **Recommended follow-up:** Schedule a dedicated `chore(deps): upgrade vitest 2 -> 5` PR with full frontend test suite re-verification.
