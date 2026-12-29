# EduNavika — RC-01 Corpus Integrity Report (`data/ce3b_staging.db`)

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only

## Verified Volume Registration
All **`13`** Std 11–12 PCMB textbook volumes are registered with exact PDF page counts (`2,803` total pages).

## Confirmed Trailing-Page Truncation Defect (3 Part-2 Volumes)
| Source Document | PDF Pages | Staged Passages | Observed Page(s) & Sample | Severity |
| :--- | ---: | ---: | :--- | :---: |
| `Std-11_Physics Part 2_English Medium.pdf` | 164 | **`1`** | Page `164` only (`5` chars: `'W aves (p. 164)'`) | **CRITICAL (Confirmed)** |
| `Std-12_Physics Part-2_English Medium.pdf` | 152 | **`1`** | Page `152` only (`9,602` chars) | **CRITICAL (Confirmed)** |
| `Std-12_Maths-Part2_EnglishMedium.pdf` | 248 | **`23`** | Pages `225–248` only (missing pp. `1–224`) | **HIGH (Confirmed)** |

**Recommended Resolution:** Trace chapter-boundary / upsert overwrite behavior in `backend/app/ingestion/batch_staging_service.py` and re-extract those `3` volumes into a **disposable clone** of `ce3b_staging.db`.  
**Acceptance Criteria:** Passage counts span pages `1..N` across every chapter, `0` empty passages, `integrity_check = ok`, `0` FK violations.
