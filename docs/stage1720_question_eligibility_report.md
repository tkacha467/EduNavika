# EduNavika — Stage 1.7.20: Question Eligibility & Quarantine Report

**Date:** 2026-12-30 | **Module:** `backend/app/domain/question_eligibility.py`

- Five separate purposes enforced fail-closed: `INTERNAL_RESEARCH`, `REVIEWER_INSPECTION`, `STUDENT_PRACTICE`, `SCORED_EXAM`, `PUBLIC_REDISTRIBUTION`.
- **Critical rights bug closed:** `187` legacy `NEET_2021_M4` rows had `rights_status='PENDING_LEGAL_REVIEW'` while `publish_permission='APPROVED'` and `eligibility_for_scoring='ELIGIBLE_FOR_SCORING'`. The centralized policy blocks them with `PENDING_RIGHTS_REVIEW:PENDING_LEGAL_REVIEW`.
- **Evaluation across all `602` rows (disposable clone):**
  - `INTERNAL_RESEARCH`: `602`
  - `STUDENT_PRACTICE`: **`0`**
  - `SCORED_EXAM`: **`0`**
  - `PUBLIC_REDISTRIBUTION`: **`0`**
- Supports `SCQ`, `MCQ`, `MULTIPLE_CORRECT`, `NUMERICAL`, and `MATCHING` without flattening question structures.
