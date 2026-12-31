# EduNavika — Stage 1.7.25 Retrieval Eligibility Report

- Policy preserved: `VERIFIED + BODY` (`backend/app/ingestion/content_eligibility.py`).
- **Before (Staging `data/ce3b_staging.db`):** `VERIFIED+BODY = 1,701`, `UNRESOLVED+GLYPH_CORRUPTED = 265`, `UNRESOLVED+UNKNOWN = 6`.
- **After (Candidate `scratch/stage1725_glyph_recovery_candidate.db`):** `VERIFIED+BODY = 1,701`, `UNRESOLVED+GLYPH_CORRUPTED = 265`, `UNRESOLVED+UNKNOWN = 0`, `VERIFIED+NOTES = 12` (+5), `VERIFIED+ANSWERS = 18` (+1).
- **Change in explanation-eligible records:** `0` (all 265 recovery candidates remain excluded pending human/source verification; all 6 former `UNKNOWN` records are non-instructional back-matter stubs).
