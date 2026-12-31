# EduNavika — SYNC-02R.4 Database Compatibility Report

## 1. Metadata & Alembic Revision Graph

| Metric | Verified Value |
|---|---|
| Alembic head(s) | `['n0c1d2e3f4a5']` (single linear head, no branches) |
| Total Alembic revisions | `24` |
| `Base.metadata` tables (default `import backend.app.models`) | `52` |
| `Base.metadata` tables (with explicit `import backend.app.models.syllabus_models`) | `55` |
| Missing from `backend/app/models/__init__.py` | `syllabus_versions`, `syllabus_units`, `syllabus_curriculum_mappings` |

## 2. Persistent Syllabus Model Compatibility (`syllabus_models.py`)

- Inherits `BaseModelMixin` (`String(36)` UUID PKs, timestamps) — compatible with both **SQLite** and **PostgreSQL**.
- Foreign keys:
  - `syllabus_units.version_id` -> `syllabus_versions.id` (`ON DELETE CASCADE`)
  - `syllabus_units.parent_unit_id` -> `syllabus_units.id` (`ON DELETE SET NULL`)
  - `syllabus_curriculum_mappings.syllabus_unit_id` -> `syllabus_units.id` (`ON DELETE CASCADE`)
  - `syllabus_curriculum_mappings.curriculum_topic_id` -> `topics.id` (`ON DELETE CASCADE`, nullable)
- Uses explicit `UniqueConstraint` and `Index` names (`uq_syllabus_version_identity`, `uq_syllabus_unit_identity`, `uq_syllabus_unit_curriculum_topic`, `ix_syllabus_versions_exam_year`, `ix_syllabus_units_version_subject`, `ix_syl_map_topic`, `ix_syl_map_status`).
- Does **not** alter `users`, `learning_events`, `topic_performances`, `revision_plans`, `auth_rate_limits`, or `exam_topics`.

## 3. Auth Rate-Limit Model Compatibility

- Incoming `backend/app/models/auth_models.py` already defines `AuthRateLimit.window_started_at` (`DateTime(timezone=True)`, `nullable=False`) and `UniqueConstraint("scope", "key", "window_started_at", name="uq_auth_rate_limit_window")`.
- Integrated `AuthenticationService.allow_auth_attempt()` writes `window_started_at=current_time` and SHA-256 hashed keys (`64` chars, fits `String(255)`). Fully compatible on both SQLite and PostgreSQL (`.with_for_update()` provides row locking on PG; SQLite relies on write serialization + unique constraint).

## 4. Required Schema Changes for SYNC-03

1. Import and re-export `SyllabusVersionRecord`, `SyllabusUnitRecord`, `SyllabusCurriculumMappingRecord` in `backend/app/models/__init__.py`.
2. Author a new Alembic migration revision branching cleanly from `n0c1d2e3f4a5` to create `syllabus_versions`, `syllabus_units`, and `syllabus_curriculum_mappings` with `render_as_batch=True` compatibility for SQLite.
3. Verify upgrade/downgrade parity on an isolated temp SQLite DB and PostgreSQL 17 before touching any staging/runtime DB.
4. **No migrations were executed against any protected database during SYNC-02R.4.**
