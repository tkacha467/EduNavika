# EduNavika — INT-01 Dependency Compatibility Report

- **FREEZE-01 dependency split:** `requirements-runtime.txt` (online runtime, excludes OCR packages & `pillow==13.0.0`), `requirements-ocr.txt` (offline OCR, isolated with `CVE-2026-137940` warning), and `requirements.txt` preserved for compatibility.
- **Backend test interpreter used:** `D:\EduNavika_Integration\.venv\Scripts\python.exe` (`55` core packages, `pip check` clean; optional OCR/FAISS/research deps not installed).
- **Frontend dependencies (`D:\EduNavika_INT01\frontend`):** Installed cleanly via `npm ci` (`54` packages, exit `0`, `0` lockfile edits). Dev-only `vitest` 2.x advisories (`6`: `3` moderate, `3` critical) remain tracked for a separate major upgrade PR; production npm vulnerabilities: **`0`**.
