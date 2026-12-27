# EduNavika — Windows Developer Troubleshooting Guide

## 1. Protected Historical Database (`edunavika.db`)
- **Symptom:** `RuntimeError: Migration aborted: target resolves to protected historical database 'edunavika.db'`
- **Fix:** Ensure `.env` and any shell session use `DATABASE_URL=sqlite:///./data/edunavika_runtime.db`. Never run Alembic or seed scripts against `edunavika.db`.

## 2. FAISS Native DLL Blocked (`_swigfaiss.pyd`)
- **Symptom:** `ImportError: DLL load failed while importing _swigfaiss: An Application Control policy has blocked this file.`
- **Behavior:** `backend/app/retrieval/vector_store/faiss_store.py` lazy-loads `faiss`, so `BM25Retriever`, `TextbookRAGService`, and curriculum workspace routes continue to work. Calling `FAISSStore(...)` raises a `RuntimeError` until an IT Application Control allowlist is granted for `.venv`.

## 3. PostgreSQL `psycopg` DLL Blocked (`psycopg-binary`)
- **Symptom:** `ImportError: no pq wrapper available` (`An Application Control policy has blocked this file` for `psycopg_binary`).
- **Fix:** Ensure PostgreSQL 17 (`C:\Program Files\PostgreSQL\17\bin`) is on `PATH` and set `$env:PSYCOPG_IMPL = "python"` so `psycopg` loads the signed official `libpq.dll`.

## 4. `pytest` Cache Permission Warning
- **Symptom:** `PytestCacheWarning: could not create cache path D:\EduNavika\.pytest_cache\v\cache`
- **Fix:** Run `pytest -p no:cacheprovider -q`.

## 5. Registration Returns `422 Standard 11 is not active`
- **Fix:** Seed canonical standards into the disposable runtime DB:
  ```powershell
  .\.venv\Scripts\python.exe backend/app/db/seed_canonical_curriculum.py --db-url sqlite:///./data/edunavika_runtime.db
  ```
