# PR-03B.2C — Standard 10 Legacy Archival Readiness & Controlled Dry-Run

**Date:** 2026-12-24  
**Mode:** Strictly Read-Only on live databases; archival executed **ONLY** on a disposable clone created via the SQLite Backup API.  
**Verdict:** **`CLONE_DRY_RUN_PASS / BLOCKED_FOR_FULL_ISOLATION_UNTIL_QUERY_GUARDS_ADDED`**

**Machine-Readable Report:** [pr03b2c_archival_readiness.json](file:///D:/EduNavika/data/processed/reports/pr03b2c_archival_readiness.json)

---

## 1. Schema, Triggers & Foreign-Key Dependency Map (`data/edunavika_runtime.db`)

- **Alembic revision:** `n0c1d2e3f4a5`
- **SQLite triggers:** **`0`**
- **Foreign keys referencing `standards`, `subjects`, `chapters`, or `topics`:** **`28`** total across the schema.
- **Tables currently containing rows pointing to Standard 10 (`7` tables):**

| Child Table | Column → Parent | `ON DELETE` | Total Rows | Rows Pointing to Std 10 |
|---|---|---|---:|---:|
| `subjects` | `standard_id → standards` | `CASCADE` | 17 | **9** |
| `chapters` | `subject_id → subjects` | `CASCADE` | 137 | **38** |
| `topics` | `chapter_id → chapters` | `CASCADE` | 511 | **47** |
| `learning_contents` | `topic_id → topics` | `CASCADE` | 473 | **473** |
| `mcq_questions` | `topic_id → topics` | `CASCADE` | 146 | **146** |
| `student_profiles` | `standard_id → standards` | `SET NULL` | 3 | **2** |
| `longitudinal_cycles` | `topic_id → topics` | `CASCADE` | 1 | **1** |

*(WARNING: Never hard-delete Standard 10 `standards`/`subjects`/`chapters`/`topics` — `CASCADE` FKs would wipe `473` `learning_contents`, `146` `mcq_questions`, and `1` `longitudinal_cycles` row.)*

---

## 2. Critical Discovery: WAL-Mode Backup Hazard

- `D:\EduNavika\data\edunavika_runtime.db` is running in **WAL mode** with active sidecar files:
  - `edunavika_runtime.db`: `5,574,656` bytes (`23-12-2026 17:37:53`)
  - `edunavika_runtime.db-wal`: **`111,272` bytes** (`23-12-2026 17:43:12`)
  - `edunavika_runtime.db-shm`: `32,768` bytes (`24-12-2026 12:07:50`)
- Using `shutil.copy2` on the `.db` file alone **silently dropped `1` `longitudinal_cycles` row and `5` `longitudinal_round_records` rows** (`historical_dependent_records_unchanged_exact_sha256: false`).
- Switching to the **SQLite Backup API (`sqlite3.Connection.backup()`)** preserved **100%** of rows (`historical_dependent_records_unchanged_exact_sha256: true`).
- **Rule for live archival:** ALWAYS stop writers and back up via `sqlite3.Connection.backup()` (never raw file copy).

---

## 3. Is `is_active = 0` Alone Sufficient? **NO.** (Endpoint / Query-Level Evidence)

A bounded scan of `backend/app/api/v1/endpoints/` and `backend/app/services/` found **direct ID/list queries on `Standard`, `Subject`, `Chapter`, and `Topic` that do NOT filter `is_active == True` or `grade_number.in_((11, 12))`**:
- **`backend/app/api/v1/endpoints/curriculum.py`:** lines `65, 83, 95, 108, 124, 144, 156, 172, 186, 195, 347, 353, 356, 374, 375, 397, 400, 652, 655, 660` (direct by-ID lookups return archived Std 10 rows unless guarded).
- **`backend/app/api/v1/endpoints/content.py`:** lines `33, 57, 77` (no `is_active` check on `Topic`).
- **`backend/app/api/v1/endpoints/exams.py`:** lines `144, 186, 189, 427, 430, 431, 565` (direct `Topic`/`Chapter`/`Subject` lookups without `is_active`).
- **`backend/app/api/v1/endpoints/competitive.py:204`**, **`forgetting_signals.py:45`**, **`learning_events.py:36`**.
- **`backend/app/services/topic_resolver.py:76–207`:** contains **hardcoded Standard 10 UUIDs** (lines `105–151`) and unscoped `db.query(Topic).all()` / `db.query(Chapter).all()`.
- **`backend/app/services/teacher_intervention_service.py:98, 411–651`:** direct `Topic`/`Chapter` lookups without `is_active`.

**Conclusion:** Setting `is_active = 0` on Standard 10 **safely hides it from filtered catalog/RAG/profile queries**, but does **not** by itself achieve complete isolation until those direct by-ID and `topic_resolver.py` queries enforce `is_active == True` + `ProductScopePolicy.is_supported_grade(...)`.

---

## 4. Backup-First Archival Transaction & Rollback Plan

**Preconditions (halt if any fail):**
1. Zero active `python`/`uvicorn`/`sqlite` writers.
2. Consistent backup created via `sqlite3.Connection.backup()`, verified `PRAGMA integrity_check = ok`, `0` FK errors, and exact table row-content hash parity vs live DB.
3. `alembic_version == 'n0c1d2e3f4a5'`.
4. Exact expected active Std 10 counts: `standards=1`, `subjects=9`, `chapters=38`, `topics=47`.

**Transaction (dry-run verified):**
```sql
BEGIN IMMEDIATE;
UPDATE standards SET is_active=0 WHERE grade_number=10 AND is_active=1;        -- expect 1
UPDATE subjects  SET is_active=0 WHERE standard_id IN (SELECT id FROM standards WHERE grade_number=10) AND is_active=1; -- expect 9
UPDATE chapters  SET is_active=0 WHERE subject_id IN (SELECT id FROM subjects WHERE standard_id IN (SELECT id FROM standards WHERE grade_number=10)) AND is_active=1; -- expect 38
UPDATE topics    SET is_active=0 WHERE chapter_id IN (SELECT id FROM chapters WHERE subject_id IN (SELECT id FROM subjects WHERE standard_id IN (SELECT id FROM standards WHERE grade_number=10))) AND is_active=1; -- expect 47
COMMIT;
```

**Rollback (exact inverse, verified on clone):**
```sql
BEGIN IMMEDIATE;
UPDATE standards SET is_active=1 WHERE grade_number=10 AND is_active=0;
UPDATE subjects  SET is_active=1 WHERE standard_id IN (SELECT id FROM standards WHERE grade_number=10) AND is_active=0;
UPDATE chapters  SET is_active=1 WHERE subject_id IN (SELECT id FROM subjects WHERE standard_id IN (SELECT id FROM standards WHERE grade_number=10)) AND is_active=0;
UPDATE topics    SET is_active=1 WHERE chapter_id IN (SELECT id FROM chapters WHERE subject_id IN (SELECT id FROM subjects WHERE standard_id IN (SELECT id FROM standards WHERE grade_number=10))) AND is_active=0;
COMMIT;
```

---

## 5. Disposable Clone Dry-Run Results (via SQLite Backup API)

| Check | Result |
|---|---|
| Archived rows (`is_active` `1 → 0`) | `standards: 1`, `subjects: 9`, `chapters: 38`, `topics: 47` |
| Restored rows (`is_active` `0 → 1`) | `standards: 1`, `subjects: 9`, `chapters: 38`, `topics: 47` (`reversible_exact_match: true`) |
| `PRAGMA integrity_check` | **`ok`** |
| `PRAGMA foreign_key_check` | **`[]` (`0` errors)** |
| Std 11–12 hierarchy & content SHA-256 unchanged | **`true`** |
| Historical dependent records SHA-256 unchanged (`learning_contents`, `mcq_questions`, `longitudinal_cycles`, `longitudinal_round_records`, `student_profiles`) | **`true`** |

---

## 6. Unresolved Risks / Blockers Before Live Archival
1. **Direct by-ID endpoints & `topic_resolver.py`** lack `is_active == True` / `SUPPORTED_GRADES` checks (see Section 3).
2. **`2` active `student_profiles`** still point to Standard 10 (must remain intact until explicit profile correction via `POST /api/v1/auth/profile/standard`).
3. **`1` `longitudinal_cycles` row** points to a Standard 10 topic (preserved intact; never delete).
4. **Live archival MUST use `sqlite3.Connection.backup()`** to avoid dropping WAL frames.

## 7. Live Database Checksums (Verified Unchanged)
- [edunavika.db](file:///D:/EduNavika/edunavika.db): `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- [edunavika_runtime.db](file:///D:/EduNavika/data/edunavika_runtime.db): `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
