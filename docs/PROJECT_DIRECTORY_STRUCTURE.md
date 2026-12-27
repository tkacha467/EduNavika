# EduNavika — Project Directory Structure & Classification

**Root:** `D:\EduNavika` (`feat/longitudinal-assessment-engine` @ `6d7915d`)

| Directory / File | Classification | Purpose |
|---|---|---|
| `backend/` | `APPLICATION_SOURCE` | FastAPI backend, Alembic migrations, services, retrieval, tests |
| `frontend/` | `APPLICATION_SOURCE` | Vite + TypeScript SPA, Vitest unit tests, production `dist/` |
| `scripts/` | `DEVELOPMENT_UTILITY` | Audit, seeding, ingestion, and `scripts/migration/` recovery tools |
| `GSEB-Dataset/` | `CANONICAL_DATASET` | Std 11–12 textbooks + synchronized `Dataset/Dataset/{jee,Neet}/` (`64` PDFs) |
| `data/edunavika_runtime.db` | `RUNTIME_DATA` | Active local SQLite dev DB (`n0c1d2e3f4a5`, `106` ch, `624` top) |
| `data/manifests/` | `CANONICAL_DATASET` | Authoritative `canonical_curriculum_manifest.json` & audit JSONs |
| `data/processed/` | `RESEARCH_ARTIFACT` | Audit JSONs, NEET 2021 quality/diagram manifests, setup reports |
| `data/recovery/` | `RECOVERY_ASSET` | Isolated `incoming/old_laptop/`, `extracted/`, `validated/`, `quarantine/` |
| `backups/` | `DATABASE_BACKUP` | Validated `sqlite3.backup()` snapshots & disposable test DBs |
| `models/` | `RESEARCH_ARTIFACT` | Quantized local GGUF model (`qwen2.5-0.5b-instruct-q4_k_m.gguf`) |
| `docs/` | `DOCUMENTATION` | Architecture, ADRs, milestone & NL-02/03/03A/03A1 reports |
| `MD's/` | `HISTORICAL_DATA` | User-preserved legacy hackathon markdown reports |
| `scratch/` | `TEMPORARY_ARTIFACT` | Historical developer/agent scratch scripts (preserved) |
| `edunavika.db` | `HISTORICAL_DATA` | Protected historical SQLite DB (`aa32cc3f...`) |
| `run_edunavika.bat`, `stop_edunavika.bat` | `DEVELOPMENT_UTILITY` | Windows one-click launcher and stopper (ports `8001` / `3000`) |
