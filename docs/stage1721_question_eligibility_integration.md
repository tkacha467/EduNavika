# EduNavika — Stage 1.7.21: Question Eligibility Integration

- Extended `backend/app/domain/question_eligibility.py` with reusable `filter_eligible_questions(records, purpose, reviewer_authorized=False)`.
- Verified via `test_stage1_7_21_syllabus_mapping.py`: blocks `PENDING_LEGAL_REVIEW` (even with `publish_permission='APPROVED'`) and `QUARANTINED_MIXED_PROVENANCE` from `STUDENT_PRACTICE` and `SCORED_EXAM`, while allowing authorized `REVIEWER_INSPECTION`.
