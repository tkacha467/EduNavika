# EduNavika — Stage 1.7.26A.2 CPU-First Runtime Configuration (Benchmark Candidates)

All values below are **benchmark candidates**, NOT yet validated production settings.

| Parameter | Candidate Value(s) | Rationale |
|---|---|---|
| Execution provider | `CPUExecutionProvider` (ONNX) / `cpu` (PyTorch) | No NVIDIA CUDA / DirectML provider available |
| Quantization | `INT8` (ONNX candidate) vs `FP32` (PyTorch baseline) | Evaluate accuracy delta vs ~2–3× RAM savings |
| Embedding batch sizes | `4`, `8`, `16` | Safe ceiling under `3.71 GB` free RAM baseline |
| ONNX `intra_op_num_threads` | `2`, `4`, `6` | Balances i5-1235U (2P+8E = 12 threads) without starving OS/IDE |
| ONNX `inter_op_num_threads` | `1` | Avoids thread-pool contention on CPU |
| FastAPI workers | `1` | Prevents duplicating loaded model weights across workers |
| Model initialization | Lazy (load on first request) | Keeps baseline backend RAM minimal |
| Concurrency | `1` heavy AI job at a time | Prevents OOM spikes on 16 GB fixed-RAM laptop |
| Vector store | `faiss-cpu` (`IndexFlatIP` normalized) | `5,233` chunks (`224/32`) = `7.67 MB` raw `float32` |
| Chunking candidate | `224` tokens / `32` overlap | Avoids `92.89%` silent truncation at `256` tokens |

## Graceful Degradation Thresholds (Recommended)
- **`>= 4.0 GB` free RAM:** Allow lazy Dense/Hybrid loading + batch size `8–16`.
- **`2.5–4.0 GB` free RAM:** Restrict to batch size `4`, `threads=2–4`, single query only.
- **`< 2.0 GB` free RAM:** Degrade gracefully to **`BM25-only` (`rank_bm25`)**; skip/refuse Dense model load and log `LOW_MEMORY_FALLBACK`.
