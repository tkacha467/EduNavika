# EduNavika — SYNC-01 Remote Branch Inventory

## Remote Fetch Status
- **Command attempted:** `git fetch --all --prune`
- **Result:** **FAILED** (exit code `1`)
- **Exact error:**
  ```text
  error: cannot open '.git/FETCH_HEAD': Permission denied
  ```
- **Cause:** Sandbox restricts write access to `.git/FETCH_HEAD` (and blocks outbound DNS/HTTPS). Remote state below reflects **locally cached** remote-tracking refs only — it is **NOT** freshly fetched from GitHub.

## Cached Local & Remote-Tracking Branches (Stale Until Owner Fetches)
| Branch | Cached SHA | Subject |
|---|---|---|
| `feat/isha-curriculum-intelligence` (HEAD) | `a60d96e` | `chore(reports): sync CE1-CE3B, EI7A, and structure audit JSON/MD manifests` |
| `main` / `origin/main` | `a60d96e` | `chore(reports): sync CE1-CE3B, EI7A, and structure audit JSON/MD manifests` |
| `master` / `origin/master` (`origin/HEAD`) | `13fa232` | `feat: complete ED-ADAPT-02, ED-CONTENT-01/02, ED-CURRICULUM-01/02, ED-RC-01, ED-EXAM-01, and ED-UI-01` |
| `feat/longitudinal-assessment-engine` / `origin/...` | `a2e7cea` | `feat: complete ED-CORE-01/02, ED-ML-01/02/03, and ED-ADAPT-01` |
| `origin/principal-demo` | `b3776d9` | `ci: validate EduNavika principal demo build` |
| `chore/phase-d-foundation-checkpoint` (local) | `289ba2a` | `fix(ci): resolve final lint and release portability checks` |

## Required Manual Owner Commands (Run Outside Antigravity)
```powershell
cd D:\EduNavika
git fetch --all --prune
git branch -r -vv
git log --all --oneline --graph -25 --decorate
```
