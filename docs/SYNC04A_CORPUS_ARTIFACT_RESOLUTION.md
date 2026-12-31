# EduNavika — SYNC-04A Missing Corpus Artifact Resolution

## 1. Read-Only Search Results Across Both Workspaces

| Target Artifact | Exact Match? | Equivalent Found? | Details |
|---|---|---|---|
| `data/curriculum/canonical_curriculum_manifest_v2.json` | **No** | **Yes (different path/name)** | `data/manifests/canonical_curriculum_manifest_v2_proposed.json` (`898,377` bytes, tracked in Git in both workspaces). **Not renamed** to avoid breaking provenance/audit trail. |
| `data/demo/edunavika_release_candidate.db` | **No** | **No exact match** | `D:\EduNavika\data\demo\edunavika_final_rc.db` (`32,116,736` bytes) is the protected demo DB present in `D:\EduNavika`. |
| `GSEB-Dataset/Dataset/Dataset/{jee,neet}/*.pdf` | **Yes (in `D:\EduNavika` only)** | — | `52` JEE PDFs + `12` NEET PDFs (git-ignored, absent in clean worktree). |

## 2. Recommendation

Keep real-corpus tests explicitly skipped in clean Git worktrees until the owner decides whether to promote `canonical_curriculum_manifest_v2_proposed.json` or update `dataset_portability.py` to accept a configurable manifest path.
