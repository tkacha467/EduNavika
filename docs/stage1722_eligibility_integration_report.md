# EduNavika — Stage 1.7.22: Eligibility Integration Report

- Centralized policy: `backend/app/domain/question_eligibility.py` (`evaluate_question_eligibility` / `filter_eligible_questions`).
- All `602` existing runtime rows remain **`0` eligible** for `STUDENT_PRACTICE`, `SCORED_EXAM`, and `PUBLIC_REDISTRIBUTION` (`PENDING_LEGAL_REVIEW` + `UNVERIFIED_ANSWER_KEY` + quarantine gates active).
- Zero historical records deleted or promoted.
