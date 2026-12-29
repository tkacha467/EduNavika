# EduNavika — RC-01 Dataset Reuse & Gap Analysis

**Date:** 2026-12-29

| Dataset / Asset | Status | RAG | Topic Nav | MCQ Practice | JEE/NEET CBT | PYQ Analytics | Decay ML | Dashboards |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `10` well-extracted Std 11–12 PDFs in `ce3b_staging.db` | `REUSABLE_AFTER_VALIDATION` | After rights | Yes | Needs MCQs | No | No | No | Partial |
| `3` truncated Part-2 PDFs in `ce3b_staging.db` | `INCOMPLETE` | **No** | Partial | No | No | No | No | No |
| `JEE_ADV` 2023–2025 rows (`402` rows) | `CORRUPTED` | No | No | No | **No** | **No** | No | No |
| `NEET_2021_M4` (`200` rows) | `REUSABLE_AFTER_VALIDATION` | No | Yes | After rights | After rights | After rights | No | Partial |
| `146` runtime `mcq_questions` (Grade 10) | `NOT_SUITABLE` | No | **No** | **No** | **No** | No | No | **No** |
| `8` PR-05.5 Std 11 PCMB drafts | `REUSABLE_AFTER_VALIDATION` | No | Yes | After review | No | No | No | No |
| Runtime `learning_events` (`0` rows) | `INCOMPLETE` (`BLOCKED`) | No | No | No | No | No | **No** | Empty state |

## Recommended Remediation Order (Do Not Start Until Reviewed)
1. Quarantine/re-extract `JEE_ADV` `2023`, `2024`, and `2025` (`P1` and `P2` separately) in a disposable clone with strict per-paper deduplication.
2. Re-extract the `3` trailing-page-truncated Part-2 textbooks into a disposable copy of `ce3b_staging.db`.
3. Clean `CHE11` OCR casing/exercise-stem topics and refine `MAT11`/`MAT12` granularity.
4. Subject-expert review & provenance clearance of `PR-05.5` drafts and expanded Std 11–12 PCMB bank.
5. Do **not** promote any retired Grade 10 MCQ, corrupted `JEE_ADV` row, or `UNVERIFIED` rights PDF into production.
