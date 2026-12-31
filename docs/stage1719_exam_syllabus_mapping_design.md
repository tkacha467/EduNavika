# EduNavika — Stage 1.7.19: Examination Syllabus Mapping Design

**Date:** 2026-12-30 | **Current State:** `exam_topics = 0` in runtime, staging, and active dev DBs.

## Existing Schema (`exam_topics`)
Columns: `id`, `exam_code`, `topic_id`, `curriculum_role`, `inclusion_status`, `verification_status`, `created_at`.

## Recommended Versioned Mapping Extensions (Design Only — Not Applied)
- Add `syllabus_year` / `syllabus_version` (e.g., `NTA_2025`, `JEE_ADV_2025`, `NMC_2025`).
- Add `official_source_ref`, `mapping_confidence`, `reviewer_id`, `approved_at`.
- Support separate mappings for `JEE_MAIN`, `JEE_ADVANCED`, and `NEET_UG` (never assuming identical syllabi; enforcing PCM vs PCB subject eligibility).
- Support multi-concept questions via a join table (`question_concept_links`) referencing `curriculum_concepts.id`.
- **No mappings fabricated or inserted in this stage.**
