# EduNavika — NL-02: Curriculum Restoration, Data Synchronization & Functional Parity Report

**Date:** 2026-12-24  
**Workspace:** `D:\EduNavika`  
**Branch & Commit:** `feat/longitudinal-assessment-engine` @ `6d7915d`  

---

## 1. Readiness Verdicts

| Verdict | Status | Evidence |
|---|---|---|
| `CURRICULUM_RESTORATION_READINESS` | **PASS** | Disposable restoration from `data/manifests/canonical_curriculum_manifest.json` via `seed_canonical_curriculum()` succeeded (`106` chapters, `624` topics, `2` unreviewed quarantined, `0` conflicts, `integrity_check=ok`, `foreign_key_check=[]`). |
| `QUESTION_BANK_READINESS` | **PARTIAL** | `CANONICAL_CURRICULUM_BANK` (`45` topics, `188` items) has `0` matches to Std 11–12 (retired Std 10). `data/processed/neet_2021_quality_audit.json` has `187` `ELIGIBLE_FOR_SCORING` / `VERIFIED_TEXT_COMPLETE` questions (`13` quarantined), not yet ingested into runtime DB. |
| `DATASET_PARITY` | **PARTIAL** | `GSEB-Dataset/` (`STD-11`: `31` files, `STD-12`: `32` files) and `data/manifests/` are present, but `data/ce3b_staging.db` (`1,715` staged passages, `2,803` pages, `598` regions) is missing on this laptop and must be transferred or re-ingested. |
| `RETRIEVAL_PARITY` | **PARTIAL** | `rank_bm25`, `pymupdf`, `pypdfium2`, `rapidocr_onnxruntime` work; `faiss-cpu` (`_swigfaiss.pyd`) and `rapid_latex_ocr` DLLs are blocked by Windows Application Control; `sentence_transformers` is not installed. |
| `AI_PARITY` | **PASS** | `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` (`491,400,032` bytes) + `llama_cpp 0.3.36` verified with live CPU inference; Ollama offline with deterministic grounded fallback. |
| `APPLICATION_FUNCTIONALITY` | **PARTIAL** | On disposable restored DB: `/health`, `/standards` (`[11, 12]`), `/hierarchy?grade=11` (`4` subj, `56` ch), `/hierarchy?grade=12` (`4` subj, `50` ch), `/catalog`, `/workspace`, `/adaptive/next-practice` (`200`), and `/pyq-catalogue` (`200`) all respond; `0` chapters/topics/MCQs in live `data/edunavika_runtime.db` pending approval. |
| `LIVE_RESTORATION_APPROVAL_STATUS` | **AWAITING_APPROVAL** | Disposable restoration validated; live `data/edunavika_runtime.db` was backed up to `backups/edunavika_runtime_pre_nl02.db` and **not** modified pending your explicit approval. |
| `ORIGINAL_MACHINE_PARITY` | **PARTIAL** | Missing `data/ce3b_staging.db` (`1,715` passages), missing ingested PYQs/MCQs in runtime DB, and Windows Application Control blocking `faiss-cpu` and `rapid_latex_ocr`. |

---

## 2. Disposable Restoration Results (`backups/nl02_disposable_restoration.db`)
- **Before (Runtime DB `data/edunavika_runtime.db`):** `2` Standards (`11`, `12`), `8` Subjects, `0` Chapters, `0` Topics, `0` MCQs.
- **After Disposable Seed (`seed_canonical_curriculum`, `include_unreviewed=False`):**
  - **Standard 11:** `4` Subjects, `56` Chapters, `337` Topics (`2` unreviewed quarantined)
  - **Standard 12:** `4` Subjects, `50` Chapters, `287` Topics
  - **Total:** `106` Chapters, `624` Topics (`0` conflicts, `0` errors)
- **Idempotency:** Re-run created `0` chapters, `0` topics (`106` existing chapters, `624` existing topics).
- **Integrity:** `PRAGMA integrity_check` = `ok`, `PRAGMA foreign_key_check` = `[]`.

---

## 3. Live Restoration Plan (Awaiting Explicit Approval)
1. **Pre-check & Backup:** Confirm `data/edunavika_runtime.db` backup at `backups/edunavika_runtime_pre_nl02.db` (`1,388,544` bytes).
2. **Execute Canonical Hierarchy Seed:**
   ```powershell
   .\.venv\Scripts\python.exe -c "from sqlalchemy import create_engine; from sqlalchemy.orm import sessionmaker; from backend.app.services.curriculum_seeder import seed_canonical_curriculum; from pathlib import Path; e=create_engine('sqlite:///./data/edunavika_runtime.db', future=True); S=sessionmaker(bind=e, autocommit=False, autoflush=False); db=S(); r=seed_canonical_curriculum(db, manifest_path=Path('data/manifests/canonical_curriculum_manifest.json'), dry_run=False, conflict_policy='ABORT', include_unreviewed=False); print(r); db.close(); e.dispose()"
   ```
3. **Expected Delta:** `+106` Chapters, `+624` Topics (`2` unreviewed quarantined), `0` deletions, `0` unverified passages promoted.
4. **Rollback Procedure:** Stop backend/frontend and restore `backups/edunavika_runtime_pre_nl02.db` to `data/edunavika_runtime.db` via `sqlite3.backup()`.

---

## 4. Historical Database Confirmation
- `D:\EduNavika\edunavika.db` `SHA-256` before and after: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` (**Untouched**).
