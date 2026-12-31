# EduNavika — Stage 1.7.26A Retrieval Comparison Report

**Status:** `BLOCKED_DEPENDENCY_INSTALLATION` (sandbox blocks DNS/HTTPS to `download.pytorch.org`).

| Method | Status | Reg-30 Top-1 Vol | Bench-52 Top-1 Vol | Bench-52 Top-1 Topic | P@1 | P@3 | P@5 | Hit@5 / R@5 | Hit@10 / R@10 | MRR | nDCG@5 | nDCG@10 | Contam | Leaks | Median / P95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **BM25 (`BM25Okapi`, Stage 1.7.26)** | `EVALUATED` | `30/30` | `52/52` | `33/52` | `0.2500` | `0.1667` | `0.1077` | `0.5385` | `0.6538` | `0.3948` | `0.4184` | `0.4579` | `0/260` | `0` | `28.32 / 278.14` |
| **Dense (`all-MiniLM-L6-v2`)** | `BLOCKED` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` |
| **Hybrid (`RRF k=60`)** | `BLOCKED` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` | `N/E` |

## Completed Offline Tokenization Finding (`all-MiniLM-L6-v2/tokenizer.json`, `1,701` records)
- **Token lengths:** min `128`, P25 `369.0`, median **`505.0`**, mean **`523.7`**, P75 `645.0`, P95 `883.0`, max **`1,741`**.
- **Exceeds `256` tokens (default `SentenceTransformer.max_seq_length`):** **`1,580 / 1,701` (`92.89%`)**
- **Exceeds `512` tokens (`BertModel.max_position_embeddings`):** **`828 / 1,701` (`48.68%`)**
- Physics (`385`): `98.2%` > 256, `77.9%` > 512 | Chemistry (`440`): `94.8%` > 256, `70.0%` > 512 | Biology (`313`): `85.3%` > 256, `44.4%` > 512 | Mathematics (`563`): `92.0%` > 256, `14.4%` > 512.
