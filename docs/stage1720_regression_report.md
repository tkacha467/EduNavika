# EduNavika — Stage 1.7.20: Regression Report

- `pytest backend/tests/test_stage1_7_20_exam_asset_and_eligibility.py -q`: **`3 passed, 4 warnings in 2.50s`** (`0` failed, `0` skipped)
- `ruff check backend/app/ingestion/exam_asset_registry.py backend/app/domain/question_eligibility.py backend/tests/test_stage1_7_20_exam_asset_and_eligibility.py`: **`All checks passed!` (`0` errors)**
- Registry determinism & idempotency verified (`r1 == r2`).
- Zero protected DB modifications.
