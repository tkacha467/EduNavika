# Changelog

All notable changes to **EduNavika** are documented in this file.

## [Unreleased] — Accelerated Product Development Sprint 4 (Mistake Notebook, Intelligence Hub, 14 Templates & 5 Simulations)
### Async Finalizer Hardening, Content Operations, Mistake Intelligence & Personalized Action Engine
- **Batch 1 (Foundation Integrity):** Wrapped `backend/app/main.py` startup and periodic expired-exam sweeps in `asyncio.to_thread(_run_finalizer_sweep, 50)` with structured error logging so sync SQLAlchemy I/O never blocks the async event loop; added `test_exact_deadline_grace_boundary` (`3 passed`).
- **Batch 2 (PYQ Corpus Audit):** Verified all `13` review-pending `NEET_2021_M4` items (`Q4, Q20, Q26, Q38, Q40, Q49, Q60, Q62, Q63, Q79, Q82, Q88, Q99`) are legitimately `RECONCILED_QUARANTINED` (`8` vector-option, `4` diagram-stem, `1` 3-vector-option); ran bounded extraction on local JEE Advanced `2023–2025` Paper 1 PDFs (kept `UNVERIFIED`, documented regex segmentation boundary).
- **Batch 3 (Reviewer Ops & 14 Templates):** Added `search`, `issue_type=QUARANTINED_REGIONS`, and pagination (`limit`/`offset`) to `/api/v1/academic-review/queue` and `AcademicContentReviewPanel.ts`; expanded `TEMPLATE_REGISTRY` from `8` → `14` SymPy-verified templates (`+Newton`, `+Gravitation`, `+Coulomb`, `+AP`, `+Trig`, `+Ideal Gas`).
- **Batches 4–5 (Mistake Notebook, Intelligence Hub & 2 New Simulations):** Added `GET /api/v1/exams/mistake-notebook`, `GET /api/v1/exams/recommended-actions`, `MistakeNotebook.ts` (`#/student/mistakes`), `renderIntelligenceHubCard()` in `studentDashboard()`, and `Projectile Motion` + `Ideal Gas Law` simulations in `ConceptLab.ts` (`5` total).
- **Validation:** `700 passed, 4 skipped, 0 failed` backend, `59/59` Vitest (`7` files), `tsc` `0` errors, `vite build` PASS, `ruff` PASS, `browser_e2e_sprint4_workflows.py` PASS.

