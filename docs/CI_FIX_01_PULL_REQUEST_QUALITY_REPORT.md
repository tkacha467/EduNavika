# CI-FIX-01 — Pull Request #1 Quality, Security & Review Remediation Report

**Date:** 2026-12-30  
**Repository:** `tkacha467/EduNavika`  
**Pull Request:** https://github.com/tkacha467/EduNavika/pull/1 (`feat/pr05-macos-integration` @ `1d2c3f6` → `main`)  
**Final Verdict:** **`PARTIALLY READY`**

---

## 1. GitHub Actions Workflow Run IDs

- **Workflow:** `EduNavika CI` (`.github/workflows/ci.yml`), **Run ID:** `52745665444` (`ubuntu-latest`, Python `3.11.18`, Node `22`)
  - **Backend Quality, Migrations & Regression** (`job/163249629636`): `FAILURE` (`40 failed, 859 passed, 45 skipped`)
  - **Security, Dependency & Sensitive-File Gates** (`job/163249629403`): `FAILURE` (`pip-audit`: `pillow 13.0.0` `CVE-2026-137940`)
  - **Frontend Typecheck, Vitest & Build** (`job/163249629741`): `SUCCESS`
  - **Full-Stack Browser E2E (Playwright)** (`job/163251838179`): `SKIPPED`

---

## 2. Exact Backend Failure Causes (`40` Failures in Run `52745665444`)

1. **Inherited `UnboundLocalError: cannot access local variable 'os'` (`4` failures, inherited from `origin/main` `a452e39`):**
   - `test_sprint5_batch5_pilot_readiness.py`, `test_sprint6a_coverage_and_activation.py`, `test_sprint6b_content_factory.py`, `test_sprint6c_learning_navigator.py` placed `import os` inside `if hist_db.exists():` while referencing `os.getenv(...)` outside the `if` block when `edunavika.db` is absent on CI. **Fixed.**
2. **Feature-Branch CI Runner Bug (`1` failure):**
   - `test_mac02_runtime_safety.py::test_launcher_rejects_occupied_port_without_killing_owner` failed on `ubuntu-latest` because `run_edunavika.command` checked `.venv/bin/python` before `check_port_free`, and GitHub Actions uses system Python. **Fixed** (`EDUNAVIKA_PYTHON` override in `run_edunavika.command` + `test_mac02_runtime_safety.py`).
3. **Gitignored Local Data/DB/Model Fixtures Absent on Fresh Runner (`35` failures):**
   - `data/curriculum/canonical_curriculum_manifest_v2.json` & `source_section_registry_v2.json`, `data/edunavika_runtime.db`, `edunavika.db`, `data/demo/edunavika_release_candidate.db`, `data/staging/*`, `data/research/models/*`, `GSEB-Dataset/*.pdf`, `data/processed/reports/ce5r_*` / `ce6_*`. (Not modified to fake CI passes; requires either CI fixture-profile separation or `skipif` policy decision.)

---

## 3. Exact Security Failure Causes

- **`pip-audit -r requirements.txt`:** `Found 1 known vulnerability in 1 package` → **`pillow 13.0.0` (`CVE-2026-137940`)**, transitive dependency of `rapidocr-onnxruntime` and `rapid_latex_ocr`.
  - **Upstream Status:** `pillow 13.0.0` is the **latest version on PyPI** (`Fix Versions: (none)`). No patched release exists yet; requires owner decision on whether to temporarily add `--ignore-vuln CVE-2026-137940` in CI until upstream releases a fix.
- **`pip-audit -r requirements-dev.txt`:** `0` vulnerabilities.
- **`npm audit --omit=dev`:** `0` vulnerabilities.
- **Sensitive-File Gate:** `BAD_FILES=NONE` (no `.db`, `.sqlite`, `.gguf`, `.env`, or `backups/` tracked).

---

## 4. Automated Review Findings

