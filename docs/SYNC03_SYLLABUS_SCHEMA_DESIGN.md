# EduNavika — SYNC-03 Syllabus Schema Design

## 1. Registered ORM Models

Registered and re-exported in `backend/app/models/__init__.py` from `backend/app/models/syllabus_models.py`:

- `SyllabusVersionRecord` → table `syllabus_versions`
- `SyllabusUnitRecord` → table `syllabus_units`
- `SyllabusCurriculumMappingRecord` → table `syllabus_curriculum_mappings`

No existing tables (`users`, `learning_events`, `topic_performances`, `revision_plans`, `auth_rate_limits`, `exam_topics`, `topics`) were modified.

## 2. Schema & Integrity Guarantees

| Table | Primary Key | Foreign Keys | Unique Constraints | Indexes |
|---|---|---|---|---|
| `syllabus_versions` | `id` (`String(36)`) | None | `uq_syllabus_version_identity` (`exam_code`, `effective_year`, `version_label`) | `ix_syllabus_versions_exam_year` |
| `syllabus_units` | `id` (`String(36)`) | `version_id -> syllabus_versions.id` (`CASCADE`), `parent_unit_id -> syllabus_units.id` (`SET NULL`) | `uq_syllabus_unit_identity` (`version_id`, `official_subject`, `unit_title`, `topic_title`) | `ix_syllabus_units_version_id`, `ix_syllabus_units_version_subject` |
| `syllabus_curriculum_mappings` | `id` (`String(36)`) | `syllabus_unit_id -> syllabus_units.id` (`CASCADE`), `curriculum_topic_id -> topics.id` (`CASCADE`, nullable) | `uq_syllabus_unit_curriculum_topic` (`syllabus_unit_id`, `curriculum_topic_id`) | `ix_syllabus_curriculum_mappings_syllabus_unit_id`, `ix_syl_map_topic`, `ix_syl_map_status` |

## 3. Dialect Compatibility

- Uses standard SQLAlchemy `String`, `Integer`, `Text`, `DateTime(timezone=True)`, `ForeignKey`, `UniqueConstraint`, and `Index` types.
- Compatible with both **SQLite** (`render_as_batch=True`) and **PostgreSQL**.
