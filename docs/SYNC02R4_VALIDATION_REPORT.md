# EduNavika — SYNC-02R.4 Validation Report

## 1. Static Checks

| Check | Command / Scope | Exit Code | Result |
|---|---|---:|---|
| Conflict markers | Regex scan across `D:\EduNavika_Integration` source/config/json/bat files | `0` | **0 conflict markers found** |
| Python syntax (`py_compile`) | `backend/app`, `backend/scripts`, `backend/tests` (`460` `.py` files) | `0` | **460 compiled, 0 errors** |
| Alembic head check | `ScriptDirectory.from_config(backend/alembic.ini).get_heads()` | `0` | Single linear head `n0c1d2e3f4a5` (`24` revisions) |
| SQLAlchemy metadata check | `Base.metadata.tables` with & without `syllabus_models` | `0` | `52` default / `55` with `syllabus_models` imported |

## 2. Backend Pytest Suites (Isolated Temp SQLite DBs)

Interpreter: `D:\EduNavika\.venv\Scripts\python.exe` (read-only, `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`, `ENV=testing`).

### Suite A — 16 Integrated Isha Regression Suites
`test_p0_1_dev_entry_flow.py`, `test_p0_auth_audit_regression.py`, `test_p1_auth_security_hardening.py`, `test_stage1_7_6_section_role_eligibility.py`, `test_stage1_7_7_retrieval_leakage.py`, `test_stage1_7_8_production_enforcement.py`, `test_stage1_7_9_metadata_hydration.py`, `test_stage1_7_12_4_provenance_scoping.py`, `test_stage1_7_12_8_unified_migration.py`, `test_stage1_7_20_exam_asset_and_eligibility.py`, `test_stage1_7_21_syllabus_mapping.py`, `test_stage1_7_21a_persistent_syllabus.py`, `test_stage1_7_22_pyq_reconstruction.py`, `test_stage1_7_23_math_norm_and_handoff.py`, `test_stage1_7_25_glyph_recovery.py`, `test_stage1_7_26_retrieval_eval.py`.

- **Exit code:** `1`
- **Summary:** **`76 passed, 1 failed, 5 warnings`** (`33.32s`)
- **Failure classification (Environment / Mutable Demo DB Assertion):**
  - `backend/tests/test_p0_1_dev_entry_flow.py::test_real_demo_db_clone_login_and_onboarding_ready`: hardcoded `D:/EduNavika/data/demo/edunavika_final_rc.db` and asserted `len(user_roles) == 4`, whereas the owner's demo DB currently has `5` active users (`['ADMIN', 'REVIEWER', 'STUDENT', 'STUDENT', 'TEACHER']`). **Not an integration code regression.**

### Suite B — 16 Incoming KI, Security, Platform, CBT, PR-05 & RAG Suites
`test_mac02_runtime_safety.py`, `test_database_isolation.py`, `test_db_migration_safeguards.py`, `test_csrf_session_binding.py`, `test_ki01_knowledge_intelligence_validation.py`, `test_ki04_governance_and_lineage.py`, `test_ki05_temporal_modeling.py`, `test_ki06_calibration_and_contracts.py`, `test_ki07_revision_optimization.py`, `test_ki08_api_and_e2e_integration.py`, `test_ki09_acceptance_and_security.py`, `test_adaptive_practice.py`, `test_ed_exam_01_cbt_and_policies.py`, `test_pr05_8_portability_and_retrieval.py`, `test_pr05_9_unified_exam_intelligence.py`, `test_ei2_textbook_rag.py`.

- **Exit code:** `1`
- **Summary:** **`97 passed, 4 failed, 2 skipped, 6 warnings`** (`46.26s`)
- **Failure classification (4/4 External-Corpus / Local-DB Blockers — Zero Code Regressions):**
  1. `test_ed_exam_01_cbt_and_policies.py::test_chapter_exam_cbt_lifecycle_scoring_and_idempotency` (`@pytest.mark.local_database`): missing `D:\EduNavika_Integration\data\demo\edunavika_release_candidate.db`.
  2. `test_pr05_8_portability_and_retrieval.py::test_pr05_8_canonical_manifest_portability_and_bundle` (`@pytest.mark.local_corpus`): missing `D:\EduNavika_Integration\data\curriculum\canonical_curriculum_manifest_v2.json`.
  3. `test_pr05_9_unified_exam_intelligence.py::test_pr05_9_portability_cli_executes_cleanly` (`@pytest.mark.local_corpus`): missing `D:\EduNavika_Integration\data\curriculum\canonical_curriculum_manifest_v2.json`.
  4. `test_pr05_9_unified_exam_intelligence.py::test_pr05_9_versioned_exam_asset_registry_separates_families_and_reconciles_disk` (`@pytest.mark.local_corpus`): `0 == 52` JEE Advanced PDFs in integration worktree (`GSEB-Dataset/...` absent).

### Combined Backend Summary
- **32 test suites executed:** **`173 passed, 2 skipped, 5 failed`** (`0` integration/code regressions).

## 3. Frontend Validation

| Check | Status | Reason |
|---|---|---|
| TypeScript (`tsc --noEmit`) | **BLOCKED (Environment)** | `D:\EduNavika_Integration\frontend\node_modules` absent; no dependency installs or copies permitted during SYNC-02R.4 |
| Vitest (`vitest run`) | **BLOCKED (Environment)** | Same as above |
| Vite production build (`vite build`) | **BLOCKED (Environment)** | Same as above |
| Static caller check (`authService.logout`) | **PASS** | Single caller found: `frontend/src/routes/router.ts:433` (`await authService.logout()`) |

## 4. Note on Warnings

Observed warnings are pre-existing FastAPI `@app.on_event` and Starlette `HTTP_422_UNPROCESSABLE_ENTITY` deprecation warnings.
