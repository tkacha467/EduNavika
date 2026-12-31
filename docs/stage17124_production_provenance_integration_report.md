# EduNavika — Stage 1.7.12.4: Production Provenance Integration & Scoped Retrieval

**Date:** 2026-12-30 | **Final Verdict:** **`READY FOR CONTROLLED MIGRATION REHEARSAL`**

## 1. Files Created & Modified
- **Created:** `backend/app/ingestion/provenance_backfill.py` — reusable, dry-run-by-default (`apply=False`) provenance backfill utility with hard refusal on all 3 protected DB paths, explicit `BEGIN IMMEDIATE` + `ROLLBACK`, conflict protection, malformed-JSON safety, and `setdefault` idempotency.
- **Modified:** `backend/app/services/textbook_rag_service.py` — added authoritative `textbook_id` & `volume_part` fields to `TextbookChunk`, `to_citation()`, `chunk_textbook_passage()`, `from_learning_contents()`, and pre-index scope filtering in `retrieve()`.
- **Created:** `backend/tests/test_stage1_7_12_4_provenance_scoping.py` (4 focused tests).

## 2. Verification Results
- **Full regression suite:** **`45 passed, 4 warnings in 15.50s`** (`0` failures, `0` skipped).
- **Ruff (`provenance_backfill.py`, `textbook_rag_service.py`, `test_stage1_7_12_4_provenance_scoping.py`):** **`All checks passed!`**.
- **Real disposable-clone idempotency (`stage17123_clone.db`):**
  - Run 1: `total_rows=2187, updated=0, conflicts=0, unresolved=0, ALREADY_POPULATED=2187`
  - Run 2: `total_rows=2187, updated=0, conflicts=0, unresolved=0, ALREADY_POPULATED=2187`

## 3. Protected Database Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
