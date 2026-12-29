# EduNavika — PR-05.6 JEE & NEET Asset Audit

**Date:** 2026-12-28  
**Mode:** Strictly Read-Only

## 1. Local PDF Inventory (Strictly Separated by Examination)

| Exam | PDF Count | Year Range | Papers / Languages | Gaps / Anomalies |
| :--- | ---: | :--- | :--- | :--- |
| **JEE Main** | **`0`** | None | None | **Completely absent locally** |
| **JEE Advanced** | **`52`** | `2007`–`2025` | Paper 1 & Paper 2 each year; `2007`–`2018` single-file, `2019`–`2025` English + Hindi | Verify whether official answer keys are bundled inside or separate |
| **NEET UG** | **`12`** | `2013`–`2024` | `2013`, `2014`, `2016` (`neet-2016.pdf` & `neet2-2016.pdf`), `2017`–`2022`, `neet-023.pdf` (typo for 2023), `2024` | Missing `2015`, `2025`, `2026`; `neet-023.pdf` filename typo |

## 2. Runtime Database PYQ Records (`data/edunavika_runtime.db`, Read-Only)
- `examinations`: **`2`** (`NEET_UG`, `JEE_ADVANCED`) — **`0` `JEE_MAIN`**.
- `exam_papers`: **`4`** (`total_questions` sum below):
  - `NEET_2021_M4` (`NEET_UG`, `2021`, `200` Qs) → `neet-2021.pdf`
  - `JEE_ADV_2023_P1_EN` (`JEE_ADVANCED`, `2023`, `51` Qs) → `2023_1_English.pdf`
  - `JEE_ADV_2024_P1_EN` (`JEE_ADVANCED`, `2024`, `51` Qs) → `2024_1_English.pdf`
  - **`JEE_ADV_2025_P1_EN` (`JEE_ADVANCED`, `2025`, `48` Qs) → `2025_2_English.pdf` ⚠️ MISMATCH:** Paper 1 identifier points to the **Paper 2** PDF!
- `questions`: **`602`** | `question_options`: **`1,818`** | `question_verification_logs`: **`254`**.

## 3. Critical Note on Retention Research
JEE/NEET papers support practice, mock CBT, and curriculum mapping — they are **NOT** longitudinal learner interaction datasets and **cannot** validate knowledge-decay ML models.
