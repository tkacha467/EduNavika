# EduNavika — Stage 1.7.25 Recovery Pilot & Quality Report

**Pilot:** Stratified 30-record subset drawn across Physics, Chemistry, Mathematics, Std 11/12, and all corruption feasibility classes (`scratch/stage1725_pilot_results.json`).

## Full-Corpus Candidate Outcomes (All 265 `GLYPH_CORRUPTED` Records)

| Metric | Value |
|---|---:|
| Total records processed | `265` |
| `VERIFIED_ASCII_CNN` strategy | `251` |
| `HUMAN_REVIEW_REQUIRED` strategy | `14` |
| `RECOVERED_PENDING_REVIEW` (0 residual ASCII/PUA/ctrl/font corruption) | `29` |
| `PARTIALLY_RECOVERED` (unresolved non-ASCII/ctrl/PUA/font symbols remain) | `222` |
| `UNRECOVERABLE_WITH_CURRENT_TOOLS` | `14` |
| `VERIFIED_RECOVERY` (auto-promoted) | `0` |
| Printable ASCII `/c32..126` tokens decoded | `405,644` |
| Non-ASCII `/cNN` tokens preserved unresolved | `4,683` |
| Mathematical semantic preservation checks passed | `265 / 265` |
| `CER` (Character Error Rate) | `NOT_EVALUATED` (no human reference transcriptions) |
| `WER` (Word Error Rate) | `NOT_EVALUATED` (no human reference transcriptions) |

## Note on Math Semantic Check
Initial prototype counted `/` inside raw `/cNN` escape wrappers as division operators, causing false-positive `MATH_OPS_DROPPED` alerts. `check_math_semantic_preservation()` now strips `/c\d{1,3}` wrappers before comparing operator counts, yielding `265/265` true preservation checks with `0` false positives.
