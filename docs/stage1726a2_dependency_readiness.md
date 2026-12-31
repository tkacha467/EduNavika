# EduNavika — Stage 1.7.26A.2 Dependency Readiness

| Component | Status | Measured Version / Note |
|---|---|---|
| `python` | `INSTALLED` | `3.11.9` (`D:\EduNavika\.venv\Scripts\python.exe`) |
| `pip check` | `HEALTHY` | `No broken requirements found.` |
| `faiss-cpu` | `INSTALLED` | `1.13.2` |
| `onnxruntime` | `INSTALLED` | `1.31.0` (`AzureExecutionProvider`, `CPUExecutionProvider`) |
| `numpy` | `INSTALLED` | `1.26.4` (keep pinned; compatible with `faiss-cpu`) |
| `huggingface_hub` | `INSTALLED` | `2.6.0` |
| `tokenizers` | `INSTALLED` | `0.23.3` |
| `rank_bm25` | `INSTALLED` | Active BM25 retriever |
| `torch` (CPU-only) | `MISSING` | Est. ~`200–400 MB` wheel / ~`600–900 MB` unpacked |
| `transformers` | `MISSING` | Est. ~`40–80 MB` unpacked |
| `sentence-transformers` | `MISSING` | Est. ~`5–15 MB` unpacked |

- **Estimated total additional disk:** **`~750 MB–1.2 GB`** (well within `C:` `~58–62 GB` free and `D:` `~204–219 GB` free).
- **Estimated peak RAM during `batch_size=8–16` inference:** **`~0.9–1.5 GB`** (PyTorch CPU) or **`~0.3–0.6 GB`** (ONNX INT8) — feasible with `>= 3.7 GB` free RAM, much safer with `>= 4.5 GB`.
- **Cached model ready:** `sentence-transformers/all-MiniLM-L6-v2` (`91.58 MB` already on disk, no replacement model needed).
- **Nothing was downloaded or installed during Stage 1.7.26A.2.**
