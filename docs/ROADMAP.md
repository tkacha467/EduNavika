# EduNavika Master Development Roadmap

| Milestone | Scope | Dependencies | Acceptance Criteria |
|---|---|---|---|
| **A.0 (Done)** | Repository hygiene and engineering governance | None | Clean tree, `301`-file external archive verified, living docs & isolated runtime launcher |
| **A.1–A.2 (Done)** | Dependency, test infrastructure and regression stabilization | A.0 | `0` collection errors, `faiss` native verification, real HTTP auth integration test |
| **B (Done)** | Security remediation and regression closure | A.2 | Teacher ownership & admin export RBAC enforced; zero open security blockers; full backend/frontend regression green |
| **C (Done — SQLite Foundation)** | Database integrity, migration contracts and data governance | B | Verified backup, `b8c9d0e1f2a3` parity (`32/32` ORM tables, `REVIEWER` supported), `616 passed` backend + `41` frontend; `edunavika.db` preserved as historical asset at `b2c3d4e5f6a7` |
| **D (Done — Git Approval Gate)** | Secure Git checkpoint, automated CI/CD and quality gates | C | `PyJWT` migration (`0` `pip-audit` CVEs), `pyproject.toml` Ruff, `.github/workflows/ci.yml`, Playwright E2E pass, secret audit clean; checkpoint plan at Git approval gate |
| **E.1 (Done)** | Five-round scientific protocol, domain model, state machine & telemetry design | C, D | Authoritative spec in `RESEARCH_SPEC_FIVE_ROUND_AND_FORGETTING_ML.md`, leakage audit & 21 acceptance test definitions |
| **E.2 (Done)** | Longitudinal persistence schema (`c9d0e1f2a3b4`), state machine & domain service | E.1 | 6 ORM/Alembic tables, missed-R4 follow-up policy, pseudonym/consent contract, `10` acceptance tests & `641 passed` |
| **E.3 (Done)** | Longitudinal APIs, `STRICT_RESEARCH`/`LEARNING_PRACTICE` item selection & telemetry | E.2 | `/api/v1/longitudinal/*`, `LongitudinalQuestionSelector`, `EventRecorderService` integration, `648 passed` |
| **E.4 (Done)** | Student longitudinal assessment UI (`Knowledge Checkpoints`), scheduling & Playwright E2E | E.3 | `student/checkpoints`, dashboard & revision schedule integration, `45` Vitest + `browser_e2e_longitudinal.py` + `649 passed` |
| **E.5 (Done — Engineering)** | Assessment quality contract (`d0e1f2a3b4c5`), full R1–R5 browser E2E & pilot readiness audit | E.4 | `QuestionQualityValidator`, `v1.0-pilot-10items`, Phase F contract; **Pilot `NOT_READY`** pending `330` reviewed items & ethics approvals |
| **F (Done — Engineering)** | Research dataset construction and leakage-free feature engineering | E | `LongitudinalObservationBuilder`, `LongitudinalFeatureExtractor` (`<= R3.submitted_at`), `LongitudinalDatasetDiagnosticsBuilder`, `LongitudinalPartitionValidator` (`GroupKFold` & temporal), CSV + JSON manifest export; **Training `NOT_READY`** pending real cohort data |
| **G** | Learning-rate estimation and calibrated forgetting prediction | F | Calibrated ML forgetting models outperforming heuristic baselines under `GroupKFold` |
| **H** | Personalized revision recommendations and knowledge analytics | G | Calibrated revision scheduling & student analytics backed by validated retention signals |
| **I** | Teacher cohort management and administrative workflows | C, D | Teacher-cohort relational mapping, live Teacher UI wiring, and Admin approval workflows |
| **J** | Local SLM, grounded explanations and RAG integration | C | Real GGUF / local inference runtime + grounded RAG explanations replacing contract-only stubs |
| **K** | Production deployment, monitoring and scalability | D, C | PostgreSQL deployment (`ENV=production`), observability, backup automation & load validation |
| **L** | Research publication and product release | G, H, K | Reproducible evaluation artifacts, M.Sc. thesis/publication deliverables & production release |