## [Unreleased] — Accelerated Product Development Sprint 3 (CBT Reliability, Reviewer UI, Concept Lab & ML Foundation)
### Unattended Finalization, Content Delivery, Template Registry, Concept Lab & Baseline ML Infrastructure
- **Batch 1 (CBT Reliability):** Added atomic conditional status claim in `ChapterExamService.submit_exam` (preventing concurrent duplicate scoring/`LearningEvent`s) and unattended `finalize_expired_sessions_batch` wired into `backend/app/main.py` startup/background sweep (`test_sprint3_batch1_cbt_reliability.py`).
- **Batch 2 (PYQ Corpus & Reviewer UI):** Added `event_key` language-edition deduplication (`57` unique events across `71` records), processed `NEET_2021_M4` (`200` items -> `187` verified, `13` pending) into `data/edunavika_runtime.db`, added `GET /api/v1/exams/operational-status`, hardened `AcademicReviewService` (`409` stale version + `422` unresolved quarantine guard), fixed `/auth/login` role serialization for `REVIEWER`/`ADMIN`, and built `AcademicContentReviewPanel.ts` in `ReviewerView.ts`.
- **Batch 3 (Templates & Exposure-Aware Blueprints):** Added `TEMPLATE_REGISTRY` (`8` versioned Physics/Math/Chemistry/Biology templates), PYQ-linked `DRAFT` candidate generation, and `_compose_exposure_aware_selection` (chapter diversity + hidden progressive difficulty).
- **Batch 4 (Concept Lab & Simulations):** Added `GET /api/v1/exams/concept-lab/{topic_id}`, `ConceptLab.ts` (`#/student/concept-lab`) with `3` deterministic SVG/math simulations (Ohm's Law circuit, 1D Kinematics, Quadratic Explorer), and accessible list view in `ConceptPerformanceMap.ts`.
- **Batch 5 (Core ML Engineering Foundation):** Added `backend/app/domain/ml/training_pipeline.py` (`MedianStandardScaler`, `MajorityDummyClassifier`, `LogisticRegressionBaseline`, `DeterministicDecayBaseline`, `evaluate_binary_classifier`, SHA-256 JSON `ModelArtifactManifest` forcing `SYNTHETIC_SOFTWARE_FIXTURE` to `TEST_ONLY`, fail-closed `EmptyAuthorizedDatasetError`); `698 passed, 4 skipped, 0 failed` backend, `55/55` Vitest, `browser_e2e_sprint3_full_workflows.py` PASS.

## [Unreleased] — Accelerated Product Development Sprint 2 (PYQ Intelligence, Academic Review, Draft Q-Gen & Concept Performance Map)
### Granular PYQ Corpus, Reviewer Workflow, Concept Mapping, PYQ Workspace & Evidence Map
- **Batch 1 (Foundation Integrity):** Hardened `ChapterExamService` & `exams.py` with `finalize_if_expired` across `GET /results` and `GET /sessions`, `VALID_RESPONSE_STATUSES` validation, `Question.answer_verification_status == "VERIFIED"` guard, and regression test `test_snapshot_immutability_disconnect_deadline_and_no_leakage`.
- **Batches 2–3 (Granular PYQ Manifest & Processing Engine):** Extended `pyq_manifest_service.py` (`build_granular_pyq_manifest`, `71` records across 2015–2026: `1` complete verified, `45` local PDFs, `25` missing) and added `PYQProcessingEngine` (`backend/app/services/pyq_processing_engine.py`) with `SCQ`/`MCQ_MULTIPLE`/`NUMERICAL`/`MATCHING` support, `DROPPED`/`BONUS`/`REVISED_KEY` handling, and unverified item quarantine (`test_sprint2_batch2_batch3_pyq.py`).
- **Batch 4 (Academic Review & Idempotent Promotion):** Added `AcademicReviewService` (`backend/app/services/academic_review_service.py`) and `/api/v1/academic-review/*` (`backend/app/api/v1/endpoints/academic_review.py`) strictly enforcing `REVIEWER`/`ADMIN` authorization (`403` for `STUDENT`/`TEACHER`), purpose-specific eligibility, audit history, and idempotent promotion of human-approved `LearningContent` (`test_sprint2_batch4_academic_review.py`).
- **Batches 5–8 (Concept Intelligence, PYQ UI, Draft Q-Gen & Concept Performance Map):** Added `PYQConceptIntelligenceService` (`Std 11–12` only, normalized per-paper stats), `/api/v1/exams/pyq-papers*` & `/concept-performance-map`, `PyqWorkspace.ts`, `QuestionGenerationService` (deterministic SymPy templates creating `DRAFT` variants via `QuestionQualityValidator`), and `ConceptPerformanceMap.ts` (`51/51` Vitest, `browser_e2e_sprint2_pyq_and_concept_map.py` PASS, `694 passed, 4 skipped, 0 failed` backend).

## [Unreleased] — Accelerated Product Development Sprint 1 (Vertical Slice: Curriculum Activation, Chapter/Combined CBT & PYQ Manifest)
### Runtime Promotion, Unified Examination Engine, Frontend CBT Workspace & 2015–2026 PYQ Manifest
- Added `CurriculumPromotionService` (`backend/app/services/curriculum_promotion_service.py`) and `GET /api/v1/curriculum/catalog` (`backend/app/api/v1/endpoints/curriculum.py`) to idempotently promote Standard 11–12 curriculum structure (`8` subjects, `13` textbooks, `99` chapters, `464` topics/concepts) into `data/edunavika_runtime.db` while keeping `1,715` unverified `LearningContent` rows isolated and Standard 10 intact.
- Added `ChapterExamService` (`backend/app/services/chapter_exam_service.py`) and `/api/v1/exams/*` router (`backend/app/api/v1/endpoints/exams.py`) supporting `SINGLE_CHAPTER`, `COMBINED_CHAPTERS`, and `FULL_SUBJECT` timed CBT sessions with unseen-first question freshness, explicit `422` capacity diagnostics, server-authoritative UTC deadlines, idempotent scoring, ordinary `LearningEvent` telemetry, and chapter/concept observed performance (`INSUFFICIENT_EVIDENCE` / `NEEDS_PRACTICE` / `ADEQUATE_OBSERVED_PERFORMANCE`).
- Added Pure DOM `ExamWorkspace` (`frontend/src/features/student/ExamWorkspace.ts`) and `chapterExamService` (`frontend/src/services/chapterExamService.ts`) wired to `student/exams`, with server-synced countdown, Question Palette, explicit save indicator, reload recovery, results & mistake review (`49/49` Vitest passing, `tsc` 0 errors, `vite build` PASS).
- Added `pyq_manifest_service.py` (`backend/app/services/pyq_manifest_service.py`) generating `data/processed/reports/sprint1_pyq_acquisition_manifest.json` (`48` slots across NEET UG, JEE Main P1, JEE Advanced P1/P2 for 2015–2026) and idempotent `NEET_2021_M4` reconciliation (`test_sprint1_batch4_pyq_manifest.py`).
- Added and passed full-stack Playwright browser E2E suite `backend/tests/browser_e2e_sprint1_exams.py` across desktop (`1280x800`), tablet (`768x1024`), and mobile (`390x844`) viewports (`689 passed, 4 skipped, 0 failed` full backend suite).

## [Unreleased] — Phase CE.3B Complete Standard 11–12 Curriculum Ingestion & Security Regression Closure
### Security Closure, Parser Generalization & 13-Book Controlled Staging
- Fixed refresh-replay family revocation in `AuthenticationService.validate_csrf` (`backend/app/services/authentication_service.py`: replaying a superseded refresh token with its bound CSRF token now triggers `revoke_family` before returning `None`) and isolated `TestClient` cookies in `test_adv_04_forged_random_csrf_token` and `test_12_replay_superseded_token_triggers_family_revocation` (`75/75` security+migration gate passing).
- Fixed blank vs. vector/scanned page classification in `TextbookPilotIngestor` (reclassifying `121` low-text `Std-11_Maths` pages with visuals from `BLANK` to `NEEDS_OCR`, leaving `1` genuine `BLANK`) and multi-anchor TOC-to-PDF offset consensus in `StructureParser` (correcting `Std-11_Maths` Ch 1 from PDF p. `164` to p. `14`) plus multi-part subject-sharing collision guards.
- Staged all `13` Standard 11–12 Science textbooks (`2,803` physical pages, `99` chapters, `464` topics/concepts, `598` regions) sequentially into isolated `data/ce3b_staging.db` via `scripts/run_ce3b_corpus_staging.py` with `13/13` grounded BM25 retrieval checks and `ce3b_13_books_corpus_manifest.json`.

## [Unreleased] — Phase CE.3A Specialized Mathematical Recognition & Controlled Curriculum Staging
### Retrieval Safety, 2D Formula Recognition & Staging Contracts
- Added centralized `ContentEligibilityPolicy` (`backend/app/ingestion/content_eligibility.py`) enforcing `INTERNAL_ACADEMIC_REVIEW` (requires explicit reviewer auth), `STUDENT_LEARNING_RETRIEVAL` (excludes `RECOVERED_UNVERIFIED`, `QUARANTINED`, `FAILED`, `BLANK`, and unreviewed diagrams), `QUESTION_GENERATION_SOURCE`, and `FORMAL_RESEARCH_ASSESSMENT`, wired into `ScientificRecoveryService` and `RetrievalService` (preventing cached BM25/FAISS bypass).
- Added provider-independent `FormulaRecognitionProvider` and `RapidLaTeXOCRProvider` (`backend/app/ingestion/math/formula_recognizer.py`, MIT ONNX CPU via `rapid_latex_ocr>=0.0.9`), plus `60`-region benchmark and bounded `6`-region quarantined 2D recovery (`6/6` promoted to `RECOVERED_UNVERIFIED`, never auto-verified).
- Added `publication_stage` lifecycle column to `TextbookVolume` (Alembic migration `g3b4c5d6e7f8`), `BatchIngestionCoordinator` (`backend/app/ingestion/batch_staging_service.py`), `13`-textbook staging manifest, `Std-11_Maths_EnglishMedium.pdf` (`376` pages) controlled staging test, and dependency/IP license inventory.

## [Unreleased] — Phases CE.2 & CE.2R Scientific Textbook Understanding, Region Recovery & Quality Verification
### Extraction Repairs, Versioned Textbook Schema & Downstream Safety
- Added `fonttools>=4.50.0,<5.0.0` to `requirements.txt` (eliminating `pypdf` CFF Type1 font warnings) and repaired `DeterministicCleaner` (crop-mark stripping, running header suppression, printed page inference), `StructureParser` (NCERT spaced `C H A P T E R` TOC, multi-line titles, `EXERCISES` boundary), and `MathQualityGate` (`has_corruption` + NCERT collapsed-operator/PUA/vector-hat patterns).
- Added `backend/app/models/textbook_models.py` and Alembic migrations `e1f2a3b4c5d6` (`textbook_volumes`, `textbook_pages`, `curriculum_concepts`) and `f2a3b4c5d6e7` (`textbook_regions`), preserving all existing Grade 10 / GSEB data.
- Implemented idempotent `TextbookPilotIngestor` (`backend/app/ingestion/textbook_pilot_service.py`) and resumable `ScientificRecoveryService` (`backend/app/ingestion/scientific_recovery_service.py`) combining spatial coordinate reconstruction, `CanonicalLaTeXNormalizer`, and local CPU `RapidOCR`, while quarantining `196` 2D stacked-math/PUA-glyph regions (`QUARANTINED`) from safe retrieval and question generation.
- Added `test_phase_ce2_batch1_extraction.py`, `test_phase_ce2_batch2_batch3_pilot.py`, and `test_phase_ce2r_recovery_and_safety.py`.

## [Unreleased] — Phase F Research Dataset Engineering, Target Validation & Leakage-Free Feature Extraction
### Longitudinal Dataset Contracts, Point-in-Time Pipeline & Partition Validation
- Added `backend/app/domain/prediction/longitudinal_contracts.py` (`DATASET_SCHEMA_VERSION = "1.0.0"`, `FEATURE_SPEC_VERSION = "1.0.0"`, `TARGET_DEFINITION_VERSION = "v1.0-r4-recall-failure"`) strictly separating `MODEL_FEATURE_COLUMNS`, `LongitudinalTargetSet`, `LongitudinalResearchMetadata`, `LongitudinalGovernanceInfo`, and `LongitudinalGroupingIds`.
- Added `backend/app/domain/prediction/longitudinal_pipeline.py` implementing `LongitudinalObservationBuilder`, `LongitudinalFeatureExtractor` (anchored at `t0 = R3.submitted_at`, excluding post-`t0` events, late-recorded backfills `created_at > t0`, mutable `TopicPerformance`/`ForgettingSignal`/`RevisionPlan` tables, realized future delays, and grouping IDs), `LongitudinalDatasetDiagnosticsBuilder`, `LongitudinalPartitionValidator` (`STUDENT_GROUP_SPLIT` and `CHRONOLOGICAL_TEMPORAL_SPLIT`), and `LongitudinalDatasetExporter` (CSV + JSON manifest with `reproducibility_sha256`).
- Tightened `LongitudinalQuestionSelector.get_eligible_topic_pool(strict_research=True)` in `backend/app/services/longitudinal_question_selector.py` to also require non-null `reviewer_id` and `reviewed_at` on formal items.
- Added `backend/tests/test_phase_f_longitudinal_dataset.py` (`4/4` passing) covering eligibility/censoring rules, point-in-time backfill/mutable-table leakage isolation, deterministic export/diagnostics, and group/temporal split validation (`DATASET_ENGINEERING_READINESS: PASS`, `SCIENTIFIC_MODEL_TRAINING_READINESS: NOT_READY`).

## [Unreleased] — Phase E.5 Research Question Bank, Assessment Quality & Pilot Readiness
### Quality Contracts, Pilot Readiness & Full R1–R5 Validation
- Added Alembic migration `d0e1f2a3b4c5` (`down_revision = c9d0e1f2a3b4`) adding `language`, `learning_objective`, `reviewer_id`, `reviewed_at`, and `formal_assessment_eligible` (`False` default) to `mcq_questions`.
- Tightened `LongitudinalQuestionSelector` so `STRICT_RESEARCH` requires `formal_assessment_eligible == True` and verified non-empty `language`, and refined `LongitudinalAssessmentService.refresh_cycle_expirations` to distinguish potential exposure (`R4_EXPIRED_AFTER_POTENTIAL_EXPOSURE`) from confirmed retrieval (`R4_EXPIRED_AFTER_PARTIAL_EXPOSURE` when `answered_count > 0`).
- Implemented `QuestionQualityValidator` (`12` structural checks, `DRAFT`-only candidate creation) and `ensure_pilot_10_item_protocol` (`v1.0-pilot-10items`) in `backend/app/services/question_quality_service.py`, plus `test_phase_e5_quality_and_pilot_readiness.py` (`3/3` passing).
- Extended `browser_e2e_longitudinal.py` to execute full R1–R5 browser workflows including R4/R5 submissions, duplicate-submit `409`, and cross-student `403` (`E2E_LONGITUDINAL_BROWSER_PASSED`).
- Documented 5 recommended Grade 10 Science pilot topics (`330`-item target, `0` formally verified items today), ethics/consent prerequisites, and Phase F dataset interface contract in `docs/research/RESEARCH_SPEC_FIVE_ROUND_AND_FORGETTING_ML.md` (`ENGINEERING_READINESS: PASS`, `RESEARCH_PILOT_READINESS: NOT_READY`).

## [Unreleased] — Phase E.4 Student Longitudinal Assessment Interface & Learning Workflow
### Frontend Workflow, Research Audit & Browser Validation
- Added typed longitudinal API client (`frontend/src/services/longitudinalService.ts`) and Pure DOM `LongitudinalCheckpoints` feature (`frontend/src/features/student/LongitudinalCheckpoints.ts`) integrated into `student/checkpoints`, `student/dashboard` (`Knowledge Checkpoints`), and `student/revision` (clearly separated from rule-based revision and unimplemented ML probabilities).
- Added minimal authenticated read endpoints `GET /api/v1/longitudinal/cycles` and `GET /api/v1/longitudinal/topics` (curriculum- & ownership-enforced) plus explicit `selection_mode` (`STRICT_RESEARCH` / `LEARNING_PRACTICE`) support in `POST /api/v1/longitudinal/cycles`.
- Refined `LongitudinalAssessmentService.refresh_cycle_expirations` so pre-assigned items on never-started R4 rounds remain `R4_WINDOW_EXPIRED_MISSED` (`r4_retrieval_occurred = False`), while started/interrupted/partially-answered expired R4 rounds record `R4_EXPIRED_AFTER_PARTIAL_EXPOSURE` (`r4_retrieval_occurred = True`).
- Added Vitest suite `frontend/src/tests/longitudinalCheckpoints.test.ts` (`45/45` total Vitest passing) and full-stack Playwright suite `backend/tests/browser_e2e_longitudinal.py` (`E2E_LONGITUDINAL_BROWSER_PASSED`).

## [Unreleased] — Phase E.3 Longitudinal APIs, Question Selection & Telemetry Integration
### APIs, Selection Policies & Telemetry
- Added `/api/v1/longitudinal/*` router (`backend/app/api/v1/endpoints/longitudinal.py`) and Pydantic v2 contracts (`backend/app/schemas/longitudinal.py`) enforcing authentication, student ownership, curriculum boundaries, idempotency, server UTC timing, and zero answer-key leakage.
- Implemented `LongitudinalQuestionSelector` (`backend/app/services/longitudinal_question_selector.py`) supporting `STRICT_RESEARCH` (pre-enrollment unseen capacity gate, disjoint item selection, R2 reserved-item protection, zero competitive-question mixing) and `LEARNING_PRACTICE` (tracked repeated-item fallback marked non-research-eligible), plus explicit `language_provenance = "UNVERIFIED_NO_ITEM_LANGUAGE_COLUMN"`.
- Integrated `EventRecorderService.record_event` (`backend/app/services/event_recorder.py`) to idempotently record active-cycle `InterventionExposure` rows and updated `LongitudinalAssessmentService.refresh_cycle_expirations` so interrupted/partially-viewed expired R4 rounds record `r4_retrieval_occurred = True` + `R4_EXPIRED_AFTER_PARTIAL_EXPOSURE`.
- Added Batch 1–3 test suites (`test_phase_e3_batch1_api.py`, `test_phase_e3_batch2_selection.py`, `test_phase_e3_batch3_telemetry.py`, `7/7` passing).

## [Unreleased] — Phase E.2 Longitudinal Assessment Persistence & State Machine
### Persistence, Domain Contracts & Validation
- Added `backend/app/models/longitudinal_models.py` and Alembic migration `c9d0e1f2a3b4` (`down_revision = b8c9d0e1f2a3`) creating `assessment_protocols`, `longitudinal_cycles`, `longitudinal_round_records`, `round_item_assignments`, `intervention_exposures`, and `research_pseudonyms` (`38` ORM tables total).
- Implemented pure server-authoritative state machine (`backend/app/domain/longitudinal/state_machine.py`) and `LongitudinalAssessmentService` (`backend/app/services/longitudinal_service.py`) with injectable UTC clock, immutable question snapshots (`question_version` + `content_snapshot_json`), `active_lock_key` concurrency protection, missed-R4 follow-up policy (`CENSORED_MISSING` while keeping R5 eligible), `InterventionExposure` deduplication, `LearningEvent` single-stream emission, and `ResearchPseudonym` safe defaults (`NOT_ASKED`, no auto-consent).
- Added `backend/tests/test_phase_e2_longitudinal_persistence.py` (`10/10` passing) and refined `docs/research/RESEARCH_SPEC_FIVE_ROUND_AND_FORGETTING_ML.md` with explicit scientific caveats and read-only `edunavika.db` question-bank feasibility baseline (`80` Grade 10 `PUBLISHED` MCQs across `1,129` topics; max `8`/topic).

## [Unreleased] — Phase D.6 Local Foundation Checkpoint (Push Blocked Pending Historical Credential Rotation)
### Release & Security Gate
- Created local integration branch `chore/phase-d-foundation-checkpoint` from `master` (`f1e74c5`) with five controlled, non-overlapping logical commits (hygiene, Alembic migrations, security/PyJWT, application/frontend, CI/tests/docs) and zero database/backup/env artifacts committed.
- Resolved all `10` strict Ruff lint findings (`F401`, `B007`, `B904`) in `backend/app/api/v1/endpoints/curriculum.py` and `backend/app/core/security.py`, removed the hardcoded personal email fallback in `backend/app/services/topic_resolver.py` and Windows drive path in `curriculum.py`, and added `curriculum.py` and `security.py` to the strict CI Ruff step in `.github/workflows/ci.yml`.
- **Push Gate (`BLOCKED`):** Stopped before pushing to `origin` because historical commits `36956ab` and `f1e74c5` (`frontend/src/features/auth/Login.ts`) on `origin/master` contain hardcoded credentials for `@gmail.com` and `@marwadiuniversity.ac.in` without explicit owner rotation/invalidation confirmation.

## [Unreleased] — Phase D Final Closure (PyJWT Migration, Reproducible CI & Git Checkpoint Plan)
### Security & Dependency Remediation
- Migrated JWT encoding/decoding in `backend/app/core/security.py` from `python-jose` to `PyJWT>=2.10.1,<3.0.0` with explicit `ALLOWED_JWT_ALGORITHMS = ("HS256",)` allowlisting, `exp` & signature enforcement, and strict claim validation (`sub`, `sid`, `v`).
- Uninstalled `python-jose`, `ecdsa`, `rsa`, and `pyasn1`, eliminating `PYSEC-2026-4298` and `PYSEC-2026-1325` (`pip-audit` now reports `0` known vulnerabilities across `requirements.txt` and `requirements-dev.txt`).
- Added `backend/tests/test_phase_d_pyjwt_security.py` (`15/15` passing) and updated `conftest.py` to supply an ephemeral test `SECRET_KEY` when unset.
- Declared `playwright>=1.50.0,<2.0.0` in `requirements-dev.txt`, made `browser_e2e_suite.py` browser launch portable, and added the `browser-e2e` job to `.github/workflows/ci.yml`.

## [Unreleased] — Phase D Release Engineering, Quality Tooling & Browser E2E
### DevSecOps, Quality & Browser E2E
- Added `pyproject.toml` (Ruff `E9,F,B` config), `requirements-dev.txt` (`ruff`, `pip-audit`), and `.github/workflows/ci.yml` (backend quality/migrations/tests, frontend typecheck/vitest/build, sensitive-file & dependency audits).
- Fixed real-browser `edunavika_csrf` cookie `path="/"` in `backend/app/api/v1/endpoints/auth.py` so the SPA can read the CSRF double-submit cookie on `/` for refresh and logout.
- Added full-stack Playwright E2E suite `backend/tests/browser_e2e_suite.py` verifying landing, registration, login, onboarding, dashboard, practice, telemetry, mastery, revision, quests, CBT save/recover/submit (`score=4`), reviewer RBAC, refresh, logout revocation, and mobile viewport.
- Audited `227` pending Git changes and Git history (`0` working-tree secrets; `pip-audit` flagged `python-jose 3.5.0` / `ecdsa 0.19.2` with no upstream fix; `npm audit` `0` vulnerabilities).

## [Unreleased] — Phase C.2 Closure (Protected Historical Asset Policy)
### Database Governance
- Finalized Phase C for the SQLite foundation under approved **`PRESERVE AS HISTORICAL ASSET`** decision: `edunavika.db` remains untouched at `b2c3d4e5f6a7`, verified backup `backups/c1_verified_backup_20261130.db` is retained with restricted ACLs, and active runtime/test/demo environments use isolated Alembic-managed DBs at `b8c9d0e1f2a3`.
- Documented intentional ORM Python-side `default=` vs. Alembic SQL `server_default` differences in `docs/ARCHITECTURE.md` and deferred PostgreSQL validation to Milestone K.

## [Unreleased] — Phase C.2 Migration Preflight & Master Roadmap Alignment
### Database Governance & Preflight
- Completed independent migration code review of `b8c9d0e1f2a3`, verifying SQLite `batch_alter_table("users")` FK/cascade safety (`env.py` `PRAGMA foreign_keys=OFF` during batch DDL) and `0` mismatches across all `27` pre-existing application tables (row counts, PK sets, and unchanged-column SHA-256 digests).
- Verified `edunavika.db` (`b2c3d4e5f6a7`) and `backups/c1_verified_backup_20261130.db` recoverability; stopped at Phase C.2 approval gate with recommendation to preserve `edunavika.db` as a protected historical asset.
- Restored independent milestones `A.0`–`L` in `docs/ROADMAP.md`.

## [Unreleased] — Phase C.1R Schema Parity Remediation & Migration Contract Enforcement
### Database & Migration Parity
- Added forward Alembic migration `b8c9d0e1f2a3` (`20261130_schema_parity_learning_quests_and_user_role.py`, down_revision `a7b8c9d0e1f2`) reconciling `learning_quests` across fresh and historical databases (non-destructive, validating required columns/FKs/indexes and preserving existing rows) and widening `users.role` to `VARCHAR(8)` for `REVIEWER` support.
- Added [test_phase_c1r_schema_parity_and_workflows.py](file:///D:/EduNavika/backend/tests/test_phase_c1r_schema_parity_and_workflows.py) covering single-head ancestry, fresh vs. historical schema parity (`32/32` ORM tables), invalid-role/ambiguous-schema fail-closed checks, non-destructive downgrade policy, and migration-backed E2E application workflows.
- Updated `test_phase_1_2_migration_integrity.py` to verify `b8c9d0e1f2a3` head while preserving historical `a7b8c9d0e1f2` ancestry checks.
- Cleaned up temporary Phase C.1 scratch scripts and documented reference-data initialization & backup retention in `docs/DEVELOPMENT.md`.

## [Unreleased] — Phase C.1 Database Integrity, Migration Rehearsal & Data Governance
### Database & Migration Governance
- Created and independently verified restorable canonical backup `backups/c1_verified_backup_20261130.db` (`5,541,888` bytes, restricted ACLs) via SQLite online backup API without modifying `edunavika.db`.
- Rehearsed `b2c3d4e5f6a7 -> a7b8c9d0e1f2` upgrade and downgrade/re-upgrade on a disposable clone (`0` data loss across deterministic digests, `PRAGMA integrity_check=ok`, `PRAGMA foreign_key_check=[]`).
- Audited schema drift (`learning_quests` missing from Alembic history; `users.role` `VARCHAR(7)` vs `VARCHAR(8)`), `EXPLAIN QUERY PLAN` index usage, and future 5-round research schema requirements in `docs/ARCHITECTURE.md`.
- Converted `test_16_fresh_demo_student_curriculum_scope` (`test_progress_tracking.py`) and `test_live_student_chemical_reactions_top_priority` (`test_recommendations.py`) to deterministic synthetic fixtures (`611 passed, 4 skipped, 0 failed`).

## [Unreleased] — Phase B Enterprise Security Remediation & Complete Regression Stabilization
### Security Remediation (Phase B.1)
- Added `verify_teacher_ownership` in `backend/app/core/security.py` and enforced it on `POST /api/v1/teacher-actions` and `GET /api/v1/teachers/{id}/actions` (`teacher_actions.py`), blocking cross-teacher impersonation (`403`) while preserving Admin oversight.
- Restricted `GET /api/v1/curriculum/package/export` and `/api/v1/package/export` (`curriculum.py`) to `get_current_admin` (`401` anonymous, `403` non-admin).
- Added input length bounds to `POST /api/v1/mcqs/check-duplicate` (`max_length=2000`) and `RetrievalSearchRequest.query` (`min_length=2, max_length=500`, `top_k` `1..20`).
- Added adversarial regression suite `backend/tests/test_phase_b1_security_remediation.py` (`12/12` passing with `test_phase_1_1s_curriculum_authorization.py` & `test_curriculum_package_distribution.py`).

### Regression Stabilization (Phase B.2–B.4)
- Added reusable session-bound auth test helpers (`create_session_headers`, `auth_headers_for`, `student_auth_headers`, `teacher_auth_headers`) and `initial_persistent_state` in `backend/tests/conftest.py`.
- Reconciled all `70` Phase B baseline failures across `21` test files (session-bound auth fixtures for pre-Phase-1.1 feature tests & reviewer portal tests, plus before/after canonical DB invariance checks in `test_asset_linking_and_review.py`, `test_pilot_ingestion.py`, `test_production_ingestion_gate.py`, and `test_reviewer_portal_and_reconciliation.py`).
- Verified full backend suite (`609 passed, 6 skipped, 0 failed`), frontend (`tsc --noEmit` 0 errors, `41/41` Vitest, `vite build`), and unchanged canonical DB `edunavika.db`.

## [Unreleased] — Phase A.2 Dependency & Regression Stabilization
### Testing & Quality Stabilization
- Fixed `test_ingestion_pipeline_idempotency.py` leading-space `IndentationError` and chapter count assertion (`1` chapter), achieving `0` backend test collection errors (`611+` tests).
- Verified `faiss 1.13.2` + `numpy 2.4.6` vector indexing/search works natively outside restricted terminal sandboxes.
- Reconciled all `19` historical regression failures in `test_phase_1_2_migration_integrity.py`, `test_phase_1_3l_adversarial_audit.py`, `test_adversarial_phase_1_3j.py`, `test_security_and_curriculum_access.py`, `test_api_curriculum.py`, `test_api_mcqs.py`, and `test_curriculum_package_distribution.py` to current session-bound auth & `a7b8c9d0e1f2` migration contracts without weakening security assertions.
- Added `backend/tests/test_real_http_auth_integration.py` testing real loopback Uvicorn HTTP registration, login (`Content-Length > 0`), cookies, protected APIs, refresh rotation, CSRF, concurrent refresh barrier, and logout revocation.

## [Unreleased] — Phase A.0 Foundation & Review 1 Readiness
### Security & Backend
- Hardened authentication with `AuthSession` DB persistence, `token_version` JWT revocation, atomic refresh rotation, and session-bound CSRF (`Phase 1.3I–1.3M-A`).
- Remediated student API horizontal IDOR, Standard 10 vs. Class 11–12 boundary enforcement, and assessment ownership (`Phase 1.1`, `1.1R`).
- Enforced RBAC on curriculum (`POST /standards`, `/subjects`, `/chapters`, `/topics`, `/package/import`), content (`POST /content`), and MCQ lifecycle (`POST /mcqs`, `PATCH /mcqs/{id}/status`) (`Phase 1.1S`).
- Repaired Alembic migration graph (`20261126_merge_heads.py`) and added persistent CBT session tables (`20261126_competitive_assessment_sessions.py`, single head `a7b8c9d0e1f2`).
- Fixed `POST /api/v1/auth/login` returning `Content-Length: 0` over HTTP (`uvicorn`) by returning `JSONResponse` instead of mutating `Response.body`.

### Frontend & Launcher
- Added public Landing Page (`#/landing`), Registration (`#/register`), Standard-scoped Onboarding (`#/onboarding`), and Read-Only Review 1 Showcase (`#/review1`).
- Removed hardcoded personal credentials from `Login.ts`; added password toggles, `escapeHtml()` sanitization, and `401` refresh-token retry in `api.ts`.
- Updated `frontend/vite.config.ts` proxy to `127.0.0.1:8000` and updated `run_edunavika.bat` to initialize/migrate an isolated runtime DB (`data/edunavika_runtime.db`) without mutating canonical `edunavika.db`.

### Repository Hygiene (Phase A.0)
- Archived `301` superseded historical reports and temporary `report_build/` artifacts to external recovery archive with SHA-256 manifest.
- Consolidated living documentation into `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, and `docs/`.

## [Baseline `f1e74c5`] — 2026-10 to 2026-11
- Canonical GSEB Standard 10 & JEE/NEET curriculum hierarchy, competitive PYQ ingestion, symbolic math equivalence (`SymPy`/`ANTLR4`), reviewer portal, and rule-based decay/revision engine.
