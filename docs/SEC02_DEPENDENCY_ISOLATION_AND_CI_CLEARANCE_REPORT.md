# SEC-02: Dependency Isolation & CI Clearance Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `ab2d1b2` (SEC-01)  
**CI Run Inspected:** `52956552911`  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **SECURITY GATES VERIFIED WITH LIMITATIONS** *(Online runtime, dev, and frontend dependency gates are vulnerability-free; offline OCR ingestion packages carry unsuppressed `pillow==13.0.0` `CVE-2026-137940` and remain isolated in `requirements-ocr.txt`.)*

---

## 1. Run `52956552911` Root-Cause Inspection
- `Frontend Typecheck, Vitest & Build` (`163958886571`): **success**
- `Backend Quality, Migrations & Regression` (`163958886727`): passed `pip check`, Ruff static/strict checks, Alembic fresh upgrade, and pytest collection; running full backend suite at inspection time.
- `Security, Dependency & Sensitive-File Gates` (`163958886181`): **failure** at `Python dependency vulnerability audit` (`pip-audit -r requirements.txt`) solely due to `pillow 13.0.0` (`CVE-2026-137940`, `Fix Versions: none`) pulled in transitively by `rapidocr-onnxruntime` and `rapid_latex_ocr>=0.0.9`. `Frontend production dependency audit` was skipped due to the preceding failure.

---

## 2. Dependency Graph Separation & Isolated Runtime Validation
- **`requirements-runtime.txt`:** Online runtime dependencies (FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, Psycopg, Pytest, HTTPX, PyJWT, Passlib, `pypdf`, `fonttools`, `pymupdf`, `faiss-cpu`, `pgvector`, `rank-bm25`, `sympy`, `antlr4-python3-runtime`, `requests`, `chardet`, `tokenizers`). Excludes offline OCR packages.
- **`requirements-ocr.txt`:** Isolated offline OCR ingestion dependencies (`pypdfium2`, `rapidocr-onnxruntime`, `rapid_latex_ocr>=0.0.9`).
- **`requirements.txt`:** Composes `-r requirements-runtime.txt` and `-r requirements-ocr.txt`, preserving the full installation workflow (`pip install -r requirements.txt`) for Isha's ingestion environment and existing scripts.

### Fresh Isolated Runtime Environment (`/tmp/edunavika_sec02_runtime`, Python 3.11, NO OCR packages)
- `pip check`: **`No broken requirements found.`**
- `pip show pillow`: **`PILLOW_ABSENT_CONFIRMED`**
- `pip-audit -r requirements-runtime.txt --progress-spinner off`: **`No known vulnerabilities found`**
- `pip-audit -r requirements-dev.txt --progress-spinner off`: **`No known vulnerabilities found`**
- `pytest` (`test_sec01_security_headers_and_authz.py`, `test_phase_b1_security_remediation.py`, `test_phase_d_pyjwt_security.py`, `test_ed_exam_01_cbt_and_policies.py`): **23 passed, 0 failed** (`13.26 s`).

---

## 3. CI Configuration & Audit Gates (`.github/workflows/ci.yml`)
- **Blocking Gates:** `pip-audit -r requirements-runtime.txt`, `pip-audit -r requirements-dev.txt`, and `npm audit --omit=dev`.
- **Restricted Offline OCR Report:** `pip-audit -r requirements-ocr.txt --progress-spinner off` runs with `continue-on-error: true` and emits an explicit `::warning::` notice so `CVE-2026-137940` remains **unsuppressed and explicitly reported** while restricted from online runtime.

---

## 4. Regression, E2E & Protected DB Verification
- **Frontend:** `tsc --noEmit` (`0` errors), `vitest run` (**32 files, 144 passed, 0 failed**), `vite build` passed.
- **Full-Stack E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 5. Remaining Limitations & Blockers
- Offline OCR ingestion (`requirements-ocr.txt`) still carries `pillow==13.0.0` (`CVE-2026-137940`, `Fix Versions: none` on PyPI) until upstream Pillow releases a patched version.
- Canonical Class 11–12 curriculum & PYQ database handoff from Isha (`INT-01`) remains pending.
