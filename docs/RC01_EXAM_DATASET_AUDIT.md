# EduNavika — RC-01 Exam Dataset Audit

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only

## 1. Local PDFs
- **JEE Main:** **`0`** PDFs, **`0`** DB rows (**`NOT_SUITABLE / MISSING`**).
- **JEE Advanced:** **`52/52`** readable PDFs (`2007–2025`, Paper 1 & 2, EN+HI `2019–2025`). Rights: **`UNVERIFIED`**.
- **NEET UG:** **`12`** PDFs (`5/12` text p.1, `7/12` OCR-needed, `3/12` `aglasem.com` branding, `neet-2020.pdf` missing `3` pages `[21/24]`). Rights: **`UNVERIFIED`**.

## 2. Runtime `questions` Table Forensic Audit (`602` total rows)
| Paper Identifier | Declared | Actual Stored | Unmapped `topic_id` | Scoring Eligible | Rights Cleared | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `JEE_ADV_2023_P1_EN` | `51` | **`128`** | `0` | `0` | `0` | **`CORRUPTED` (2.5x over-extraction)** |
| `JEE_ADV_2024_P1_EN` | `51` | **`130`** | `0` | `0` | `0` | **`CORRUPTED` (2.5x over-extraction)** |
| **`JEE_ADV_2025_P1_EN`** | **`48`** | **`144`** | `0` | `0` | `0` | **`CORRUPTED` (3x + mixed P1/P2 + missing keys)** |
| `NEET_2021_M4` | `200` | `200` | `0` | `0` | `0` | `REUSABLE_AFTER_VALIDATION` |

## 3. `JEE_ADV_2025_P1_EN` Forensic Breakdown (`144` rows)
- **Linked PDF:** `2025_2_English.pdf` (actual header: **Paper 2!**)
- **Unique normalized stems:** **`122`** (`22` duplicate stems) | **Unique `content_hash`:** `144` | **Unique `paper_question_number`:** **`43`**
- **Stem-to-PDF match (`122` unique stems):** `P1_only = 75`, `P2_only = 16`, `both = 15`, `neither = 16`
- **`correct_answer_raw` missing:** **`144 / 144` (100%!)**
- **Status columns:** `answer_verification_status = {'UNVERIFIED': 144}`, `rights_status = {'PENDING_LEGAL_REVIEW': 144}`, `quarantine_status = {'REVIEW_REQUIRED': 144}`, `verification_status = {'EXTRACTED': 144}`.
