# EduNavika — Stage 1.7.21: Examination API Validation Report

- `GENERAL` mode (`/api/v1/curriculum/hierarchy?grade=11|12`) remains fully functional (`4` subjects / `53` chapters Std 11, `4` subjects / `45` chapters Std 12).
- Exam-filtered mode (`exam_code=JEE_MAIN|JEE_ADVANCED|NEET_UG`) continues to fail closed (`0` subjects) while `exam_topics` is empty — no silent fallback to unfiltered curriculum.
