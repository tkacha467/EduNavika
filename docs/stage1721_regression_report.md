# EduNavika — Stage 1.7.21: Regression Report

- `pytest backend/tests/test_stage1_7_20_exam_asset_and_eligibility.py backend/tests/test_stage1_7_21_syllabus_mapping.py -q`: **`6 passed, 4 warnings in 6.91s`** (`0` failed, `0` skipped; `4` pre-existing FastAPI `@app.on_event` deprecation warnings).
- `ruff check backend/app/domain/syllabus_mapping.py backend/app/domain/question_eligibility.py backend/tests/test_stage1_7_21_syllabus_mapping.py`: **`All checks passed!` (`0` errors)**.
- Protected DB checksums unchanged (`3/3 MATCH`).
