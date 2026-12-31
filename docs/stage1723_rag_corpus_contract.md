# EduNavika — Stage 1.7.23: RAG Corpus Eligibility Contract (macOS-Portable)

- **Source snapshot:** `artifacts/handoff/isha_stage1723/ce3b_staging_handoff.db` (`2,187` `learning_contents`, `1,701` `VERIFIED + BODY` eligible).
- **Eligibility gate:** `ContentEligibilityPolicy.is_textbook_explanation_eligible()` — fails closed unless `classification_status == "VERIFIED"` AND `section_role == "BODY"`.
- **Volume scoping:** filter pre-index by `textbook_id` (UUID, portable across Windows/macOS).
- **Previously verified real BM25 (30 queries):** `30/30 (100.0%)` top-1 volume accuracy, `0/150` cross-volume contamination, `0` section-role leakage.
- **Excluded:** `265` `/cNN` glyph-corrupted chunks (`UNRESOLVED`), `123` `EXERCISES`, `46` `SUMMARY`, `17` `ANSWERS`, `15` `POINTS_TO_PONDER`, `7` `NOTES`, `6` `UNKNOWN`, `5` `INDEX`, `2` `BIBLIOGRAPHY`.
