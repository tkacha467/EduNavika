# EduNavika — Stage 1.7.21A.1: Previous Inventory Reconciliation

| Metric | Previous Inventory | Stage 1.7.21A.1 Recursive Scan | Delta / Explanation |
|---|---:|---:|---|
| Total `.pdf` files in `GSEB-Dataset` | `157` | **`157`** | Exact match |
| Real exam PDFs | `64` | **`64`** | Exact match (`52` JEE Adv + `12` NEET UG) |
| macOS `__MACOSX` junk PDFs | `64` | **`64`** | Exact match |
| Textbook PDFs (`STD-11th` + `STD-12th`) | `29` | **`29`** | Exact match (`16` + `13`) |
| Compressed archives (`.zip/.rar/.7z`) | Not checked | **`0`** | None exist |
| Non-PDF interesting files (`data/` + `GSEB-Dataset/`) | Not counted | **`34`** | Includes `dataset_manifest.json` & `neet_2021_answer_key_reconciliation_report.json` |
| Embedded answer-key hits (content scan) | Not scanned | **`2`** | `2025_1_English.pdf` & `2025_2_English.pdf` |
| JEE Main PDFs (filename + content scan) | `0` | **`0`** | Confirmed absent locally |
| Official syllabus PDFs (content scan) | `0` | **`0`** | Confirmed absent locally |
