# EduNavika — SYNC-01 Conflict & Risk Register

| ID | Area | Risk Level | Description & Mitigation |
|---|---|---|---|
| `R-01` | Remote Fetch Blocked | **HIGH (Blocker)** | Sandbox failed with `error: cannot open '.git/FETCH_HEAD': Permission denied`. Owner must run `git fetch --all --prune` outside Antigravity. |
| `R-02` | Dirty Working Tree (`15` tracked modified, `212` untracked) | **HIGH** | Uncommitted Stage 1.7.12.6–1.7.26A.2 & P0/P1 auth work would be endangered by any forced checkout/merge. Create a reviewed checkpoint commit (or clean patch backup) **before** integrating Tushar's branch. |
| `R-03` | Auth & Frontend Router Files | **MEDIUM** | `auth.py`, `authentication_service.py`, `config.py`, `authService.ts`, `api.ts`, `router.ts` modified locally — inspect carefully for conflicts with Tushar's student/teacher portal changes. |
| `R-04` | Retrieval Eligibility Gates | **MEDIUM** | `content_eligibility.py`, `bm25.py`, `dense.py`, `hybrid.py`, `service.py`, `textbook_rag_service.py` carry Stage 1.7.7–1.7.26 fail-closed gates; never allow an incoming merge to silently revert them. |
| `R-05` | Binary Databases & Sidecars | **HIGH** | Never let Git overwrite `edunavika.db`, `data/edunavika_runtime.db`, `data/ce3b_staging.db`, `data/demo/edunavika_final_rc.db` (`-wal`/`-shm`), or `ce3b_staging_handoff.db`. |
| `R-06` | `stash@{0}` | **LOW** | Existing stash `pre-pull-pr04-pr041-local-work` must remain untouched. |
