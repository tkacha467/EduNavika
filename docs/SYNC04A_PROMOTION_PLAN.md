# EduNavika — SYNC-04A Controlled Git Promotion Plan

> **DO NOT run `git add -A`.** No commits or pushes have been executed.

## 1. Files Intended for Commit (Explicit Staging Groups)

### Commit 1 — Core Three-Way Reconciliation & Security Hardening
- `.env.example`
- `backend/app/core/config.py`
- `backend/app/api/v1/endpoints/auth.py`
- `backend/app/services/authentication_service.py`
- `frontend/src/routes/router.ts`
- `frontend/src/services/api.ts`
- `frontend/src/services/authService.ts`
- `run_edunavika.bat`
- `backend/scripts/ensure_dev_env.py`
- `backend/scripts/init_dev_db.py`

### Commit 2 — Curriculum Intelligence, Retrieval & Shared Exam Asset Contract
- `backend/app/ingestion/content_eligibility.py`
- `backend/app/ingestion/exam_asset_registry.py`
- `backend/app/ingestion/glyph_recovery.py`
- `backend/app/ingestion/provenance_backfill.py`
- `backend/app/ingestion/pyq_reconstruction.py`
- `backend/app/ingestion/section_role_classifier.py`
- `backend/app/ingestion/textbook_corpus_migration.py`
- `backend/app/domain/question_eligibility.py`
- `backend/app/domain/syllabus_mapping.py`
- `backend/app/retrieval/{dense,hybrid,service}.py`
- `backend/app/retrieval/lexical/bm25.py`
- `backend/app/services/textbook_rag_service.py`
- `backend/app/services/exam_asset_registry.py`
- `backend/scripts/stage1718_integrate_gseb_curriculum.py`

### Commit 3 — Persistent Syllabus Schema & Alembic Migration
- `backend/app/models/syllabus_models.py`
- `backend/app/models/__init__.py`
- `backend/alembic/versions/p1q2r3s4t5u6_sync03_persistent_syllabus_schema.py`

### Commit 4 — Regression Tests & Test Isolation Fix
- `backend/tests/conftest.py`
- `backend/tests/test_sync04a_no_stray_db.py`
- `backend/tests/test_sync03_exam_asset_contract.py`
- `backend/tests/test_p0_1_dev_entry_flow.py`
- `backend/tests/test_p0_auth_audit_regression.py`
- `backend/tests/test_p1_auth_security_hardening.py`
- `backend/tests/test_stage1_7_*.py`
- `backend/tests/test_ed_exam_01_cbt_and_policies.py`
- `backend/tests/test_pr05_8_portability_and_retrieval.py`
- `backend/tests/test_pr05_9_unified_exam_intelligence.py`
- `frontend/src/tests/sync03AuthSecurity.test.ts`

### Commit 5 — Integration Governance Reports & Updated Living Docs
- `docs/SYNC02R4_*`, `docs/SYNC03_*`, `docs/SYNC04_*`, `docs/SYNC04A_*`
- `docs/PROJECT_STATUS.md`, `docs/ROADMAP.md`
- Preserved historical reports in `docs/` & `docs/handoff/` (owner to confirm whether PNG/eval artifacts in `data/processed/` belong in Git or LFS/archive).

## 2. Explicit Exclusions (MUST NOT BE COMMITTED)

- `.env` (private credentials)
- `.venv/`, `frontend/node_modules/`, `frontend/dist/`
- Any `*.db`, `*.db-wal`, `*.db-shm`, `*.sqlite*`
- `artifacts/sync04_validation/`, `artifacts/sync04a_validation/` (temp screenshots/logs unless owner wants them archived)
- Model weights, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`

## 3. Rollback Procedure

If needed prior to merge, `git checkout -- .` in `D:\EduNavika_Integration` or restore from verified external checkpoints:
- `D:\EduNavika_Sync_Backups\20261231_140713` (original 287-file backup)
- `D:\EduNavika_Sync_Backups\sync03_checkpoint_20261231`
- `D:\EduNavika_Sync_Backups\sync04_checkpoint_20261231`
