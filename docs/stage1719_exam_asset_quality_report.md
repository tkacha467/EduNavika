# EduNavika — Stage 1.7.19: Examination Asset Quality Report

**Date:** 2026-12-30 | **Inventory JSON:** `docs/stage1719_exam_asset_inventory.json`

- Total `.pdf` files under `GSEB-Dataset`: **`157`** (including **`64` macOS `__MACOSX` junk files** — real exam PDFs in `GSEB-Dataset/Dataset/Dataset/`: **`64`**, plus `16` Std 11 + `13` Std 12 textbook PDFs).
- `NEET_UG` (including `__MACOSX` duplicates): `24` filename matches (`2013`–`2024`, `10` distinct years; `12` real PDFs).
- `JEE_ADVANCED`: `52` real PDFs (`2007`–`2025`, stored under `jee/` without `adv` in path — hence `OTHER` bucket in filename regex).
- `JEE_MAIN`: **`0` local PDFs identified**.
- Duplicate SHA-256 groups: **`2`**.
- **Rights & authenticity:** `official_source_verification = UNVERIFIED` and `publication_rights_status = UNVERIFIED` on all assets. Filename classification never establishes official authenticity.
