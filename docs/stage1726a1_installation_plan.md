# EduNavika — Stage 1.7.26A.1 Proposed Installation & Execution Plan (REVIEW ONLY — DO NOT EXECUTE)

## Recommended Configuration
- **Runtime:** CPU-only PyTorch + `sentence-transformers` (direct match for existing `backend/app/retrieval/embeddings/sentence_transformer.py`)
- **Model:** Existing cached `sentence-transformers/all-MiniLM-L6-v2` (rev `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, `local_files_only=True`)
- **Device:** `cpu` | **Batch size:** `16`–`32` | **CPU thread limit:** `4`–`6` threads (leaves headroom on 12-logical-core CPU)
- **Recommended chunking:** **`224`-token window, `32`-token overlap** (`222` effective content tokens + `2` special tokens) → **`5,233` chunks**, **`7.67 MB`** raw `float32` FAISS index (~`10.22 MB` w/ metadata)
- **Estimated install footprint:** ~`750 MB–1.2 GB` (temp/cache on `C:\` which has `62.38 GB` free; packages installed into `D:\EduNavika\.venv` which has `218.57 GB` free)
- **Required free RAM before execution:** `>= 2.0 GB` free recommended

## Proposed Commands (For Owner Approval Only — NOT Executed)
```powershell
D:\EduNavika\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch
D:\EduNavika\.venv\Scripts\python.exe -m pip install sentence-transformers
D:\EduNavika\.venv\Scripts\python.exe -m pip check
D:\EduNavika\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; m = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', local_files_only=True); print('DIM:', m.get_sentence_embedding_dimension(), 'MAX_SEQ:', m.max_seq_length)"
```

## Dependency Risks
- Keep `numpy==1.26.4` (compatible with `faiss-cpu 1.13.2` and CPU `torch`). Always run `pip check` afterward.
