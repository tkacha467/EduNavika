# Sprint 8R — Final Verification & Release Checkpoint Preparation

**Date:** 2026-12-18  
**Branch:** `feat/longitudinal-assessment-engine`  
**Previous Committed Baseline:** `a6dfa5f` (Sprint 7)  
**Alembic Single Head:** `l8a9b0c1d2e3` (`50` ORM tables)

## 1. Regression & Quality Gate Results
- **Full Backend Pytest (`output/sprint8_final_regression.xml` / `.log`):** **`750 passed, 0 failed, 5 skipped, 85 warnings in 1074.07s (EXIT_CODE=0)`**.
  - Prior run (`output/sprint8_release_regression.log`, `742 passed, 8 failed, 5 skipped in 962.10s`) exposed 2 outdated Alembic head assertions (`test_phase_c1r_schema_parity_and_workflows.py`) and 6 legacy Phase E3/E5 `STRICT_RESEARCH` test fixtures lacking `ResearchApprovalRecord`/`ResearchPseudonym` after Sprint 8F enforced `verify_research_authorization()` unconditionally. All 4 affected test files were updated without weakening any production security/authorization gate and passed `14/14` before the clean `750/750` full run.
- **Frontend Validation:**
  - `npm --prefix frontend run typecheck`: `0` errors (`EXIT_CODE=0`).
  - `npm --prefix frontend test -- --run`: **`12` test files passed, `76` tests passed** (`3.69s`, `EXIT_CODE=0`).
  - `npm --prefix frontend run build`: **`PASS`** (`1.25s`, `EXIT_CODE=0`).
- **Ruff Checks:**
  - Critical Ruff (`--select E9,F63,F7,F82` across `backend/app`): `All checks passed!`.
  - Full Ruff across all Sprint 8 Python files: `All checks passed!`. *(Full `backend/app` without `--select` still reports 290 pre-existing `B904`/`F401` items in older untouched modules.)*

## 2. Integrated Browser Verification (Playwright, Isolated Disposable DBs)
- **`backend/tests/browser_e2e_sprint8d_research.py`:** `SPRINT 8D PLAYWRIGHT RESEARCH & REVIEWER E2E: PASS` (`15s`). Covers academic reviewer login on `#/teacher/review`, formal-research MCQ approval, and student login + `LEARNING_PRACTICE` cycle creation & R1 start. *(Partial browser coverage; full R1–R5 delayed-window lifecycle is validated in `test_sprint8d_orchestration.py` and `test_sprint8f_pilot_readiness.py`.)*
- **`backend/tests/browser_e2e_sprint7f_integrated.py`:** `SPRINT 7F INTEGRATED PLAYWRIGHT E2E: PASS` (`20s`). Covers teacher dashboard, cohort analytics, intervention assignment, and student completion workflows.

## 3. Database & Research Integrity Verification
- **Protected Historical Asset (`edunavika.db`):** Unchanged at `b2c3d4e5f6a7`, `SHA-256: 993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.
- **Runtime Database (`data/edunavika_runtime.db`):** Upgraded to `l8a9b0c1d2e3` (`PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = 0`, `research_approval_records = 0`).
- **Research Safeguards Verified:** `SYNTHETIC_TEST_FIXTURE` blocked by `ScientificTrainingGate`; `ResearchApprovalRecord` requires active `ADMIN`/`REVIEWER` verifier and `valid_from < valid_until`; `STRICT_RESEARCH` enforces consent/assent/expiry/approval unconditionally; `0` real participants, `0` fabricated approvals/observations; EPV $\ge 10$ documented as a preliminary heuristic rather than proof of statistical power; dataset manifests (`reproducibility_sha256`) and student-grouped temporal splits remain deterministic.

## 4. Intended Sprint 8 Commit Scope vs. Excluded Working-Tree Files
- **Intended Sprint 8 Source, Migrations, Tests & Docs:**
  - `backend/app/api/v1/endpoints/academic_review.py`
  - `backend/app/domain/prediction/longitudinal_contracts.py`
  - `backend/app/domain/prediction/longitudinal_pipeline.py`
  - `backend/app/models/__init__.py`, `backend/app/models/longitudinal_models.py`
  - `backend/app/services/academic_review_service.py`, `longitudinal_service.py`, `question_quality_service.py`, `research_pilot_readiness_service.py`
  - `backend/alembic/versions/k7f8a9b0c1d2_sprint8c_research_authorization_fields.py`, `l8a9b0c1d2e3_sprint8e_research_approval_records.py`
  - `frontend/src/features/teacher/AcademicContentReviewPanel.ts`, `frontend/src/routes/router.ts`
  - `backend/tests/test_sprint8b_qbank_quality.py`, `test_sprint8c_research_protocol.py`, `test_sprint8d_orchestration.py`, `test_sprint8e_dataset_quality_and_leakage.py`, `test_sprint8f_pilot_readiness.py`, `browser_e2e_sprint8d_research.py`
  - `backend/tests/test_phase_1_2_migration_integrity.py`, `test_phase_c1r_schema_parity_and_workflows.py`, `test_phase_e3_batch2_selection.py`, `test_phase_e3_batch3_telemetry.py`, `test_phase_e5_quality_and_pilot_readiness.py`, `test_phase_f_longitudinal_dataset.py`
  - `docs/PROJECT_STATUS.md`, `docs/ROADMAP.md`, `docs/architecture.md`, `docs/SPRINT8_RESEARCH_READINESS.md`, `docs/SPRINT8_RESEARCH_PROTOCOL.md`, `docs/SPRINT8_DATASET_QUALITY.md`, `docs/SPRINT8_PILOT_READINESS.md`, `docs/SPRINT8_FINAL_VERIFICATION.md`
- **Excluded Unrelated / Generated Working-Tree Files:**
  - Pre-existing Sprint 4 test edits (`backend/tests/browser_e2e_sprint4_workflows.py`, `frontend/src/tests/sprint4HubAndMistakes.test.ts`), `data/processed/reports/*` (corpus manifests, audits, E2E screenshots), databases, backups, and `output/`.
