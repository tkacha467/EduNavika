# EduNavika — Stage 1.7.21A: Persistent Syllabus Schema Report

Implemented SQLite- & PostgreSQL-compatible SQLAlchemy ORM models in `backend/app/models/syllabus_models.py`:
- **`syllabus_versions`** (`SyllabusVersionRecord`): unique `(exam_code, effective_year, version_label)`, index `(exam_code, effective_year)`.
- **`syllabus_units`** (`SyllabusUnitRecord`): FK → `syllabus_versions.id` (`CASCADE`), self-FK `parent_unit_id`, unique `(version_id, official_subject, unit_title, topic_title)`.
- **`syllabus_curriculum_mappings`** (`SyllabusCurriculumMappingRecord`): FK → `syllabus_units.id` & `topics.id` (`CASCADE`), unique `(syllabus_unit_id, curriculum_topic_id)`, index `(inclusion_status, reviewer_status)`.

Existing `exam_topics` table preserved untouched for full backward compatibility.
