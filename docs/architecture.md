# EduNavika System Architecture

## 1. High-Level Layered Flow
```text
Browser SPA (Pure DOM TypeScript + Vite, dev port 3000)
   │  /api/v1/* (Vite proxy -> 127.0.0.1:8001 in dev)
   ▼
FastAPI REST API (18 routers, backend/app/api/v1/router.py)
   │  Security Guards (JWT sid+token_version, CSRF, IDOR, Standard 10/11-12 RBAC)
   ▼
Domain & Application Services (backend/app/services/, backend/app/domain/)
   │  AdaptivePractice, KnowledgeModel, DecayEngine, CompetitiveAssessment, Retrieval
   ▼
SQLAlchemy 2.x ORM & Alembic Migrations (head: l8a9b0c1d2e3, fail-closed db_guard)
   │
   ▼
SQLite (local dev/runtime/test) / PostgreSQL (production target)
```

## 2. Repository Structure
- `backend/app/api/v1/endpoints/`: 18 REST endpoint modules (`auth`, `users`, `curriculum`, `content`, `mcqs`, `assessments`, `attempts`, `competitive`, `adaptive`, `learning_events`, `performance`, `forgetting_signals`, `revision`, `retrieval`, `teacher_actions`, `longitudinal`, `exams`, `academic_review`).
- `backend/app/core/`: `config.py` (Pydantic settings + `data/edunavika_runtime.db` default), `database.py`, `db_guard.py` (fail-closed migration & writable-engine guard), `security.py`.
- `backend/app/domain/`:
  - `decay_engine/`: `LongitudinalDecayDetector`, `EvidenceStrengthEvaluator`, `SpacedRepetitionScheduler`, `SignalLifecycleStateMachine`, `SignalDeduplicator`.
  - `prediction/`: `PointInTimeFeatureExtractor`, `CausalDatasetGenerator`, `ObservationSampler`, `DatasetDiagnostics`, `TargetValidityAuditor`, plus Phase F `longitudinal_contracts.py` & `longitudinal_pipeline.py` (`LongitudinalObservationBuilder`, `LongitudinalFeatureExtractor`, `LongitudinalDatasetDiagnosticsBuilder`, `LongitudinalPartitionValidator`, `LongitudinalDatasetExporter`).
- `backend/app/models/` & `backend/app/schemas/`: SQLAlchemy ORM models and Pydantic v2 contracts.
- `backend/app/ingestion/`, `retrieval/`, `rag/`: PDF/OCR/SymPy math ingestion, BM25+FAISS+RRF retrieval, and RAG contracts (`OllamaGenerator` contract-only).
- `frontend/src/`: Pure DOM TypeScript + Vite SPA (`routes/router.ts`, `layouts/AppShell.ts`, `features/auth/`, `features/student/`, `features/teacher/`, `features/interactive/`, `features/showcase/`, `services/`, `utils/`).
- `docs/adr/` & `docs/research/`: Architecture Decision Records and AI/ML research specifications.

