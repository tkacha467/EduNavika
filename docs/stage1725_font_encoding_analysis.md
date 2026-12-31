# EduNavika — Stage 1.7.25 PDF Font & Encoding Analysis

**Source:** `scratch/stage1725_font_analysis.json` (read-only PyMuPDF `page.get_fonts(full=True)` + `/ToUnicode` check across up to 8 affected pages per volume).

| Volume | Affected Pages | Unique Fonts (sample) | `/ToUnicode` Present | `/ToUnicode` Missing |
|---|---:|---:|---:|---:|
| Std 11 Physics (Part 1) | 13 | 49 | 2 | 47 |
| Std 11 Mathematics (Combined/Single) | 72 | 39 | 0 | 39 |
| Std 12 Physics (Part 1) | 6 | 16 | 0 | 16 |
| Std 12 Physics (Part 2) | 124 | 14 | 0 | 14 |
| Std 12 Chemistry (Part 1) | 29 | 105 | 2 | 103 |
| Std 12 Chemistry (Part 2) | 4 | 12 | 1 | 11 |
| Std 11 Physics (Part 2) | 14 | 66 | 6 | 60 |
| Std 12 Mathematics (Part 2) | 3 | 13 | 1 | 12 |
| **Total** | **265** | **314** | **12 (3.8%)** | **302 (96.2%)** |

## Findings
- **96.2%** of unique fonts inspected on corrupted pages lack an embedded `/ToUnicode` CMap.
- Consequently, PyMuPDF falls back to raw `/cNN` glyph IDs and broken symbol substitutions.
- Printable ASCII `/c32`–`/c126` tokens (`405,644` occurrences across 251 records) decode deterministically.
- Non-ASCII `/cNN` tokens (`4,683` occurrences across 223 records), control characters (`77` records), broken font symbols (`34` records), and PUA characters (`9` records) **cannot** be safely assumed to be ASCII and are preserved verbatim as unresolved.
