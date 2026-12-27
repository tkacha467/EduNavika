# EduNavika — NL-03: Controlled Runtime Curriculum Restoration & Data Integrity Verification Report

**Date:** 2026-12-24  
**Repository:** `D:\EduNavika` (`feat/longitudinal-assessment-engine` @ `6d7915d`)  
**Runtime Database:** `D:\EduNavika\data\edunavika_runtime.db`  
**Protected Historical Database:** `D:\EduNavika\edunavika.db` (`SHA-256: aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`)

---

## 1. Required Final Verdicts

| Verdict | Status | Evidence |
|---|---|---|
| `PREFLIGHT_READINESS` | **PASS** | `stop_edunavika.bat` stopped ports `8001`/`3000`; `edunavika.db` and `data/edunavika_runtime.db` verified distinct; Alembic `n0c1d2e3f4a5`; `53` tables; `HIST_SHA256` matched. |
| `CURRICULUM_PROVENANCE` | **PASS** | `canonical_curriculum_manifest.json` (`SHA-256: 8f5ef2d158f3b86d7d1de88adfdf3a440b032a59283bee43bcd18f4c2194df8b`) + `canonical_curriculum_audit.json`: `106` chapters (`VERIFIED_PRIMARY_SOURCE`), `626` topics (`2` `NEEDS_HUMAN_REVIEW` quarantined), `0` duplicate keys. |
| `BACKUP_VALIDATION` | **PASS** | Fresh `backups/edunavika_runtime_pre_nl03_20261224.db` (`1,388,544` bytes, `SHA-256: 7f672933d50676a7fad8587d77fd2503fe6bc6f231546f3901ee3ee22208e24e`, `integrity=ok`, `fk=[]`). |
| `ROLLBACK_READINESS` | **PASS** | Rehearsal in `%TEMP%\nl03_rollback_rehearsal.db` reproduced exact pre-restoration `users_hash` (`25d880...`), `sp_hash` (`93026a...`), and `0` chapters / `0` topics. |
| `DISPOSABLE_RESTORATION` | **PASS** | Rehearsal in `%TEMP%\nl03_disposable_rehearsal.db`: `dry_run=True` (`+106` ch, `+624` top), `dry_run=False` (`+106` ch, `+624` top), idempotency run (`0` ch, `0` top), `integrity=ok`, `fk=[]`. |
| `LIVE_CURRICULUM_RESTORATION` | **PASS** | `seed_canonical_curriculum(..., dry_run=False, conflict_policy='ABORT', include_unreviewed=False)` on `data/edunavika_runtime.db`: `+106` chapters (`56` Std 11, `50` Std 12), `+624` topics (`337` Std 11, `287` Std 12), `0` conflicts, `2` quarantined excluded. |
| `DATABASE_INTEGRITY` | **PASS** | `PRAGMA integrity_check=ok`, `PRAGMA foreign_key_check=[]`, `0` orphaned chapters/topics, `0` quarantined topics, `users_hash` & `sp_hash` unchanged, `0` MCQs, `0` `learning_contents`. |
| `HISTORICAL_DATABASE_PROTECTION` | **PASS** | `D:\EduNavika\edunavika.db` `SHA-256` before and after: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` (exact match). |
| `CURRICULUM_FUNCTIONALITY` | **PASS** | `/standards` (`[11, 12]`), `/hierarchy?grade=11` (`4` subj, `56` ch), `/hierarchy?grade=12` (`4` subj, `50` ch), `/catalog` (`2` stds), `/workspace` (`200`), and `#/student/learning` UI all verified. |
| `ADAPTIVE_PRACTICE_FUNCTIONALITY` | **PARTIAL** | `/adaptive/next-practice` (`200`, `Electric Charges and Fields - Topic 1`) and `/adaptive/practice` (`200`, `0` questions) respond cleanly; no eligible Std 11–12 MCQs exist yet (note: UI empty-state text still mentions `"Standard 10"`). |
| `QUESTION_BANK_READINESS` | **PARTIAL** | `0` MCQs/PYQs ingested in runtime DB (restricted in NL-03); `187` NEET 2021 eligible questions remain in `data/processed/neet_2021_quality_audit.json`. |
| `FRONTEND_REGRESSION_STATUS` | **PASS** | `npm run typecheck` (`0` errors), `npm test` (`82/82` passed), `npm run build` (`50` modules, `658 ms`), browser `0` console errors / `0` 404s. |
| `BACKEND_REGRESSION_STATUS` | **PARTIAL** | PR-03 scope/isolation suite (`test_pr03a`, `test_pr03b2a`, `test_pr03b2d`): **`8/8` passed**; baseline `14` failures in older Std 10-era suites and FAISS/OCR Windows Application Control blocks remain. |
| `ORIGINAL_MACHINE_PARITY` | **PARTIAL** | Curriculum hierarchy restored (`106` ch / `624` top), but `data/ce3b_staging.db` (`1,715` passages), ingested PYQs/MCQs, and unblocked `faiss-cpu` / `rapid_latex_ocr` remain pending. |
| **`NL03_ACCEPTANCE_STATUS`** | **`PASS`** | All NL-03 preflight, backup, rollback, disposable rehearsal, live curriculum restoration, integrity, and historical DB protection criteria passed. |

---

## 2. Manifest vs. Historical Count Discrepancy Investigation
- **Historical Staging (`ce3b_staging.db`):** `99` chapters, `464` topics (`PR03B1_CURRICULUM_TEXTBOOK_ALIGNMENT.md`).
- **Canonical Manifest (`canonical_curriculum_manifest.json` + `canonical_curriculum_audit.json`):** `106` chapters (`VERIFIED_PRIMARY_SOURCE`), `626` topics (`613` `VERIFIED_PRIMARY_SOURCE`, `9` `PARTIAL_MAPPING`, `2` `VERIFIED_TEXTBOOK_ONLY`, `2` `NEEDS_HUMAN_REVIEW`).
- **Cause:** `canonical_curriculum_manifest.json` (`2026-10-25`) is the complete Milestone 4 / Phase E.2 rationalized NCERT + JEE/NEET curriculum specification, whereas `99` chapters / `464` topics were the subset present in the earlier `ce3b_staging.db` textbook extraction snapshot.
- **Quarantined Records Excluded (`include_unreviewed=False`):**
  1. `STD11-BIO-CH05-T07` (`BIO11` Ch. 5: `"Description of Flowering Plant and Families"`, `NEEDS_HUMAN_REVIEW`)
  2. `STD11-BIO-CH07-T03` (`BIO11` Ch. 7: `"Morphology and Anatomy of Cockroach / Frog"`, `NEEDS_HUMAN_REVIEW`)