## 3. Data & Intelligence Architecture
- **Implemented:** Immutable `LearningEvent` telemetry (`LEARN`, `PRACTICE`, `MCQ_ATTEMPT`, `REVISION`, `REVIEW`), rule-based `KnowledgeModelService` (`UNASSESSED`..`MASTERED`), `LongitudinalDecayDetector` (`gap_days >= 7.0`, baseline `>= 70%`, post-delay `<= 60%`, latency spike `>= 2.0x`), 7-factor `EvidenceStrengthEvaluator`, and deterministic `[1, 3, 7, 14, 30]`-day `SpacedRepetitionScheduler`.
- **Schema & Migration Governance (Phase C.1R Reconciled):**
  - Alembic graph has single head `b8c9d0e1f2a3` (`20261130_schema_parity_learning_quests_and_user_role.py`, down_revision `a7b8c9d0e1f2`).
  - Fresh `alembic upgrade head` and upgraded canonical clone both produce `32` ORM application tables (`33` total SQLite tables including `alembic_version`), matching `Base.metadata.tables` in table names, columns, nullability, PKs, and FKs (`learning_quests` reconciled; `users.role` widened to `VARCHAR(8)` for `REVIEWER`).
  - **ORM vs. Migration Default Differences (Intentional):** Alembic migrations define explicit SQL `server_default` clauses (e.g., `learning_quests`, `competitive_assessment_*`, `questions`, `student_profiles.preferred_language`) and named indexes (`ix_competitive_session_*`), whereas ORM `Base.metadata.create_all()` uses Python-side `default=` and SQLAlchemy auto-named `ix_<table>_<col>` indexes; physical DDL strings differ slightly by design without affecting runtime ORM behavior.
  - **Historical Asset Policy & Incident Recovery:** `edunavika.db` is logically restored from `backups/c1_verified_backup_20261130.db` (`993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`, revision `b2c3d4e5f6a7`, `5,541,888` bytes) with full incident lineage preserved in [INCIDENT_DATABASE_RECOVERY_20261216.md](INCIDENT_DATABASE_RECOVERY_20261216.md); `db_guard.py` blocks writable engine and Alembic access to `edunavika.db`, `backups/`, and `data/incident_recovery/`. Persistent `data/edunavika_runtime.db` is upgraded to current Alembic head `l8a9b0c1d2e3` (`50` ORM tables).
  - **Sprint 5 & Research Data-Contract Status:** Alembic head `h4c5d6e7f8a9` (`43` ORM tables including `template_approval_records`), `ChapterExamService` strict deadline vs 15s grace & independent mistake resolution, `PYQProcessingEngine` layout-aware JEE segmentation & NEET visual recovery, `/api/v1/exams/assets/*` & `/api/v1/exams/copilot/ask` (`LearningCopilotService`, `DETERMINISTIC_GROUNDED`, `MODEL_UNAVAILABLE`), `QuestionGenerationService` persistent version-bound `TemplateApprovalRecord`, and `ResearchPilotReadinessService` (`SCIENTIFIC_MODEL_TRAINING: NOT_READY`). *(Note: Git tracks this file as lowercase `docs/architecture.md` for cross-platform Linux/Windows consistency.)*
- **Planned:** Pilot question-bank authoring/review (`330` items) & ethics approval, followed by Phase G calibrated ML forgetting models (Phase F dataset engineering pipeline is implemented; `SCIENTIFIC_MODEL_TRAINING_READINESS: NOT_READY`).
- **Sprint 6 (6A–6F Implemented & Validated):**
  - **Curriculum Coverage & Content Factory (6A/6B):** Unified `CurriculumPromotionService.compute_chapter_readiness()` separating `STRUCTURE_ONLY`, `CONTENT_STAGED`, `REVIEW_REQUIRED`, `LEARNING_AVAILABLE`, `PRACTICE_AVAILABLE`, `ASSESSMENT_AVAILABLE`, and `PUBLICATION_RESTRICTED`; idempotent Grade 10 read-only reference import (`9` subjects, `38` chapters, `47` topics, `473` pending passages, `80` legacy `DRAFT` MCQs) + `66` NCERT-grounded `DRAFT` research candidates (`146` total `DRAFT` MCQs).
  - **Learning Navigator & Unified Student Dashboard (6C/6D):** `LearningNavigatorService` (`sprint6c-navigator-v1.0`) orchestrating Mistake Notebook, Concept Performance Map, `RevisionPlan`, and `CurriculumPromotionService` via `/api/v1/exams/navigator` and `/api/v1/exams/recommended-actions`; cohesive 5-destination student shell (`Home`, `Learn`, `Practice and Exams`, `My Intelligence`, `Revision`) with `Knowledge DNA` (`NOT_READY` retention notice), `CopilotDrawer`, and session-epoch account-switch cache isolation.
  - **Local LLM Integration & Grounded Copilot (6E–6F):** `LearningCopilotService` integrates local Ollama (`0.34.1`) `gemma3:4b` at `http://127.0.0.1:11434` (`num_ctx=1024`, `num_predict=256`, `timeout=90s`, concurrency `1`, `6.0 GB` available RAM gate, incomplete-answer rejection, `unload_ollama_model()`) with deterministic grounded fallback (`DETERMINISTIC_GROUNDED`), prompt-injection sanitization, citation validation, and active-exam blocking.
