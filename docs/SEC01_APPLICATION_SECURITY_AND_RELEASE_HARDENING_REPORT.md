# SEC-01: Application Security & Release Hardening Report

**Date:** 2026-12-31  
**Branch:** `feat/edunavika-ui-integration`  
**Previous Published Baseline:** `5ccf169` (PERF-02)  
**Draft Pull Request:** https://github.com/tkacha467/EduNavika/pull/3  
**Verdict:** **SECURITY HARDENING & CI TRIGGER FIXES VERIFIED — PILLOW CVE & CURRICULUM HANDOFF REMAIN OPEN BLOCKERS**

---

## 1. Confirmed Findings & Implemented Remediations

1. **Missing HTTP Security Headers & Auth Cache-Control (`backend/app/main.py` — Medium):**
   - *Finding:* FastAPI responses did not emit `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, or `Cache-Control: no-store` on `/api/v1/auth/*` endpoints.
   - *Remediation:* Added `add_security_headers` HTTP middleware in `backend/app/main.py` setting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(), microphone=(), camera=()`, and `Cache-Control: no-store` for `/api/v1/auth*`.
   - *Verification:* `test_sec01_security_headers_and_authz.py` passed.
2. **GitHub Actions CI Missing on Feature-Branch PRs (`.github/workflows/ci.yml` — Medium):**
   - *Finding:* `on.pull_request.branches` only matched `[master, main]`, causing PR #2 (targeting `feat/pr05-macos-integration`) and Draft PR #3 (targeting `feat/knowledge-intelligence-validation`) to have zero automated CI runs (`statusCheckRollup: []`).
   - *Remediation:* Updated `.github/workflows/ci.yml` `on.pull_request.branches` to `[master, main, 'feat/*']` without weakening any security, migration, lint, or E2E gate.

---

## 2. Authorization, Input Safety & Runtime Posture Matrix

| Control Area | Verified Evidence | Status |
|---|---|---|
| **Auth, JWT, Refresh Rotation & CSRF** | `HttpOnly` + `SameSite=lax` refresh cookie (`/api/v1/auth`), double-submit `X-CSRF-Token` validation, `token_version` JWT revocation (`test_phase_d_pyjwt_security.py`, `test_phase_b1_security_remediation.py`) | **Verified** |
| **Cross-Student IDOR Enforcement** | Student 1 blocked (`403`) from reading Student 2's `/api/v1/adaptive/revision-plan/{id}` & `/api/v1/adaptive/progress/{id}` (`test_sec01_security_headers_and_authz.py`) | **Verified** |
| **Cross-Role RBAC Enforcement** | Student blocked (`403`) from `/api/v1/academic-review/queue` and `/api/v1/teacher/my-cohorts`; unauthenticated reviewer access blocked (`403` in `browser_e2e_suite.py`) | **Verified** |
| **CBT Integrity & Scoring** | Server-authoritative `+4/-1` scoring, late-save `409`, session recovery (`browser_e2e_suite.py`, `test_sprint3_batch1_cbt_reliability.py`, `test_ed_exam_01_cbt_and_policies.py`) | **Verified** |
| **SQL Injection & Prompt Injection** | Zero raw SQL string interpolation in `backend/app/api/` & `services/`; `sanitize_untrusted_text()` applied in `learning_copilot_service.py` | **Verified** |
| **XSS & Client Cache Hygiene** | `escapeHtml()` across UI & Copilot; per-`user.id` `localStorage` isolation (`FUNC-01`); logout clears session, search, and dashboard caches (`OFFLINE-01`) | **Verified** |

---

## 3. Dependency & Vulnerability Audit

- **Frontend (`npm --prefix frontend audit --omit=dev`):** `found 0 vulnerabilities`.
- **Python (`.venv/bin/pip-audit -r requirements.txt`):**
  - `pillow 13.0.0` — `CVE-2026-137940` — **Fix Versions: none** (unsuppressed).
  - *Dependency Provenance:* Pulled in transitively only by offline OCR ingestion packages (`rapidocr-onnxruntime`, `rapid_latex_ocr>=0.0.9`). Online FastAPI runtime endpoints do **not** import `PIL`, `rapidocr_onnxruntime`, or `rapid_latex_ocr`.
  - *Mitigation Path:* Kept `requirements.txt` intact to preserve Isha's ingestion environment; once coordinated with Isha or upstream releases `pillow > 13.0.0`, either upgrade `pillow` or isolate OCR packages into `requirements-ocr.txt`.

---

## 4. Regression, E2E & Protected DB Verification
- **Backend Security, CBT, Copilot & Authz Suites (`pytest`):** **36 passed, 1 skipped, 0 failed** (`30.41 s`, covering `test_sec01_security_headers_and_authz.py`, `test_phase_b1_security_remediation.py`, `test_phase_d_pyjwt_security.py`, `test_phase_1_1_student_api_authorization.py`, `test_sprint3_batch1_cbt_reliability.py`, `test_ed_exam_01_cbt_and_policies.py`, `test_sprint6e_local_ai_copilot.py`, `test_ki09_acceptance_and_security.py`).
- **Frontend:** `tsc --noEmit` (`0` errors), `vitest run` (**32 files, 144 passed, 0 failed**), `vite build` (`737 ms`).
- **Full-Stack E2E (`backend/tests/browser_e2e_suite.py`):** **`E2E_BROWSER_SUITE_PASSED`**.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 5. Unresolved Release Blockers
1. `pillow==13.0.0` (`CVE-2026-137940`) — unsuppressed dependency audit failure.
2. Canonical Class 11–12 curriculum & PYQ database handoff from Isha (`INT-01`).
