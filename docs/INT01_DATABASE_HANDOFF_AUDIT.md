# EduNavika — INT-01 Database Handoff Audit

**Inspected via isolated temporary copy** (original backup never opened in write mode; protected DBs in `D:\EduNavika` never opened).

| Attribute | Verified Value |
|---|---|
| Backup path | `D:\EduNavika_Sync_Backups\handoff_ce3b_staging_20261231.db` |
| Size | `33,206,272` bytes |
| SHA-256 | `eacbcbe7e0f425c741419e20bb123c8b3d8b49c8625bd50778d1f85fecf4aec2` (**matches expected**) |
| Alembic revision | `g3b4c5d6e7f8` (`43` tables) |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | `0` violations |
| Academic counts | `2` standards, `8` subjects, `100` chapters, `528` topics, `13` textbook volumes, `2,803` pages, `598` regions, `464` curriculum concepts, `2,187` learning contents, `0` MCQs |
| Personal / auth data | **`users: 0`, `auth_sessions: 0`, `learning_events: 0`** (academic-only; safe for approved secure handoff transfer) |
| Upgrade requirement | Disposable copy must be upgraded from `g3b4c5d6e7f8` → `p1q2r3s4t5u6` before unified runtime testing (never commit DB to Git) |
