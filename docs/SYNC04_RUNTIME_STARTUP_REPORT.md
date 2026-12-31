# EduNavika — SYNC-04 Runtime Startup Report

- **Ports:** Backend `127.0.0.1:8017` | Frontend `127.0.0.1:3017`
- **Database:** Isolated temp SQLite (`sync04_disposable.db`), migrated through all 25 Alembic revisions to `p1q2r3s4t5u6` (`2623.9 ms`).
- **Backend ready time:** `3395.3 ms` (PID `3080`; restart ready time: `3487.4 ms`).
- **Frontend Vite ready time:** `2054.0 ms` (PID `11696`).
- **OpenAPI:** `GET /api/v1/openapi.json` → HTTP `200`, `156` routes (`11.15 ms`).
- **Stray root `edunavika.db`:** `False` (cleaned stray `0`-byte file created by earlier `test_database_isolation.py` run).
- **Cleanup:** Both child processes terminated cleanly after validation; zero orphaned servers.
