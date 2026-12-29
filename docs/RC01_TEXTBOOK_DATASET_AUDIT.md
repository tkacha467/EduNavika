# EduNavika — RC-01 Textbook Dataset Audit (`data/ce3b_staging.db`)

**Date:** 2026-12-29 | **Mode:** Strictly Read-Only | **Total Core PDFs:** `13` (`2,803` pages; `1` duplicate `Std-11_Maths_EnglishMedium.pdf` outside `SCIENCE/`)

| Source Document | Staged Passages | First..Last Page | Distinct Pages | Short (`<50` chars) | Status |
| :--- | ---: | :---: | ---: | ---: | :--- |
| `Std-11_Bilology_EnglishMedium.pdf` | 131 | `16..265` | 131 | 1 | `REUSABLE_AFTER_VALIDATION` |
| `Std-11_Chemistry Part-1_English Medium.pdf` | 223 | `23..253` | 223 | 3 | `REUSABLE_AFTER_VALIDATION` |
| `Std-11_Chemistry Part-2_English Medium.pdf` | 76 | `12..109` | 76 | 1 | `REUSABLE_AFTER_VALIDATION` |
| `Std-11_Maths_EnglishMedium.pdf` | 243 | `46..375` | 243 | 0 | `REUSABLE_AFTER_VALIDATION` |
| `Std-11_Physics Part 1_English Medium.pdf` | 143 | `18..160` | 143 | 0 | `REUSABLE_AFTER_VALIDATION` |
| **`Std-11_Physics Part 2_English Medium.pdf`** | **`1`** | **`164..164`** | **`1`** | **`1`** | **`INCOMPLETE` (trailing-page truncation)** |
| `Std-12 Chemistry Part-2_EnglishMedium.pdf` | 129 | `17..164` | 129 | 2 | `REUSABLE_AFTER_VALIDATION` |
| `Std-12_Biology_EnglishMedium.pdf` | 220 | `15..240` | 220 | 1 | `REUSABLE_AFTER_VALIDATION` |
| `Std-12_Chemistry Part-1_EnglishMedium.pdf` | 124 | `19..154` | 124 | 0 | `REUSABLE_AFTER_VALIDATION` |
| `Std-12_Maths-Part1_EnglishMedium.pdf` | 187 | `30..236` | 187 | 2 | `REUSABLE_AFTER_VALIDATION` |
| **`Std-12_Maths-Part2_EnglishMedium.pdf`** | **`23`** | **`225..247`** | **`23`** | **`0`** | **`INCOMPLETE` (trailing-page truncation)** |
| `Std-12_Physics Part-1_English Medium.pdf` | 214 | `17..230` | 214 | 0 | `REUSABLE_AFTER_VALIDATION` |
| **`Std-12_Physics Part-2_English Medium.pdf`** | **`1`** | **`152..152`** | **`1`** | **`0`** | **`INCOMPLETE` (trailing-page truncation)** |

- **Totals:** `1,715` passages (`Grade 11: 817`, `Grade 12: 898`, `0` Grade 10), `0` orphaned passages, `254 / 464` topics covered (`45.3%` uncovered).
- **Proven vs. Hypothesis:** Proven that only trailing pages exist in `learning_contents`; *hypothesized* root cause is chapter/page-range overwrite during the CE3B batch run.
