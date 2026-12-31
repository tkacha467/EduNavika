# EduNavika — Stage 1.7.25 BM25 Regression Report

Mode: `REAL_DATA_SCOPED_BM25_EXPLICIT_TEXTBOOK_ID` (`backend/app/retrieval/lexical/bm25.py`, `Std 11 Physics Part 1 & Part 2`, `292` indexed chunks, `30` queries, `top_k=5`, `enforce_explanation_eligibility=True`).

| Metric | Baseline (`data/ce3b_staging.db`) | Candidate (`scratch/stage1725_glyph_recovery_candidate.db`) | Delta |
|---|---:|---:|---:|
| Indexed PHY11 chunks | `292` | `292` | `0` |
| Queries evaluated | `30` | `30` | `0` |
| Top-1 volume accuracy | `30/30` | `30/30` | `0` |
| Cross-volume contamination | `0/150` | `0/150` | `0` |
| Unresolved / ineligible leaks | `0` | `0` | `0` |
| Latency (ms) | `136.2` | `104.3` | `-31.9` |

Note: Dense/Hybrid embedding evaluation requires a real local embedding model and is deferred to Stage 1.7.26. Mocked tests are not reported as real embedding evaluations.