- **Sprint 7 (7A–7F Institutional & Teacher Intelligence Implemented & Validated):**
  - **Institutional Hierarchy & Authorization (7A–7B):** `institutions`, `academic_years`, `class_sections`, `teacher_assignments`, `student_enrollments`, `institution_memberships` (`i5d6e7f8a9b0`); strict tenant isolation, active membership/assignment/enrollment guards, and independent student preservation ([SPRINT7_INSTITUTIONAL_ARCHITECTURE.md](SPRINT7_INSTITUTIONAL_ARCHITECTURE.md)).
  - **Live Teacher Intelligence & Dashboard (7C–7D):** `TeacherIntelligenceService` & `/api/v1/teacher/*` returning observed cohort accuracy (`null` when unassessed), participation, concept performance, misconceptions, revision status, and enrollment-scoped student drill-down; live `TeacherViews.ts` + `teacherService.ts` with explicit `OBSERVED_EVIDENCE` / `DETERMINISTIC_INDICATORS` / `SCIENTIFIC_ML_PREDICTIONS (NOT_READY)` separation.
  - **Governed Interventions & Assignments (7E–7F):** Extended `TeacherAction` (`j6e7f8a9b0c1` with partial unique index `uq_teacher_actions_active_intervention`) and `TeacherInterventionService` supporting individual & classroom `TARGETED_PRACTICE`, `MISTAKE_REMEDIATION`, `REVISION_ASSIGNMENT`, and `CHAPTER_ASSESSMENT`, approved-content gating, revalidation on open, evidence-gated completion, atomic/idempotent cancel & complete transitions, student transfer isolation, and `LearningNavigatorService` `since_dt`/`subject_id` scoping + `TEACHER_ASSIGNED` separation.
- **Sprint 8 (8A–8F Research Readiness, Leakage Prevention & Pilot Governance):**
  - **Authorization & Protocol Binding (8C/8E/8F):** `research_pseudonyms` minor assent, consent/approval expiry, and protocol-version binding (`k7f8a9b0c1d2`); version-bound `research_approval_records` (`l8a9b0c1d2e3`) requiring active `ADMIN`/`REVIEWER` verification and valid window (`valid_from < valid_until`), enforced unconditionally for `STRICT_RESEARCH` at cycle creation, round start, submission, and scientific export.
  - **Dataset Quality, Leakage Prevention & Pilot Design (8E/8F):** 39-feature `R3.submitted_at` cutoff & delayed-ingestion guard, assigned vs completed intervention separation in `sync_intervening_exposures()`, `LongitudinalDatasetSplitter` (student-grouped temporal), `TrainOnlyPreprocessor`, `ScientificTrainingGate` requiring `StatisticalPowerJustification` and rejecting `SYNTHETIC_TEST_FIXTURE`, plus [SPRINT8_DATASET_QUALITY.md](SPRINT8_DATASET_QUALITY.md) and [SPRINT8_PILOT_READINESS.md](SPRINT8_PILOT_READINESS.md).
- **Sprint 9 (9A–9R Academic Content Authoring, Competitive CBT & Personalized Study Planner):**
  - **Authoring & Promotion (9A–9C):** Reconciled `137`/`138` curriculum mapping, `ContentAuthoringFactory` producing reproducible `66` Ch. 2 `DRAFT` items (`sprint9b_ch2_acids_bases_salts_candidates.json`), staging-to-review inspection, and fingerprint/purpose-bound promotion (`HUMAN_APPROVED` + `student_learning=True`).
  - **Competitive Intelligence (9D/9F):** Granular PYQ inventory audit, versioned official answer-key reconciliation (`PYQProcessingEngine`), and immutable `CompetitiveAssessmentSession` scoring snapshots (`DROPPED_FULL_MARKS`, numerical tolerances).
  - **Unified Navigator & Study Planner (9E–9F):** Extended `LearningNavigatorService` with `build_study_plan()` and `reschedule_revision_task()` (`/api/v1/exams/study-planner*`), `15–180` min budgets, `rest_days`, `include_breaks`, `COMPLETE_REVISION` deduplication, `studyPlannerRequestSeq` stale-response guard, and `loadTeacherCohorts()` `403`-loop fix ([SPRINT9_FINAL_VERIFICATION.md](SPRINT9_FINAL_VERIFICATION.md)).
