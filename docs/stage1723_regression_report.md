# EduNavika — Stage 1.7.23: Regression Report

- `pytest backend/tests/test_stage1_7_20_exam_asset_and_eligibility.py backend/tests/test_stage1_7_21_syllabus_mapping.py backend/tests/test_stage1_7_21a_persistent_syllabus.py backend/tests/test_stage1_7_22_pyq_reconstruction.py backend/tests/test_stage1_7_23_math_norm_and_handoff.py -q`: **`13 passed, 4 warnings in 4.82s`** (`0` failed, `0` skipped; `4` pre-existing FastAPI `@app.on_event` deprecation warnings).
- `ruff check backend/app/ingestion/pyq_reconstruction.py backend/tests/test_stage1_7_23_math_norm_and_handoff.py`: **`All checks passed!` (`0` errors)**.
- Protected DB checksums unchanged (`3/3 MATCH`).
