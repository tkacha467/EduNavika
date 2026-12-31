# EduNavika — Stage 1.7.25 Regression Report

- **Pytest (6 suites, 22 tests):** `22 passed, 4 warnings in 9.12s`
  - Suites: `test_stage1_7_25_glyph_recovery.py` (9 new tests), `test_stage1_7_20_exam_asset_and_eligibility.py`, `test_stage1_7_21_syllabus_mapping.py`, `test_stage1_7_21a_persistent_syllabus.py`, `test_stage1_7_22_pyq_reconstruction.py`, `test_stage1_7_23_math_norm_and_handoff.py`.
  - Warnings: 4 pre-existing FastAPI `@app.on_event` deprecation warnings.
- **Ruff:** `All checks passed!` on `backend/app/ingestion/glyph_recovery.py` and `backend/tests/test_stage1_7_25_glyph_recovery.py`.
