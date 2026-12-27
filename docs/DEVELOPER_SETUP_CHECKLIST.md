# EduNavika — Developer Setup Checklist

## Completed
- [x] Verify repository root (`D:\EduNavika`), remote, and pull `feat/longitudinal-assessment-engine` (`6d7915d`)
- [x] Preserve `MD's/` and protected `edunavika.db` (`SHA-256`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`)
- [x] Configure `.env` (`ENV=development`, `DATABASE_URL=sqlite:///./data/edunavika_runtime.db`, 64-char hex `SECRET_KEY`)
- [x] Migrate `data/edunavika_runtime.db` to `n0c1d2e3f4a5` (`53` tables, `integrity_check=ok`) and seed canonical Standards 11–12
- [x] Implement lazy `faiss` import in `backend/app/retrieval/vector_store/faiss_store.py`
- [x] Fix Grade 11/12 dashboard `curriculum/hierarchy` request (`resolveActiveGrade`) and verify `GET /api/v1/curriculum/hierarchy?grade=11` returns `200 OK` with `0` console errors
- [x] Fix `test_pr03b2a_disposable_clone_non_destructive_archival_dry_run` using isolated temporary SQLite fixture (`8/8` PR-03 tests pass)
- [x] Pass all frontend checks (`npm run typecheck`, `npm test` `82/82`, `npm run build`)
- [x] Verify `PostgreSQL 17.12-4` service running (`127.0.0.1:5432`) and `llama_cpp 0.3.36` local GGUF inference

## Pending / Optional
- [ ] Add `C:\Program Files\PostgreSQL\17\bin` to Windows `PATH` and set `PSYCOPG_IMPL=python` if using PostgreSQL 17 locally
- [ ] Update pre-existing Std 10-era backend test fixtures and `377` baseline Ruff issues in a dedicated cleanup PR

## Blocked
- [ ] `faiss-cpu` (`_swigfaiss.pyd`) blocked by Windows Application Control policy (requires IT allowlist for `.venv` if dense FAISS search is needed)
