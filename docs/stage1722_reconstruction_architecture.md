# EduNavika — Stage 1.7.22: Reconstruction Architecture

Implemented in `backend/app/ingestion/pyq_reconstruction.py`:
- `normalize_question_text()` / `question_text_digest()` — deterministic normalization & SHA-256 hashing.
- `classify_text_against_papers()` — two-stage normalized substring probe separating Paper 1 vs Paper 2 vs `CONFLICTING_CONTENT` vs `UNRESOLVED`.
- `detect_within_paper_duplicates()` — strictly within-paper exact normalized-text dedup (never merges across exam years or papers; preserves all original IDs).
- `build_pyq_intelligence_summary()` — canonical provisional research distributions excluding duplicate extraction rows.
