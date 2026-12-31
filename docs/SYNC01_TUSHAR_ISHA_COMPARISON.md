# EduNavika — SYNC-01 Tushar vs Isha Comparison

**Status:** **PENDING FRESH `git fetch --all --prune`** — sandbox cannot access `.git/FETCH_HEAD` or GitHub.

Because the latest remote commits from Tushar (`feat/pr05-macos-integration`, `feat/knowledge-intelligence-validation`, or newer `origin/main` commits) have **not yet been fetched**, exact ahead/behind commit counts, merge bases, Tushar-exclusive commits, and file-level diffs cannot be determined honestly yet.

## Known Component Ownership (Pre-Fetch Baseline)
| Component | Classification | Owner / Notes |
|---|---|---|
| Curriculum ingestion, Stage 1.7.6–1.7.26A.2, glyph recovery, provenance, exam asset registry, PYQ reconstruction, section-role eligibility | `ISHA_EXISTING_IMPLEMENTATION` | Local uncommitted changes on `feat/isha-curriculum-intelligence` |
| Auth security hardening (P0/P0.1/P1: `auth.py`, `authentication_service.py`, `config.py`, `authService.ts`, `api.ts`, `router.ts`, `run_edunavika.bat`) | `SHARED_IMPLEMENTATION` / `POTENTIAL_CONFLICT` | Modified locally; verify against Tushar's UI/auth updates post-fetch |
| Retrieval (`dense.py`, `hybrid.py`, `bm25.py`, `service.py`, `textbook_rag_service.py`) | `POTENTIAL_CONFLICT` | Modified locally with fail-closed eligibility gates |
| Knowledge decay, adaptive engine, ML, UI/UX, macOS integration | `TUSHAR_NEW_IMPLEMENTATION` | Must be inspected after owner runs `git fetch --all --prune` |
| Protected SQLite DBs, datasets, HF cache, `.venv` | `ISHA_EXISTING_IMPLEMENTATION` | Never overwrite via Git merge |
