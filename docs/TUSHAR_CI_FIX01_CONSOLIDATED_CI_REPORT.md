# EduNavika — TUSHAR-CI-FIX-01 Consolidated CI Remediation Report

**Date:** 2027-01-01  
**Branch:** `integration/tushar-final`  
**Worktree:** `/Volumes/D-Drive/Developer/EduNavika-tushar-final`  
**Baseline:** `fcbf1d8`  
**Draft PR:** https://github.com/tkacha467/EduNavika/pull/6  

---

## 1. Root-Cause Investigation of Failed CI Runs

Inspected GitHub Actions logs for:
- **MAC-READY-01 (`53123290541`):** `Backend Quality, Migrations & Regression` failed (`1 failed, 902 passed, 44 skipped, 35 deselected`).
- **RESEARCH-QA-01 (`53124374783`):** `Backend Quality, Migrations & Regression` failed (`1 failed, 909 passed, 44 skipped, 35 deselected`).
- **Consolidated CI (`53124723291`):** Inherited the exact same single failure in `Backend Quality, Migrations & Regression` while `Security, Dependency & Sensitive-File Gates` and `Frontend Typecheck, Vitest & Build` succeeded.

### Exact Failing Test & Root Cause
- **Node ID:** `backend/tests/test_sprint9c_interactive_learning.py::test_sprint9c_staging_review_controlled_promotion_and_student_visibility`
- **Failure:** `AssertionError: assert 401 == 403` on `GET /api/v1/academic-review/staging-queue`.
- **Root Cause:** `_make_auth_headers()` in `backend/tests/test_sprint9c_interactive_learning.py` seeded `AuthSession.expires_at = datetime.now(timezone.utc).replace(year=2027)`. Because the system date rolled over to `2027-01-01`, `expires_at <= now` immediately invalidated the session upon creation, returning `401 Unauthorized` instead of `403 Forbidden`.
- **Repo-Wide Scan:** `grep -rn "replace(year=202" backend/tests/` confirmed no other occurrences.

---

## 2. Narrow Fix Applied (Consolidated Branch Only)

- Updated `backend/tests/test_sprint9c_interactive_learning.py` to use `datetime.now(timezone.utc) + timedelta(days=30)` instead of `.replace(year=2027)`.
- Preserved all three original checkpoint ancestries (`7cbf707`, `2e1b3e7`, `beafd75`), all assertions, `HEURISTIC_ONLY`, and `ENABLE_RESEARCH_ADAPTIVE_API=False`.

---

## 3. Local Verification Evidence

- **Backend & Research Regressions (`.venv-research`, `-m "not local_database"`):** **51 passed, 1 deselected** (`local_database` tier), including `test_sprint9c_interactive_learning.py` (`2 passed`).
- **Ruff:** `All checks passed!`.
- **Frontend:** `npx vitest run` (**32 files, 144 passed**), `npm run build` (`tsc && vite build`, built in `777ms`).
- **Full-Stack Playwright E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`
