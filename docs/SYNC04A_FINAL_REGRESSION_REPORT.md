# EduNavika — SYNC-04A Final Regression Report

Executed as a **single clean run** against the final candidate state in `D:\EduNavika_Integration`.

| Suite / Command | Exit Code | Result | Duration |
|---|---:|---|---:|
| Backend 34-suite pytest (`D:\EduNavika_Integration\.venv`, `-p no:cacheprovider`) | **`0`** | **`179 passed, 7 skipped, 0 failed, 8 warnings`** | `114.95s` |
| Frontend `npm run typecheck` (`tsc --noEmit`) | **`0`** | **PASS (`0` errors)** | — |
| Frontend `npm test` (`vitest run`) | **`0`** | **`31/31` files, `147/147` tests PASS** | `3.07s` |
| Frontend `npm run build` (`tsc && vite build`) | **`0`** | **PASS (`665.17 kB` JS / `69.72 kB` CSS)** | `885ms` |
| Learning Journey & CBT Policy Script (`sync04a_journey_and_cbt.py`) | **`0`** | **PASS** (register `201`, complete-assessment `200`, `revision_plans: 1`, IDOR `403` x2, marking policies verified) | — |
| Preservation Audit (`sync04a_final_audit.py`) | **`0`** | **`PASS`** (`56/56` DBs unchanged, `287/287` source/backup unchanged, original venv unchanged, `stray_root_db_exists: false`) | — |

## Skipped Tests (7, Explicitly Classified)

1. `test_p0_1_dev_entry_flow.py::test_real_demo_db_clone_login_and_onboarding_ready` (`EDUNAVIKA_DEMO_DB_PATH` unset)
2. `test_ed_exam_01_cbt_and_policies.py::test_chapter_exam_cbt_lifecycle_scoring_and_idempotency` (`edunavika_release_candidate.db` absent)
3. `test_pr05_8_portability_and_retrieval.py::test_pr05_8_canonical_manifest_portability_and_bundle` (`canonical_curriculum_manifest_v2.json` absent; equivalent proposed file located at `data/manifests/canonical_curriculum_manifest_v2_proposed.json`)
4. `test_pr05_9_unified_exam_intelligence.py::test_pr05_9_portability_cli_executes_cleanly` (same)
5. `test_pr05_9_unified_exam_intelligence.py::test_pr05_9_versioned_exam_asset_registry_separates_families_and_reconciles_disk` (`GSEB-Dataset` PDFs absent in clean worktree)
6. Two pre-existing skips in incoming suites.
