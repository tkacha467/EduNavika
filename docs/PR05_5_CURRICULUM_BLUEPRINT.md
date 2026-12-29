# EduNavika — PR-05.5 Curriculum Blueprint (Std 11–12 PCMB)

**Date:** 2026-12-28  
**Source of Truth (Read-Only):** `data/edunavika_runtime.db` (`99` chapters, `464` topics) and `data/ce3b_staging.db` (`13` volumes, `2,803` pages, `598` regions, `1,715` staged passages).

## 1. Verified Std 11–12 PCMB Subject Inventory

| Grade | Subject Code | Subject | Chapters | Topics | Observed Structure Quality |
| :---: | :--- | :--- | ---: | ---: | :--- |
| 11 | `PHY11` | Physics | 13 | 69 | Clean numbered section topics (e.g., `1.2`, `1.3`, `1.4`) |
| 11 | `CHE11` | Chemistry | 8 | 23 | **OCR/mapping noise present** (e.g., `'Some BaSic conceptS of chemiStry'`, exercise stems parsed as topics) |
| 11 | `MAT11` | Mathematics | 14 | 41 | Chapter-level placeholder topics (`Sets`, `Relations and Functions`) — lacks granular sub-sections |
| 11 | `BIO11` | Biology | 19 | 100 | Clean numbered section topics (e.g., `1.2`, `2.1`, `2.2`) |
| 12 | `PHY12` | Physics | 13 | 75 | Active runtime hierarchy verified |
| 12 | `CHE12` | Chemistry | 10 | 83 | Active runtime hierarchy verified |
| 12 | `MAT12` | Mathematics | 13 | 19 | Active runtime hierarchy verified |
| 12 | `BIO12` | Biology | 9 | 54 | Active runtime hierarchy verified |

## 2. Pilot-Selected Topics (Used in PR-05.5 Draft Bank)

| Subject | Ch. | Chapter Title (Exact Runtime Value) | Topic UUID | Topic Title (Exact Runtime Value) | Mapping Status |
| :--- | :---: | :--- | :--- | :--- | :--- |
| `PHY11` | 1 | `UNITS AND MEASUREMENTS` | `08356891-4923-4309-97c3-9ae0876a84ca` | `1.2 THE INTERNATIONAL SYSTEM OF UNITS` | Verified |
| `PHY11` | 1 | `UNITS AND MEASUREMENTS` | `ecf5b91d-e6b2-401e-be69-eb7b534be370` | `1.3 Significant figures` | Verified |
| `CHE11` | 1 | `Some BaSic conceptS of chemiStry` | `359fd960-a390-449f-b059-e4f4d3810df6` | `1.4 Uncertainty in m ea SU rement` | Verified ID (OCR casing noise flagged) |
| `MAT11` | 1 | `Sets` | `051ff157-33a3-4762-bba3-62b166bdc945` | `Sets` | Chapter-level placeholder |
| `MAT11` | 2 | `Relations and Functions` | `77f2dc97-3bef-4df8-b6bc-afb02a643aba` | `Relations and Functions` | Chapter-level placeholder |
| `BIO11` | 1 | `The Living World` | `50e3ed50-2e7b-498c-82a0-de094b52e43d` | `1.2 TAXONOMIC CATEGORIES` | Verified |
| `BIO11` | 2 | `Biological Classification` | `25877239-68f9-40a6-8d4d-0cdec500436d` | `2.1 KINGDOM MONERA` | Verified |

**No chapter names or topic UUIDs were invented.** Zero retired Grade 10 records were reused.
