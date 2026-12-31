# EduNavika — Stage 1.7.20: JEE Advanced 2025 Provenance Repair

**Date:** 2026-12-30 | **Diagnosis:** **Case C — `MIXED PROVENANCE`**

- Stored paper row: `JEE_ADV_2025_P1_EN` (`963ac2f5-6f68-41e1-a7ac-5349423e06f9`) pointing to **`GSEB-Dataset\Dataset\Dataset\jee\2025_2_English.pdf`** (`Paper 2`, SHA-256 `BDC7E174...`).
- Stored question rows: **`144`** (`distinct_qnum = 43`; `0` verified answers).
- Content-match sample across `2025_1_English.pdf` (Paper 1, `31` pages, `%PDF-1.7`, SHA-256 `563A68EB...`) and `2025_2_English.pdf` (Paper 2, `21` pages, `%PDF-1.3`, SHA-256 `BDC7E174...`):
  - Paper 2-only match: `Q1 'A temperature difference can genera...'` (`in_P1=False, in_P2=True`).
  - Paper 1-only matches: `Q1 'The center of a disk of radius r an...'` (`in_P1=True, in_P2=False`), `Q1 'The heating of NH4NO2 at 60-70 C a...'` (`in_P1=True, in_P2=False`).
- **Action taken (clone-only on `scratch/stage1720_runtime_clone.db`):** All **`144`** rows quarantined: `REVIEW_REQUIRED` → **`QUARANTINED_MIXED_PROVENANCE`**, `eligibility_for_scoring='INELIGIBLE_QUARANTINED'`. Protected `data/edunavika_runtime.db` was **never modified**.
