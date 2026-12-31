# EduNavika — Stage 1.7.26 Retrieval Comparison Report

**Frozen Corpus:** `1,701` `VERIFIED + BODY` records (`486` excluded; SHA-256 `C09AFDADF4E6E0FC...`, see `docs/stage1726_frozen_corpus_manifest.json`).

| Method | Status | Reg-30 Top-1 Vol | Bench-52 Top-1 Vol | Bench-52 Top-1 Topic | P@1 | P@3 | P@5 | R@5 / Hit@5 | R@10 | MRR | nDCG@5 | nDCG@10 | Contam | Leaks | Median / P95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **BM25 (`BM25Okapi`)** | `EVALUATED` | `30/30` | `52/52` | `33/52` | `0.2500` | `0.1667` | `0.1077` | `0.5385` | `0.6538` | `0.3948` | `0.4184` | `0.4579` | `0/260` | `0` | `28.32 / 278.14` |
| **Dense (`all-MiniLM-L6-v2`)** | `BLOCKED` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` |
| **Hybrid (`RRF k=60`)** | `BLOCKED` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` |

- `BM25` index build time: **`870.33 ms`** (1,701 chunks).
- **Negative controls (8 out-of-scope / unavailable / excluded):** BM25 median top-1 score **`15.227`**, max **`23.269`** vs answerable median **`25.969`**. Raw BM25 score overlap confirms score thresholding alone is insufficient for abstention.
- **Recommended next action:** Install `sentence-transformers` + CPU `torch` (or provide an ONNX export of cached `all-MiniLM-L6-v2`) and run real Dense + Hybrid RRF (`k=60`) evaluation on this exact frozen corpus & benchmark.
