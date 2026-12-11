# EduNavika System Architecture

## 1. High-Level Layered Flow
```text
Browser SPA (Pure DOM TypeScript + Vite)
   │  /api/v1/* (Vite proxy -> 127.0.0.1:8000 in dev)
   ▼
FastAPI REST API (18 routers, backend/app/api/v1/router.py)
   │  Security Guards (JWT sid+token_version, CSRF, IDOR, Standard 10/11-12 RBAC)
   ▼
Domain & Application Services (backend/app/services/, backend/app/domain/)
   │  AdaptivePractice, KnowledgeModel, DecayEngine, CompetitiveAssessment, Retrieval
   ▼
SQLAlchemy 2.x ORM & Alembic Migrations (head: b8c9d0e1f2a3)
   │
   ▼
SQLite (local dev/runtime/test) / PostgreSQL (production target)
```

## 2. Repository Structure
- `backend/app/api/v1/endpoints/`: 18 REST endpoint modules (`auth`, `users`, `curriculum`, `content`, `mcqs`, `assessments`, `attempts`, `competitive`, `adaptive`, `learning_events`, `performance`, `forgetting_signals`, `revision`, `retrieval`, `teacher_actions`, `longitudinal`, `exams`, `academic_review`).
- `backend/app/core/`: `config.py` (Pydantic settings + fail-closed production validator), `database.py`, `security.py`.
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
  - **Historical Asset Policy:** `edunavika.db` is preserved unchanged at `b2c3d4e5f6a7` as a protected historical asset; active runtime (`data/edunavika_runtime.db`) and future deployments are Alembic-managed at `b8c9d0e1f2a3` (with PostgreSQL validation deferred to Milestone K).
  - **Research & Sprint 1 Data-Contract Status (Phases E.2–E.5, F, CE.2–CE.3B, Sprint 1 Implemented — Content Verification/Publication/Training `NOT_READY`):** See [RESEARCH_SPEC_FIVE_ROUND_AND_FORGETTING_ML.md](research/RESEARCH_SPEC_FIVE_ROUND_AND_FORGETTING_ML.md). Implemented: Alembic head `g3b4c5d6e7f8` (`42` ORM tables), pure state machine, `LongitudinalAssessmentService`, `/api/v1/longitudinal/*` (`11` endpoints), `LongitudinalQuestionSelector`, `QuestionQualityValidator`, `EventRecorderService` auto-intervention wiring, `LongitudinalCheckpoints` UI, Phase F `longitudinal_pipeline.py`, `TextbookPilotIngestor`, `ScientificRecoveryService`, `ContentEligibilityPolicy`, `RapidLaTeXOCRProvider`, `BatchIngestionCoordinator`, `CurriculumPromotionService` (Std 11–12 structure active in `data/edunavika_runtime.db`), `ChapterExamService` + `/api/v1/exams/*`, `ExamWorkspace` UI (`student/exams`), and `pyq_manifest_service.py`. *(Note: Git tracks this file as lowercase `docs/architecture.md` for cross-platform Linux/Windows consistency.)*
- **Planned:** Pilot question-bank authoring/review (`330` items) & ethics approval, followed by Phase G calibrated ML forgetting models (Phase F dataset engineering pipeline is implemented; `SCIENTIFIC_MODEL_TRAINING_READINESS: NOT_READY`).
