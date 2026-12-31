# EduNavika — Stage 1.7.26A.1 Embedding Runtime Comparison

**Existing cached model:** `sentence-transformers/all-MiniLM-L6-v2` (`90,868,376` B `model.safetensors`, dim `384`, default `max_seq_length=256`).
**Measured disk free:** `C:\` **`62.38 GB`** | `D:\` **`218.57 GB`**.
**Measured environment:** `12` logical CPU cores (Intel Family 6 Model 154), `nvidia-smi.exe` absent, `ORT 1.31.0` providers = `['AzureExecutionProvider', 'CPUExecutionProvider']`.

| Option | Deps Needed | Est. Install Size | Est. Runtime RAM | Compatibility w/ EduNavika Code | Additional Model Download? | Verdict |
|---|---|---:|---:|---|---|---|
| **A. CPU-only PyTorch + `sentence-transformers`** | `torch` (CPU), `transformers`, `sentence-transformers` | ~`750 MB–1.2 GB` (est.) | ~`0.9–1.5 GB` (est.) | **Direct drop-in** (`SentenceTransformerModel`) | **NO** (weights already cached) | **RECOMMENDED** |
| **B. ONNX Runtime CPU** | `optimum`/`transformers` (one-time export) | ~`0 MB` runtime (`onnxruntime 1.31.0` installed) | ~`0.3–0.6 GB` (est.) | Requires new ONNX provider wrapper | **NO** (needs local export) | Best long-term low-RAM option |
| **C. `fastembed`** | `fastembed` | ~`150–300 MB` (est.) | ~`0.3–0.6 GB` (est.) | Requires new provider wrapper | **YES** (downloads ONNX weights) | Secondary option |
| **D. GPU / CUDA** | CUDA stack | N/A | N/A | No `nvidia-smi` / no CUDA / no DirectML | N/A | **NOT AVAILABLE** |
| **E. BM25-only fallback** | None (`rank_bm25` installed) | `0 MB` | `< 0.1 GB` | Active today (`30/30` reg, `52/52` vol) | **NO** | Safe fallback |

*All install sizes and runtime RAM figures above are estimates; disk space, package versions, and cache sizes are directly measured.*
