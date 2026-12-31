# EduNavika — Stage 1.7.25 Recovery Architecture

**Module:** `backend/app/ingestion/glyph_recovery.py` (`RECOVERY_ALGORITHM_VERSION = "stage1725-glyph-v1.0"`)
**Candidate Storage:** `scratch/stage1725_glyph_recovery_candidate.db` table `learning_content_recovery_candidates` (original `learning_contents.content_text` is never overwritten).

## Supported Strategies
1. `DIRECT_UNICODE`: Clean Unicode text, ligature normalization only.
2. `VERIFIED_ASCII_CNN`: Decodes ONLY printable ASCII `/c32`–`/c126`; preserves `<32` and `>126` verbatim.
3. `FONT_SPECIFIC_MAPPING`: Explicit `(font_name, glyph_id) -> char` lookup; never shares mappings across fonts.
4. `ALTERNATIVE_PDF_EXTRACTION`: Accepts alternate extracted text only if free of unresolved corruption.
5. `HUMAN_REVIEW_REQUIRED`: Fail-closed fallback when no deterministic evidence exists.

## Fail-Closed Disposition & Eligibility Contract
- Automatic heuristics never assign `VERIFIED_RECOVERY` or promote `section_role`/`classification_status`.
- `retrieval_eligible` remains `False` for all recovered candidates until source/human verification passes `VERIFIED + BODY` in `ContentEligibilityPolicy`.
- Compact lineage metadata is merged idempotently under `learning_contents.content_metadata["stage1725_recovery"]`.
