# EduNavika — PR-05.6 Existing Dataset Inventory

**Date:** 2026-12-28  
**Mode:** Strictly Read-Only (zero file modifications, zero OCR runs, zero DB writes, zero archive extractions)  
**Machine-readable inventory:** [PR05_6_ASSET_INVENTORY.csv](file:///D:/EduNavika/docs/PR05_6_ASSET_INVENTORY.csv)

## 1. Inspected Top-Level Directories
| Directory | Present? |
| :--- | :---: |
| `data/` | **YES** (`672` files excluding `__MACOSX` / `._*`) |
| `GSEB-Dataset/` | **YES** (`95` files excluding `__MACOSX` / `._*`) |
| `datasets/` | Not found |
| `Dataset/` | Not found (exists nested inside `GSEB-Dataset/Dataset/Dataset/`) |
| `backend/data/` | Not found |
| `backend/datasets/` | Not found |

## 2. File Counts by Format (`767` Total Educational/Report Assets)
| Format | Count | Notes |
| :--- | ---: | :--- |
| `.png` | `389` | Diagrams & Playwright E2E screenshots under `data/` |
| `.json` | `269` | Audit reports, manifests, staging/draft records |
| `.pdf` | `93` | All located under `GSEB-Dataset/` |
| `.md` | `10` | Reports under `data/processed/reports/` |
| `.csv` | `3` | `neet_2021_quality_audit.csv`, `pr05_5_provenance_register.csv` |
| `.jsonl` | `3` | Legacy **Std 10** chunk files (`Maths`, `Science`, `First Flight`) |

## 3. PDF Collection Summary (`93` PDFs)
- **Core Std 11–12 Science Textbooks:** `13` (`Std-11`: `6`, `Std-12`: `7`)
- **Duplicate Textbook PDF:** `1` (`GSEB-Dataset/STD-11th/Std-11_Maths_EnglishMedium.pdf` duplicates `GSEB-Dataset/STD-11th/SCIENCE/Std-11_Maths_EnglishMedium.pdf`, both `45,273,805` bytes)
- **Lab Manuals / Practical Journals:** `9` (`Std-11`: `6`, `Std-12`: `3`)
- **Non-PCMB English / Economics Books:** `6` (`Std-11`: `3`, `Std-12`: `3`)
- **JEE Advanced PDFs:** `52` (`2007`–`2025`, Paper 1 & Paper 2; bilingual EN+HI for `2019`–`2025`)
- **JEE Main PDFs:** **`0`**
- **NEET UG PDFs:** `12` (`2013`, `2014`, `2016` x2, `2017`–`2022`, `neet-023.pdf` [2023], `2024`)

All raw PDF assets have **UNVERIFIED** redistribution/research rights (no documentary license clearance attached).
