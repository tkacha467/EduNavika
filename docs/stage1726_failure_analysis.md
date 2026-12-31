# EduNavika — Stage 1.7.26 Failure Analysis

**Benchmark:** `docs/stage1726_bm25_results.json` (`52` answerable single-passage source-anchored queries + `8` negative controls).

## Key Failure Patterns Observed
1. **Lexical rank displacement (`24/52` misses at `k=5`, `18/52` misses at `k=10`):**
   - `BM25Okapi` with naive `str.lower().split()` tokenization lacks stemming, synonym handling, and phrase/formula boosting.
   - Multi-page chapters contain multiple `VERIFIED+BODY` passages sharing topic terminology, so the exact anchored passage sometimes ranks `#6–#10` or below while another passage from the same chapter/volume ranks `#1` (`Top-1 volume = 52/52`, `Top-1 topic = 33/52`).
2. **Negative-control score overlap (`8/8` OOD/unavailable queries returned hits):**
   - Answerable median top-1 score: **`25.969`**
   - Negative-control median top-1 score: **`15.227`**, max **`23.269`**
   - Cause: Generic English/domain terms (e.g., `official`, `physics`, `question`, `page`, `india`) match textbook prose under pure BM25Okapi. An explicit query-term coverage + semantic similarity + abstention gate is required before production Q&A.
3. **Corpus exclusion boundaries:**
   - `486 / 2,187` records are intentionally excluded (`265` `GLYPH_CORRUPTED`, `123` `EXERCISES`, `46` `SUMMARY`, `18`/`17` `ANSWERS`, `15` `POINTS_TO_PONDER`, `7`/`12` `NOTES`, `5` `INDEX`, `2` `BIBLIOGRAPHY`, `6` `UNKNOWN` in staging). Queries targeting excluded passages correctly fail to retrieve them.
4. **Label-pool limitation:**
   - Single-passage gold labels (`n=1` per query) understate true Precision@3/5 and Recall when multiple passages from the same topic genuinely answer a query. Full human relevance pooling is recommended for Stage 1.7.27.
