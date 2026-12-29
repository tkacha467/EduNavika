# EduNavika — RC-01 Stage 1.1 Dataset Master Inventory

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only (zero DB writes, zero source edits, zero OCR, zero model training, zero commits/pushes)

## Executive Summary
Across `D:\EduNavika`, **`1,086`** project-wide files exist (`92` unique PDFs in `GSEB-Dataset/`). While the **13 core Std 11–12 PCMB textbook PDFs** are readable (`2,803` pages), forensic inspection uncovered **two major data-integrity defects** blocking immediate reuse:
1. **ALL 3 JEE Advanced `exam_papers` rows (`2023`, `2024`, `2025`) are corrupted with `2.5x–3x` over-extraction** (`128`/`130`/`144` rows vs `51`/`51`/`48` declared); `JEE_ADV_2025_P1_EN` mixes Paper 1 (`75` stems) & Paper 2 (`16` stems) with `144/144` missing `correct_answer_raw`.
2. **All 3 Part-2 textbooks in `data/ce3b_staging.db` are truncated to trailing pages** (`Std-11 Physics P2`: p. `164` only; `Std-12 Physics P2`: p. `152` only; `Std-12 Maths P2`: pp. `225–247` only), leaving `210 / 464` topics (`45.3%`) with zero staged passages.
3. **Zero usable longitudinal ML data exists** (`0` `learning_events`, `0` `topic_performances`, `0` `intervention_exposures`).

## Detailed Reports
1. [RC01_TEXTBOOK_DATASET_AUDIT.md](file:///D:/EduNavika/docs/RC01_TEXTBOOK_DATASET_AUDIT.md)
2. [RC01_EXAM_DATASET_AUDIT.md](file:///D:/EduNavika/docs/RC01_EXAM_DATASET_AUDIT.md)
3. [RC01_QUESTION_BANK_AUDIT.md](file:///D:/EduNavika/docs/RC01_QUESTION_BANK_AUDIT.md)
4. [RC01_DATA_LINEAGE_AND_CURRICULUM_MAPPING.md](file:///D:/EduNavika/docs/RC01_DATA_LINEAGE_AND_CURRICULUM_MAPPING.md)
5. [RC01_ML_DATA_READINESS_AUDIT.md](file:///D:/EduNavika/docs/RC01_ML_DATA_READINESS_AUDIT.md)
6. [RC01_DATASET_REUSE_AND_GAP_ANALYSIS.md](file:///D:/EduNavika/docs/RC01_DATASET_REUSE_AND_GAP_ANALYSIS.md)

## Protected Asset Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
