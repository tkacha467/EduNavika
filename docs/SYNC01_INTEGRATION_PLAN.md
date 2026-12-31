# EduNavika — SYNC-01 Integration & SYNC-02 Validation Plan

## Prerequisite Gate (Owner Runs Outside Antigravity)
```powershell
cd D:\EduNavika
git fetch --all --prune
git branch -r -vv
git log --all --oneline --graph -25 --decorate
```
Return the output here so we can identify Tushar's exact consolidated source branch(es), merge base, and file-level diffs before creating any merge.

## Lossless Integration Strategy (To Execute ONLY After Approval in SYNC-02)
1. **Back up** all protected DBs + confirm 64-char SHA-256 checksums.
2. **Checkpoint Isha's local work** selectively on `feat/isha-curriculum-intelligence` (excluding `.env`, protected DBs, large datasets, caches, `scratch/`).
3. **Create a temporary integration branch** from `feat/isha-curriculum-intelligence` (e.g., `int/sync02-tushar-isha`).
4. **Merge (no `--force`, no `reset --hard`, no blanket `-X ours/theirs`)** Tushar's approved branch SHA into the integration branch.
5. **Resolve conflicts manually**, preserving both:
   - Isha's Stage 1.7.6–1.7.26A.2 curriculum/eligibility/recovery/provenance/PYQ assets
   - Tushar's latest ML/adaptive/UI/exam features

## SYNC-02 Post-Integration Validation Checklist
- Git ancestry & commit verification
- `pip check` & backend import/startup check
- Backend regression tests (Auth P0/P1, Stage 1.7.20–1.7.26, curriculum, RAG, exam/CBT)
- Frontend `tsc --noEmit`, Vitest suite, and production `vite build`
- SQLite `PRAGMA integrity_check` & `foreign_key_check` on safe snapshots
- Protected DB SHA-256 checksum verification (`6/6` byte-identical)
- Verify datasets, HF `all-MiniLM-L6-v2` cache, and `.venv` remain intact
