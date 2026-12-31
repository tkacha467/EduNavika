# EduNavika — Stage 1.7.26 Embedding Environment Report

## Hardware & Runtime
- **Platform:** Windows (`Intel64 Family 6 Model 154 Stepping 4`, `12` logical cores)
- **Python:** `3.11.9` (`D:\EduNavika\.venv\Scripts\python.exe`)
- **Free disk (`D:\`):** `218.61 GB`
- **RAM query:** CIM access restricted in sandbox (`NOT_AVAILABLE_IN_SANDBOX`).

## Installed Retrieval & ML Packages
| Package | Installed in `.venv` | Role |
|---|---:|---|
| `faiss` (`faiss-cpu 1.13.2`) | `True` | Vector index / similarity search (NOT an embedding model) |
| `onnxruntime` | `True` | ONNX inference runtime |
| `numpy` | `True` | Array operations |
| `rank_bm25` | `True` | Lexical BM25Okapi retriever |
| `sentence_transformers` | `False` | Required by `SentenceTransformerModel` |
| `transformers` | `False` | Tokenizer / BERT backbone loader |
| `torch` | `False` | PyTorch runtime for `.safetensors` |
| `fastembed` | `False` | Alternative ONNX embedding runtime |
| `scikit-learn` | `False` | Utility metrics |

## Local Model Artifacts Discovered
1. **Valid cached sentence-embedding model (weights present, runtime packages absent):**
   - `C:\Users\ikaka\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2`
   - Revision: `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`
   - `model.safetensors`: `90,868,376` bytes (~86.7 MB)
   - `tokenizer.json`: `466,247` bytes | `vocab.txt`: `231,508` bytes
   - No `.onnx` export in snapshot, so `onnxruntime` alone cannot run it.
2. **Invalid stub GGUF artifact (do NOT use):**
   - `D:\EduNavika\models\qwen2.5-0.5b-instruct-q4_k_m.gguf` (`1,028` bytes).

## Blocker & Exact Next Step (No Download Required If Approved)
- **Dense/Hybrid status:** `BLOCKED_MISSING_RUNTIME_PACKAGES` (weights already cached locally — no large model download needed!).
- **Option A (recommended):** Approve installing `sentence-transformers` (plus CPU `torch`) in `.venv` to run `all-MiniLM-L6-v2` directly from the existing local HF cache (`~86.7 MB` weights already on disk).
- **Option B:** Export `all-MiniLM-L6-v2` to ONNX once in an environment with `optimum`/`transformers` so Windows `.venv` runs with `onnxruntime` only.
