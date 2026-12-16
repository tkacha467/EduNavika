# EduNavika — Database Integrity Incident & Controlled Logical Restoration Record (2026-12-16)

## 1. Incident Summary
- **Date:** 2026-12-16
- **Affected File:** `D:\EduNavika\edunavika.db` (protected historical baseline database)
- **Root Cause:** `backend/alembic.ini` (`sqlalchemy.url = sqlite:///./edunavika.db`) and `backend/app/core/config.py` (`DATABASE_URL` default `"sqlite:///./edunavika.db"`) caused `alembic -c backend/alembic.ini upgrade head` (and unconfigured `SessionLocal()` calls) without `DATABASE_URL` to target `edunavika.db` instead of `data/edunavika_runtime.db`.
- **Preserved Incident Snapshot:** `data/incident_recovery/edunavika_incident_20261216/` (`edunavika.db`, `edunavika.db-wal`, `edunavika.db-shm`).

## 2. Checksum & Revision Lineage
| Artifact | Size (bytes) | Alembic Revision | SHA-256 |
| --- | ---: | --- | --- |
| Original Historical Baseline (prior record) | 5,541,888 | `b2c3d4e5f6a7` | `FF2D36575122BDC1C90EE63390E3DBD8BA5A854EE30FF9EF56FBFAC8E226A3F0` |
| Incident Database Snapshot (`2026-12-16`) | 6,410,240 | `h4c5d6e7f8a9` | `68DAB75719DC72122B87E22F9977E513D0871DB4B6E0A5DE94FE85C8644340F2` |
| Recovery Source (`backups/c1_verified_backup_20261130.db`) | 5,541,888 | `b2c3d4e5f6a7` | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` |
| **Restored Historical Baseline (`edunavika.db`, `2026-12-16`)** | **5,541,888** | **`b2c3d4e5f6a7`** | **`993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`** |

## 3. Recovery Type & Known Limitations
- **Recovery Type:** **Controlled Logical Restoration** using SQLite `.backup()` API into a verified temporary candidate followed by quiescent same-volume atomic replacement (`os.replace`).
- **Known Limitation:** No local archive matches the original `FF2D3657...` byte checksum; therefore byte-for-byte physical page equivalence with the original file cannot be established. Logical equivalence is verified by `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = []`, revision `b2c3d4e5f6a7`, `28` tables, `87` indexes, and exact match on all 10 documented historical row counts (`users: 244`, `student_profiles: 243`, `teacher_profiles: 0`, `topics: 1129`, `questions: 272`, `mcq_questions: 80`, `learning_events: 820`, `topic_performances: 152`, `forgetting_signals: 10`, `revision_plans: 26`).

## 4. Permanent Safeguards Implemented
- `backend/app/core/db_guard.py`: `validate_migration_target` & `validate_writable_database_target` (rejects `edunavika.db` across relative/absolute/case/symlink aliases, `backups/`, and `data/incident_recovery/`; requires explicit target; masks credentials).
- `backend/alembic.ini` & `backend/alembic/env.py`: Fail-closed without explicit `DATABASE_URL` or `-x db_url=...`, and fails closed on conflicting target sources.
- `backend/app/core/config.py` & `backend/app/core/database.py`: Default `DATABASE_URL` moved to `sqlite:///./data/edunavika_runtime.db` with centralized `validate_writable_database_target` before `create_engine`.
