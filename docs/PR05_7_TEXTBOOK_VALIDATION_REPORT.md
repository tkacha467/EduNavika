# EduNavika — PR-05.7 Textbook PDF Validation Report

**Date:** 2026-12-28  
**Mode:** Strictly Read-Only (`pypdf`, zero OCR runs, zero extraction writes)  
**Total Core Std 11–12 PCMB Textbooks:** **`13`** (`2,803` total pages — exact match to `ce3b_staging.db.textbook_pages`)

| Relative Path | Std | Subject | Size (MB) | Pages | Sample Text (3-page probe) | PDF `title` | Rights Status |
| :--- | :---: | :--- | ---: | ---: | :---: | :--- | :--- |
| `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Bilology_EnglishMedium.pdf` | 11 | Biology | 38.2 | 266 | `3/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Chemistry Part-1_English Medium.pdf` | 11 | Chemistry | 12.3 | 254 | `3/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Chemistry Part-2_English Medium.pdf` | 11 | Chemistry | 4.0 | 110 | `3/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Maths_EnglishMedium.pdf` | 11 | Maths | 43.2 | 376 | `3/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 1_English Medium.pdf` | 11 | Physics | 9.5 | 186 | `3/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 2_English Medium.pdf` | 11 | Physics | 4.3 | 164 | `2/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12 Chemistry Part-2_EnglishMedium.pdf` | 12 | Chemistry | 11.0 | 164 | `2/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12_Biology_EnglishMedium.pdf` | 12 | Biology | 176.8 | 240 | `DEFERRED_LARGE_PDF` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12_Chemistry Part-1_EnglishMedium.pdf` | 12 | Chemistry | 13.6 | 172 | `2/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12_Maths-Part1_EnglishMedium.pdf` | 12 | Maths | 2.6 | 236 | `2/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12_Maths-Part2_EnglishMedium.pdf` | 12 | Maths | 3.1 | 248 | `2/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12_Physics Part-1_English Medium.pdf` | 12 | Physics | 7.1 | 235 | `2/3` | *(empty)* | `UNVERIFIED` |
| `GSEB-Dataset/STD-12th/SCIENCE/Std-12_Physics Part-2_English Medium.pdf` | 12 | Physics | 6.5 | 152 | `2/3` | *(empty)* | `UNVERIFIED` |

**Key findings:**
- `13/13` PDFs open without read errors; `0` corrupted headers observed.
- Every tested PDF has extractable text on sampled interior pages (`2/3`–`3/3`); `Std-12_Biology_EnglishMedium.pdf` (`176.8 MB`) was deferred from inline `pypdf` text extraction to stay fast and read-only.
- **Note:** PDF extraction readability does **not** establish OCR formula accuracy or licensing clearance. All `13` PDFs remain **`UNVERIFIED`** for redistribution/research reuse.
