# EduNavika — SYNC-05 Security & Repository Hygiene Report

| Check | Result |
|---|---|
| Total candidate entries scanned | `355` (`23` tracked modified + `332` untracked) |
| Database files in status (`.db`, `.sqlite`, `-wal`, `-shm`) | **`0`** |
| Private `.env` files in status | **`0`** (only `.env.example`) |
| Large files (`> 5 MB`) | **`0`** |
| Conflict markers | **`0`** |
| Basic embedded secret regex hits | **`0`** *(note: basic pattern match only — not a comprehensive third-party secret scanner)* |
| Excluded from commits | `artifacts/sync04_validation/`, `artifacts/sync04a_validation/`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `__pycache__/`, `.env`, all `*.db*` |
| `git diff --check` | Exit `2` (`8` minor whitespace/CRLF notices; zero conflict markers) |
