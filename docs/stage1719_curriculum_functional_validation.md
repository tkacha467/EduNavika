# EduNavika — Stage 1.7.19: Curriculum Functional Validation

**Date:** 2026-12-30 | **Status:** **WORKING (GENERAL mode)** / **BLOCKED (exam-filtered mode)**

- Active DB (`data/demo/edunavika_final_rc.db`) contains `8` Std 11–12 PCMB subjects, `100` DB chapters (`98` API-visible; 2 legacy `CHE11` chapters `ch=101, 106` excluded by `chapter_number < 90`), `528` topics, `13` volumes, `2,803` pages, `2,187` `learning_contents`, `1,701` `VERIFIED + BODY` eligible passages, and `5` preserved users.
- Owner manually confirmed subjects and chapters are visible in the live UI.
- `exam_topics = 0` causes `exam_code=JEE_MAIN/JEE_ADVANCED/NEET_UG` filtered hierarchy calls to return `0` subjects while `GENERAL` mode works completely.
- Real BM25 30-query evaluation remains `30/30 (100.0%)` top-1 scoped volume accuracy, `0/150` contamination, `0` section-role leakage.
- GUI browser automation was not executed in this headless shell; live UI confirmation comes from the owner's manual check.
