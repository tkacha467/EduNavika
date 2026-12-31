# EduNavika — SYNC-04 Data Persistence Report

- **Fresh migration:** Alembic upgraded disposable SQLite DB through all `25` revisions to `p1q2r3s4t5u6` (`2623.9 ms`).
- **Account creation & persistence across backend restart:** Registered Student A (`201`) and Student B (`201`), terminated backend process (PID `3080`), restarted backend (`3487.4 ms`), verified Student A login returned HTTP `200` with identical `user.id`.
- **Cross-account isolation:** Verified Student A received HTTP `403` on Student B's `/api/v1/adaptive/progress/{id_b}` and `/api/v1/adaptive/revision-plan/{id_b}`.
- **Clean workspace hygiene:** Confirmed `stray_root_db_exists: false` in `D:\EduNavika_Integration`.
