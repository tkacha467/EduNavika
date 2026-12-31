# EduNavika — SYNC-04 Real Corpus & Dataset Availability Report

## 1. Read-Only Asset Inventory Check (`D:\EduNavika`)

| Asset | Required By | Present in `D:\EduNavika`? | Present in `D:\EduNavika_Integration`? |
|---|---|---|---|
| `GSEB-Dataset/Dataset/Dataset/jee/*.pdf` | `test_pr05_9_versioned_exam_asset_registry_separates_families_and_reconciles_disk` | **Yes (`52` PDFs)** | No (git-ignored) |
| `GSEB-Dataset/Dataset/Dataset/neet/*.pdf` | `test_pr05_9_versioned_exam_asset_registry_separates_families_and_reconciles_disk` | **Yes (`12` PDFs)** | No (git-ignored) |
| `data/curriculum/canonical_curriculum_manifest_v2.json` | `test_pr05_8_canonical_manifest_portability_and_bundle`, `test_pr05_9_portability_cli_executes_cleanly` | **No (Absent)** | No |
| `data/demo/edunavika_release_candidate.db` | `test_chapter_exam_cbt_lifecycle_scoring_and_idempotency` | **No (Absent)** | No |

## 2. Classification

- **Deterministic tests:** Run cleanly with zero external corpus dependencies (all pass).
- **Real-corpus tests (`@pytest.mark.local_corpus`):** `3` tests explicitly skipped — `canonical_curriculum_manifest_v2.json` is absent from both workspaces; `GSEB-Dataset` PDFs (`52` JEE, `12` NEET) exist in `D:\EduNavika` only (read-only verified, not copied into clean Git worktree).
- **Real-database tests (`@pytest.mark.local_database`):** `edunavika_release_candidate.db` is absent from both workspaces; `EDUNAVIKA_DEMO_DB_PATH` is unset.
- **Honesty guarantee:** Zero synthetic replacements were substituted for real-corpus evidence. Real-corpus validation remains an explicit acceptance limitation pending restoration/provisioning of `canonical_curriculum_manifest_v2.json` and `edunavika_release_candidate.db`.
