# EduNavika — Stage 1.7.26 Question Generation Grounding Contract

**Consumer:** Tushar's downstream knowledge intelligence, adaptive learning & question-generation modules.
**Producer:** Isha's verified textbook/curriculum corpus (`data/ce3b_staging.db` / frozen manifest `docs/stage1726_frozen_corpus_manifest.json`).

## Mandatory Grounding Rules
1. **Eligible records only:** Require `classification_status == "VERIFIED"` AND `section_role == "BODY"` (`1,701` records). Never bypass via alternate retrievers or cached vectors.
2. **Stable portable identifiers:** Key citations by `(textbook_id, learning_content_id, chunk_id, source_page, original_content_digest)`. Do **not** join across Windows/macOS by raw PDF SHA-256.
3. **Scope enforcement:** Always apply explicit `textbook_id` / `standard` / `subject` / `topic_id` filters before scoring and re-check eligibility post-fusion.
4. **Excluded content:** All `265` `GLYPH_CORRUPTED` records (including `29` `RECOVERED_PENDING_REVIEW`), `6` `UNKNOWN` stubs, back-matter (`EXERCISES`, `ANSWERS`, `NOTES`, `INDEX`, `BIBLIOGRAPHY`, `SUMMARY`, `POINTS_TO_PONDER`), and all `602` unverified PYQs remain strictly **excluded**.
5. **Mathematical integrity:** Preserve Unicode operators, subscripts/superscripts, Greek symbols, decimals, and chemical charges verbatim; reject corrupted equations.
6. **Abstention & OOD handling:** Return an explicit `INSUFFICIENT_EVIDENCE` / abstention state when query coverage or semantic relevance falls below validated thresholds. Never fabricate answers or citations.
