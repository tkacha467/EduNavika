# EduNavika — SYNC-03 SQLite Validation Report

Executed on an isolated temporary SQLite database (`tempfile.TemporaryDirectory`) using `D:\EduNavika_Integration\.venv\Scripts\python.exe`.

| Check | Result |
|---|---|
| `alembic heads` | `p1q2r3s4t5u6 (head)` (single linear head) |
| Fresh DB upgrade to previous head `n0c1d2e3f4a5` | PASS (`53` tables, `0` syllabus tables) |
| Upgrade `n0c1d2e3f4a5` → `p1q2r3s4t5u6` | PASS (`syllabus_versions`, `syllabus_units`, `syllabus_curriculum_mappings` created) |
| Syllabus CRUD insert | PASS |
| Duplicate mapping prevention (`uq_syllabus_unit_curriculum_topic`) | PASS (`IntegrityError` raised, cleanly rolled back) |
| Foreign-key enforcement (`PRAGMA foreign_keys=ON`) | PASS (`IntegrityError` raised, cleanly rolled back) |
| User preservation across upgrade | PASS |
| Downgrade `p1q2r3s4t5u6` → `n0c1d2e3f4a5` & user preservation | PASS (`0` syllabus tables, user count `1`) |
| Re-upgrade `n0c1d2e3f4a5` → `p1q2r3s4t5u6` & user preservation | PASS (`3` syllabus tables restored, user count `1`) |

**Overall SQLite Rehearsal Verdict:** `PASS`
