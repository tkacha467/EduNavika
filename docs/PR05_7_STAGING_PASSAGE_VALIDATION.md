# EduNavika — PR-05.7 Staging Passage Validation (`data/ce3b_staging.db`)

**Date:** 2026-12-28  
**Mode:** Strictly Read-Only SQLite Inspection

## 1. Integrity & Quality Metrics
| Check | Observed Value |
| :--- | :--- |
| `PRAGMA integrity_check` | **`ok`** |
| `PRAGMA foreign_key_check` | **`0` violations** |
| Total `learning_contents` passages | **`1,715`** |
| Grade distribution | **`Grade 11: 817`, `Grade 12: 898`** (**`0` Grade 10 mixed in**) |
| Empty passages | **`0`** |
| Short passages (`< 50` chars) | **`11`** |
| Missing `source_document` | **`0`** |
| Missing/invalid `source_page` | **`0`** |
| Missing `topic_id` | **`0`** |
| Exact duplicate normalized passages (extra copies) | **`4`** |
| Unique `source_document` values | **`13`** |

## 2. Severe Under-Extraction Anomaly by Volume
| Source Document | Staged Passages | PDF Pages | Status |
| :--- | ---: | ---: | :--- |
| `Std-11_Maths_EnglishMedium.pdf` | 243 | 376 | Populated |
| `Std-11_Chemistry Part-1_English Medium.pdf` | 223 | 254 | Populated |
| `Std-12_Biology_EnglishMedium.pdf` | 220 | 240 | Populated |
| `Std-12_Physics Part-1_English Medium.pdf` | 214 | 235 | Populated |
| `Std-12_Maths-Part1_EnglishMedium.pdf` | 187 | 236 | Populated |
| `Std-11_Physics Part 1_English Medium.pdf` | 143 | 186 | Populated |
| `Std-11_Bilology_EnglishMedium.pdf` | 131 | 266 | Populated (typo in filename) |
| `Std-12 Chemistry Part-2_EnglishMedium.pdf` | 129 | 164 | Populated |
| `Std-12_Chemistry Part-1_EnglishMedium.pdf` | 124 | 172 | Populated |
| `Std-11_Chemistry Part-2_English Medium.pdf` | 76 | 110 | Moderate |
| **`Std-12_Maths-Part2_EnglishMedium.pdf`** | **`23`** | 248 | **Under-extracted** |
| **`Std-11_Physics Part 2_English Medium.pdf`** | **`1`** | 164 | **Critically under-extracted** |
| **`Std-12_Physics Part-2_English Medium.pdf`** | **`1`** | 152 | **Critically under-extracted** |

All `1,715` staged passages remain **staging-only** (not promoted to `edunavika_runtime.db`; rights **`UNVERIFIED`**).
