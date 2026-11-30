# Contributing to EduNavika

## Git Workflow Governance
- **Protected Integration Branch:** `master` is the integration branch; do not force-push or rewrite shared history.
- **Feature & Fix Branches:** Create small, focused branches (`feat/<scope>`, `fix/<scope>`, `sec/<scope>`) from `master`.
- **Atomic Commits:** Keep application code, database migrations, tests, and documentation logically scoped. Never run `git add -A` indiscriminately over local databases, `.env`, or generated outputs.
- **Pull-Request Review:** Every PR must include a clear summary, exact test commands executed, and confirmation that `edunavika.db` was not modified.

## Quality & Safety Rules
1. **Never test or migrate against `edunavika.db`:** Use `pytest` (enforces `tempfile` SQLite isolation in `backend/tests/conftest.py`) or a disposable database URL.
2. **Preserve Living Documentation:** Update `docs/PROJECT_STATUS.md`, `docs/ROADMAP.md`, or `CHANGELOG.md` rather than creating one-off report files for minor tasks.
3. **Research Honesty:** Clearly distinguish deterministic heuristics (`LongitudinalDecayDetector`, `KnowledgeModelService`) from planned ML models and unimplemented protocols.
4. **Pre-PR Verification:**
   - Backend regression: `.venv\Scripts\python.exe -m pytest backend/tests -q --tb=short`
   - Python lint & dependency check: `.venv\Scripts\ruff.exe check backend --select E9,F821,F822,F823` and `.venv\Scripts\python.exe -m pip check`
   - Frontend: `cd frontend && npm run typecheck && npm test -- --run && npm run build`
   - Browser E2E (synthetic DB): `.venv\Scripts\python.exe backend/tests/browser_e2e_suite.py`
