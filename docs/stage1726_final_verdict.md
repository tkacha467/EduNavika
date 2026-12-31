# EduNavika — Stage 1.7.26 Final Verdict

**Branch:** `feat/isha-curriculum-intelligence` (`HEAD: a60d96e`, uncommitted)
**Verdict:** **`BM25_READY_AWAITING_EMBEDDING_MODEL`**

## Summary
- **29-record recovered-passage review queue:** Built (`docs/stage1726_recovered_passage_review_queue.json`); `0` auto-approved, `236` other unresolved records remain excluded.
- **Embedding environment:** `faiss-cpu 1.13.2` and `onnxruntime` installed; `sentence-transformers/all-MiniLM-L6-v2` (`90,868,376` B `model.safetensors`, dim `384`, max `512`, mean pooling) **is cached locally**, but `sentence-transformers`, `transformers`, and `torch` are **missing** in `.venv` (and no `.onnx` export exists). Invalid `1,028`-byte GGUF stub rejected.
- **Frozen corpus:** `1,701` `VERIFIED + BODY` records (`486` excluded); manifest SHA-256 `C09AFDADF4E6E0FC...`.
- **Real BM25 evaluation:**
  - `30`-query Physics regression: `30/30` top-1 volume, `0/150` contamination, `0` leaks, median `6.65 ms` / P95 `9.76 ms`.
  - `60`-query stratified benchmark (`52` answerable + `8` negative controls): `52/52` top-1 volume, `33/52` top-1 topic, `P@1=0.2500`, `R@5=0.5385`, `R@10=0.6538`, `MRR=0.3948`, `nDCG@5=0.4184`, `nDCG@10=0.4579`, `0/260` contamination, `0` leaks, median `28.32 ms` / P95 `278.14 ms`.
- **Dense & Hybrid (`RRF k=60`):** Honestly reported as **`BLOCKED_MISSING_RUNTIME_PACKAGES`** (`NOT_EVALUATED`; zero mocked/fabricated claims).
- **All 6 protected DBs/artifacts remain byte-identical (exact 64-char SHA-256 verified).**
