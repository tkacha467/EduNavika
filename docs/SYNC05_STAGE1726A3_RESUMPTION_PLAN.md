# EduNavika — Stage 1.7.26A.3 Resumption Plan (Not Executed)

> **Status:** Prepared for owner approval only. **Not executed during SYNC-05.** No models downloaded and no optional AI dependencies installed.

## 1. Prerequisites Before Resuming

1. Confirm whether `all-MiniLM-L6-v2` weights are cached locally offline (avoid unapproved downloads).
2. Install CPU-only optional dependencies inside a dedicated research/AI venv (never inside `D:\EduNavika\.venv`): `onnxruntime` (CPU), `tokenizers`, `sentence-transformers` or ONNX export wrapper, and `faiss-cpu` (note Windows Smart App Control compatibility check).
3. Restore or point read-only to the frozen evaluation corpus and canonical curriculum manifest.

## 2. Planned Execution Sequence (16 GB RAM Windows Laptop, Sequential)

1. Verify existing **BM25** retrieval baseline scores on the frozen evaluation set.
2. Run **token-aware chunking** check honoring section-role eligibility (`VERIFIED` + `BODY`).
3. Evaluate **dense CPU retrieval** (`all-MiniLM-L6-v2` ONNX/CPU, bounded batch size `<= 32` to stay well inside 16 GB RAM).
4. Evaluate **hybrid RRF fusion** (BM25 + dense) against BM25-only baseline.
5. Record Recall@k, MRR, NDCG, latency, and leakage-rate (`0` non-`BODY` textbook chunks leaked).
