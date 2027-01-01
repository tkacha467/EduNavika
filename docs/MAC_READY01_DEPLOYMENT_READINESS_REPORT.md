# EduNavika — MAC-READY-01 Deployment Readiness Report

**Date:** 2027-01-01  
**Branch:** `feat/macos-deployment-readiness`  
**Worktree:** `/Volumes/D-Drive/Developer/EduNavika-mac-ready`  
**Baseline:** `7cbf707` (`feat/edunavika-ui-integration`, `FREEZE-01`)  
**Verdict:** **`MACOS DEPLOYMENT READY WITH LIMITATIONS`** *(Independent macOS runtime, preflight, and handoff tooling verified; `INT-03` unified branch publication and curriculum DB handoff remain pending.)*

---

## 1. Implementation Summary

Created in an isolated Git worktree branched from `7cbf707`:

1. **`scripts/macos_preflight.py`** — Non-destructive macOS environment preflight utility:
   - Inspects Apple Silicon (`Darwin arm64`), macOS version, CPU cores, unified memory, Python `3.11.18`, SQLite `3.55.0`, Node.js `v20.20.2`, and npm.
   - Separates online runtime module checks (`requirements-runtime.txt`) from offline OCR modules (`requirements-ocr.txt` / Pillow).
   - Probes EduNavika ports (`8001`, `3001`) and shared host services (`PostgreSQL 5432`, `Valkey 6379`, `Ollama 11434` `/api/tags`) read-only without affecting Vajra AI or stopping shared services.
   - Masks credentials in `DATABASE_URL`, checks protected database presence, local GGUF model validity, Hugging Face cache status, and dataset/manifest paths.
2. **`scripts/verify_curriculum_handoff_db.py`** — Read-only curriculum database handoff verifier:
   - Opens SQLite via `?mode=ro` URI, computes SHA-256, checks for non-empty `-wal` sidecars without deleting or modifying WAL/SHM files, and validates `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, `alembic_version`, and core table row counts.
3. **`docs/MACOS_DEPLOYMENT_AND_OPERATIONS.md`** — Documented macOS startup, shutdown, dependency profile split, preflight, DB handoff verification, troubleshooting, and rollback procedures.
4. **`backend/tests/test_mac_ready01_tools.py`** — Focused regression tests covering credential masking, port conflict detection, valid DB handoff verification, and SHA-256/revision/FK/WAL error detection.

---

## 2. Verification & Test Evidence

- **Isolated `requirements-runtime.txt` Environment (`/tmp/edunavika_mac_ready_runtime`):**
  - `pip check`: `No broken requirements found.`
  - `pip show pillow`: `PILLOW_ABSENT_CONFIRMED`
  - `scripts/macos_preflight.py --profile runtime --strict`: `Ready: True` (`Darwin arm64`, `Python 3.11.18`, `SQLite 3.55.0`, `Node v20.20.2`, `PG=True Valkey=True Ollama=True`).
- **Disposable Alembic & Launcher Smoke Test:**
  - `alembic -c backend/alembic.ini upgrade head` on disposable SQLite DB: upgraded cleanly to `n0c1d2e3f4a5`.
  - `scripts/verify_curriculum_handoff_db.py --expected-revision n0c1d2e3f4a5`: `Integrity OK: True | FK violations: 0 | Passed: True`.
  - `./run_edunavika.command --no-wait --no-browser` on isolated ports `18001` / `13001`:
    - Backend `http://127.0.0.1:18001/health` → `{"status":"healthy","service":"EduNavika API","version":"1.0.0"}`
    - Frontend `http://127.0.0.1:13001/` → `HTTP/1.1 200 OK`
  - `./stop_edunavika.command`: cleanly stopped both tracked PIDs.
- **Focused Pytest & Ruff (post-edit):**
  - `pytest backend/tests/test_mac_ready01_tools.py backend/tests/test_sec01_security_headers_and_authz.py -v` in isolated runtime venv: **`6 passed, 0 failed`** (`2.12s`).
  - `ruff check scripts/macos_preflight.py scripts/verify_curriculum_handoff_db.py backend/tests/test_mac_ready01_tools.py`: **`All checks passed!`**.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`

---

## 3. Compatibility Limitations & Unified Integration Prerequisites

- **Unified Branch Status:** `origin/integration/isha-tushar-sync` remains at `fd85fc2` (`SYNC-02R.4`–`SYNC-05`); `INT-03` publication containing `7cbf707` and `p1q2r3s4t5u6` is still pending.
- **Dense Embeddings:** `sentence_transformers`, `torch`, and cached `all-MiniLM-L6-v2` weights are absent on macOS; BM25 lexical fallback (`rank_bm25`) applies until model transfer/export is approved.
- **Offline OCR Vulnerability:** `requirements-ocr.txt` (`pillow==13.0.0`, `CVE-2026-137940`) remains isolated from `requirements-runtime.txt`.
- **Handoff Prerequisites:** Out-of-band WAL-checkpointed curriculum DB snapshot + SHA-256 manifest, live isolated PostgreSQL migration rehearsal (`p1q2r3s4t5u6`), and `INT-03` GitHub publication.
