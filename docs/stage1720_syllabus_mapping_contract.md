# EduNavika — Stage 1.7.20: Versioned Syllabus Mapping Contract (for Stage 1.7.21)

**Date:** 2026-12-30 | **Status:** Contract ready; active `exam_topics` NOT populated (`0` rows).

Required fields:
- `exam_code` (`JEE_MAIN` | `JEE_ADVANCED` | `NEET_UG`)
- `syllabus_version`, `effective_year`, `official_syllabus_asset_id`
- `standard_grade` (`11` | `12`), `subject_code`, `chapter_id`, `topic_id`, `concept_id`
- `inclusion_status` (`ACTIVE` | `EXCLUDED` | `PARTIAL` | `UNRESOLVED`)
- `mapping_method`, `mapping_confidence`, `reviewer_id`, `reviewer_decision`, `evidence_reference`

Guarantees:
- Separate PCM vs PCB eligibility; no assumption that JEE Main == JEE Advanced.
- Multi-concept question links via `question_concept_links`.
- No synthetic mappings fabricated just to populate exam-filtered UI.
