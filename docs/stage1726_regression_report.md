# EduNavika — Stage 1.7.26 Regression Report

- **Pytest (7 suites, 30 tests):** `30 passed, 4 warnings in 8.78s`
  - Suites: `test_stage1_7_26_retrieval_eval.py` (8 new tests; isolated unit-test mock used ONLY in `test_eligibility_and_cross_volume_filter_across_bm25_dense_hybrid`, clearly labeled), `test_stage1_7_25_glyph_recovery.py`, `test_stage1_7_20_exam_asset_and_eligibility.py`, `test_stage1_7_21_syllabus_mapping.py`, `test_stage1_7_21a_persistent_syllabus.py`, `test_stage1_7_22_pyq_reconstruction.py`, `test_stage1_7_23_math_norm_and_handoff.py`.
  - Warnings: 4 pre-existing FastAPI `@app.on_event` deprecation warnings.
- **Ruff:** `All checks passed!` on `backend/tests/test_stage1_7_26_retrieval_eval.py`.
- **Protected DBs:** All 6 SHA-256 checksums byte-identical before and after execution.
