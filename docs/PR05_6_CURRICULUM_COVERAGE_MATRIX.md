# EduNavika — PR-05.6 Curriculum Coverage Matrix (Std 11–12 PCMB)

**Date:** 2026-12-28  
**Comparison Baseline:** PR-05.5 (`99` chapters, `464` topics in `data/edunavika_runtime.db`) + `data/ce3b_staging.db` (`13` volumes, `2,803` pages, `1,715` staged passages).

| Grade | Subject | Core Textbook PDFs Present? | Runtime Chapters | Runtime Topics | Runtime MCQs | Legacy `.jsonl` Chunks | Identified Issues |
| :---: | :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| 11 | Physics (`PHY11`) | **Yes** (`Part 1`, `Part 2`) | 13 | 69 | **`0`** | `0` | Clean numbered section topics |
| 11 | Chemistry (`CHE11`) | **Yes** (`Part 1`, `Part 2`) | 8 | 23 | **`0`** | `0` | OCR casing defects & exercise stems parsed as topics |
| 11 | Mathematics (`MAT11`) | **Yes** (1 duplicate copy outside `SCIENCE/`) | 14 | 41 | **`0`** | `0` | Chapter-level placeholder topics |
| 11 | Biology (`BIO11`) | **Yes** (`Std-11_Bilology_EnglishMedium.pdf`, typo) | 19 | 100 | **`0`** | `0` | Filename typo (`Bilology`) |
| 12 | Physics (`PHY12`) | **Yes** (`Part 1`, `Part 2`) | 13 | 75 | **`0`** | `0` | No runtime MCQs |
| 12 | Chemistry (`CHE12`) | **Yes** (`Part 1`, `Part 2`) | 10 | 83 | **`0`** | `0` | No runtime MCQs |
| 12 | Mathematics (`MAT12`) | **Yes** (`Part 1`, `Part 2`) | 13 | 19 | **`0`** | `0` | Sparse topic granularity (`19` topics / `13` chapters) |
| 12 | Biology (`BIO12`) | **Yes** (`185 MB`) | 9 | 54 | **`0`** | `0` | Very large PDF (`185,354,074` bytes) |

**Total Std 11–12 PCMB runtime MCQs:** **`0`** (all `146` runtime MCQs are retired Grade 10).  
**Legacy `.jsonl` chunk files (`data/processed/chunks/`):** All `3` belong to **Std 10** (`Maths`, `Science`, `First Flight`).
