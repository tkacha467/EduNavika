# EduNavika — Stage 1.7.24 Regression Report

**Branch:** `feat/isha-curriculum-intelligence`
**Date:** 2026-12-30

## 1. Pytest Results

Command:
```text
D:\EduNavika\.venv\Scripts\python.exe -m pytest backend/tests/test_phase_ce2_batch2_batch3_pilot.py backend/tests/test_stage1_7_20_exam_asset_and_eligibility.py backend/tests/test_stage1_7_21_syllabus_mapping.py backend/tests/test_stage1_7_21a_persistent_syllabus.py backend/tests/test_stage1_7_22_pyq_reconstruction.py backend/tests/test_stage1_7_23_math_norm_and_handoff.py -q
```

Result:
- **Outcome:** `15 passed, 4 warnings in 36.55s` (exit code `0`)
- **Warnings:** 4 pre-existing FastAPI `@app.on_event` deprecation warnings (`backend/app/main.py:48`, `backend/app/main.py:72`, and 2 from `fastapi/applications.py:4745`).

## 2. Ruff Static Analysis

Command:
```text
D:\EduNavika\.venv\Scripts\ruff.exe check backend/app/ingestion/pyq_reconstruction.py backend/tests/test_stage1_7_23_math_norm_and_handoff.py
```

Result:
- **Outcome:** `All checks passed!` (exit code `0`)

## 3. Database Integrity Verification

All 5 checked SQLite databases/artifacts retained their exact verified SHA-256 checksums (zero writes during Stage 1.7.24):

| Path | SHA-256 |
|---|---|
| `D:\EduNavika\edunavika.db` | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` |
| `D:\EduNavika\data\edunavika_runtime.db` | `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` |
| `D:\EduNavika\data\ce3b_staging.db` | `CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15` |
| `D:\EduNavika\artifacts\handoff\isha_stage1723\ce3b_staging_handoff.db` | `EACBCBE7E0F425C741419E20BB123C8B3D8B49C8625BD50778D1F85FECF4AEC2` |
| `D:\EduNavika\data\demo\edunavika_final_rc.db` | `96307E67DBF545AE0AA8F1E91F6C06CE1B62A0884F42518059063FDF455334C6` |