- **Copilot (`copilot-pull-request-reviewer[bot]`):** Unable to review due to insufficient quota.
- **Codex (`chatgpt-codex-connector[bot]`):** Posted `3` P2 comments:
  1. **`backend/app/services/curriculum_retrieval.py:245` (Valid P2 — Fixed):** `search_grounded()` previously assigned `requested_standard` (or `11`) to every hit without filtering or checking actual curriculum standard. Updated to look up `Standard.grade_number` via `Topic -> Chapter -> Subject -> Standard` and filter out mismatched standards before `RAGEvidenceGate.evaluate()`, with a new regression test in `test_pr05_8_portability_and_retrieval.py`.
  2. **`backend/app/domain/curriculum/dataset_portability.py:50` (Valid Observation — Kept Strict):** `canonical_curriculum_manifest_v2.json` is gitignored on fresh checkouts; falling back silently to the legacy Std 10 `canonical_curriculum_manifest.json` would violate Std 11–12 scope policy, so strict failure is preserved.
  3. **`backend/app/services/exam_asset_registry.py:35` (Valid P2 — Improved):** Added `source_inputs_available` flags (`ce4r_manifest`, `ce4r_inventory`, `jee_disk_pdfs`, `neet_disk_pdfs`) to the registry output so missing local inputs are explicitly visible.

---

## 5. Files Modified (Uncommitted, Awaiting Owner Approval)

- `backend/tests/test_sprint5_batch5_pilot_readiness.py`
- `backend/tests/test_sprint6a_coverage_and_activation.py`
- `backend/tests/test_sprint6b_content_factory.py`
- `backend/tests/test_sprint6c_learning_navigator.py`
- `run_edunavika.command`
- `backend/tests/test_mac02_runtime_safety.py`
- `backend/app/services/curriculum_retrieval.py`
- `backend/tests/test_pr05_8_portability_and_retrieval.py`
- `backend/app/services/exam_asset_registry.py`
- `backend/tests/test_phase_ce2_batch2_batch3_pilot.py` *(from `DATA-SYNC-01`)*
- `docs/DATA_SYNC_01_CURRICULUM_CONTINUITY_REPORT.md` *(from `DATA-SYNC-01`)*
- `docs/CI_FIX_01_PULL_REQUEST_QUALITY_REPORT.md` *(this report)*

---

## 6. Corrective Implementation & 7. Local Regression Results

- `pip check`: `No broken requirements found.`
- `ruff check backend --select E9,F821,F822,F823` & Phase B–D strict Ruff: `All checks passed!`
- `alembic heads` (`n0c1d2e3f4a5`) & disposable `alembic upgrade head`: **PASS**
- `pytest backend/tests --collect-only -q`: **`941 tests collected`** (`0` errors)
- **Fixed Backend Suites (`13` files):** **`48 passed, 4 skipped, 0 failed`** (`3.84s`; `4` skips are missing `data/ce3b_staging.db`)
- **Frontend:** `npm audit --omit=dev` **`0` CVEs**, `tsc --noEmit` **`0` errors**, `84/84` Vitest (`978ms`), `vite build` (`762ms`).
- **Physics Part-I PDF Workstream (Separate):** `test_phase_ce2_batch2_batch3_pilot.py` (`1 passed, 1 failed`: `5 != 7` chapters on `2026` reprint `366982e9...`) remains tracked separately from CI remediation.

---

## 8. Security Audit Results

- `pip-audit -r requirements.txt`: `1` upstream-unpatched CVE (`pillow 13.0.0`, `CVE-2026-137940`, no fix version on PyPI).
- `pip-audit -r requirements-dev.txt`: `0` CVEs.
- `npm audit --omit=dev`: `0` CVEs.
- Sensitive-file gate: `NONE`.

---

## 9. Playwright E2E Skip Reason

`Full-Stack Browser E2E (Playwright)` has `needs: [backend-quality-and-tests, frontend-quality-and-build]` in `.github/workflows/ci.yml:145`; it was skipped solely because `backend-quality-and-tests` failed.

---

## 10. Protected Database Verification

All 4 protected DB SHA-256 checksums verified **unchanged**:
- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
- `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 11. Remaining Blockers

1. **Upstream-unpatched `pillow 13.0.0` (`CVE-2026-137940`)** in `pip-audit` (requires owner decision on temporary CI ignore or upstream wait).
2. **`35` local-fixture-dependent tests** failing on fresh GitHub runners where gitignored `data/*` / `*.db` / `models/*` / `GSEB-Dataset/*.pdf` are absent (requires CI profile filtering `-m "not requires_local_corpus"` or fixture guards).

---

## 12. Proposed Commit Messages (Pending Owner Approval)

1. `fix(ci): resolve UnboundLocalError in sprint5/6 tests and CI python override in macOS launcher`
2. `fix(retrieval): enforce actual curriculum standard in search_grounded and report exam registry input availability`
3. `test(ce2): use repository-relative paths in CE2 Physics pilot test`
4. `docs(ci): add DATA-SYNC-01 and CI-FIX-01 verification reports`
