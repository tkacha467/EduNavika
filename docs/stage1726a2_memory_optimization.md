# EduNavika — Stage 1.7.26A.2 Memory Optimization Guide

## Measured vs Estimated Memory Baseline
- **Physical RAM (owner-verified):** `16 GB` DDR4-3200 (`2 × 8 GB`, **`15.68 GB` usable**, SMBIOS max `16 GB`, non-upgradeable).
- **Previously available RAM (owner-verified):** **`3.71 GB`** (~`11.97 GB` committed/in-use).
- **Live sandbox process snapshot:** `UNAVAILABLE_IN_SANDBOX` (host process enumeration & CIM blocked).
- **Note on Working Set vs System Usage:** Windows Task Manager `Working Set` sums can double-count shared DLL pages and memory-mapped files; always evaluate **`Available Physical Memory`** + **`Committed Bytes`** when deciding whether to start an embedding batch.

## Safe Manual Optimization Actions (Owner-Controlled — Nothing Terminated Automatically)
1. Close unused browser tabs/profiles and heavy Electron apps before running batch embedding/FAISS builds.
2. Pause non-essential background sync/update tasks during benchmark runs.
3. Keep PostgreSQL, Vite dev server, or OCR jobs stopped while executing offline embedding generation batches.
4. Target **`>= 4.5–5.0 GB` available physical RAM** before starting `sentence-transformers` or ONNX batch indexing.
5. Never disable Windows Defender or reduce the Windows pagefile manually.
