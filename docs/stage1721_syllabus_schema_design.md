# EduNavika — Stage 1.7.21: Versioned Syllabus Schema Design

Implemented in `backend/app/domain/syllabus_mapping.py`:
- `SyllabusVersion` (deterministic `sylver_*` ID, `exam_code`, `effective_year`, `version_label`, `source_asset_id`, `issuing_authority`, `verification_status`, `lifecycle_status`).
- `SyllabusUnit` (deterministic `sylunit_*` ID, `version_id`, `official_subject`, `unit_title`, `topic_title`, `source_page`, `evidence_ref`, `parent_unit_id`).
- `CurriculumMapping` (`EXACT_MATCH`, `PARTIAL_MATCH`, `BROADER_THAN_CURRICULUM_TOPIC`, `NARROWER_THAN_CURRICULUM_TOPIC`, `PREREQUISITE`, `OUT_OF_SCOPE`, `UNRESOLVED`; `reviewer_status='PENDING'`).
- Strict subject boundaries: `JEE_MAIN`/`JEE_ADVANCED` = PCM only; `NEET_UG` = PCB only.
