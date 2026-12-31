# EduNavika — Stage 1.7.22: Regression Report

- `pytest backend/tests/test_stage1_7_20_exam_asset_and_eligibility.py backend/tests/test_stage1_7_21_syllabus_mapping.py backend/tests/test_stage1_7_21a_persistent_syllabus.py -q`: **`9 passed, 4 warnings`** (`0` failed).
- `pytest backend/tests/test_stage1_7_22_pyq_reconstruction.py -q` (after `normalize_question_text` punctuation→space fix): **`2 passed, 4 warnings in 2.26s`** (`0` failed).
- Combined Stage 1.7.20–1.7.22 total: **`11 passed, 0 failed`** (`4` pre-existing FastAPI `@app.on_event` deprecation warnings).
- `ruff check backend/app/ingestion/pyq_reconstruction.py backend/tests/test_stage1_7_22_pyq_reconstruction.py`: **`All checks passed!` (`0` errors)**.
