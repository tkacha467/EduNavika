# EduNavika Master Development Roadmap

| Milestone | Scope | Dependencies | Acceptance Criteria |
|---|---|---|---|
| **A.0 (Done)** | Repository hygiene and engineering governance | None | Clean tree, `301`-file external archive verified, living docs & isolated runtime launcher |
| **A.1–A.2 (Done)** | Dependency, test infrastructure and regression stabilization | A.0 | `0` collection errors, `faiss` native verification, real HTTP auth integration test |
| **B (Done)** | Security remediation and regression closure | A.2 | Teacher ownership & admin export RBAC enforced; zero open security blockers; full backend/frontend regression green |
| **C (Done — SQLite Foundation)** | Database integrity, migration contracts and data governance | B | Verified backup, `b8c9d0e1f2a3` parity (`32/32` ORM tables, `REVIEWER` supported), `616 passed` backend + `41` frontend; `edunavika.db` preserved as historical asset at `b2c3d4e5f6a7` |
| **D (Done — Git Approval Gate)** | Secure Git checkpoint, automated CI/CD and quality gates | C | `PyJWT` migration (`0` `pip-audit` CVEs), `pyproject.toml` Ruff, `.github/workflows/ci.yml`, Playwright E2E pass, secret audit clean; checkpoint plan at Git approval gate |
| **E** | Five-round longitudinal assessment architecture | C | Multi-round assessment controller & persistence schemas for delayed retention measurement |
| **F** | Research dataset construction and leakage-free feature engineering | E | Pseudonymized longitudinal dataset builder + `PointInTimeFeatureExtractor` + `TargetValidityAuditor` checks |
| **G** | Learning-rate estimation and calibrated forgetting prediction | F | Calibrated ML forgetting models outperforming heuristic baselines under `GroupKFold` |
| **H** | Personalized revision recommendations and knowledge analytics | G | Calibrated revision scheduling & student analytics backed by validated retention signals |
| **I** | Teacher cohort management and administrative workflows | C, D | Teacher-cohort relational mapping, live Teacher UI wiring, and Admin approval workflows |
| **J** | Local SLM, grounded explanations and RAG integration | C | Real GGUF / local inference runtime + grounded RAG explanations replacing contract-only stubs |
| **K** | Production deployment, monitoring and scalability | D, C | PostgreSQL deployment (`ENV=production`), observability, backup automation & load validation |
| **L** | Research publication and product release | G, H, K | Reproducible evaluation artifacts, M.Sc. thesis/publication deliverables & production release |
