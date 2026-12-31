# EduNavika — SYNC-04 CBT Examination Report

- **Marking policies & unit contracts:** `test_ed_exam_01_cbt_and_policies.py` policy/security checks and `test_pr05_9_unified_exam_intelligence.py` marking/dedup checks passed (`JEE_MAIN_2025_V1`, `JEE_ADV_*_V1`, `NEET_UG_2025_V1`, fail-closed `UnresolvedMarkingPolicyError`).
- **Dual exam asset registry contract:** `test_sync03_exam_asset_contract.py` (`4/4` PASS) enforces canonical lowercase SHA-256, macOS metadata exclusion, PDF signature validation, and duplicate detection.
- **Limitation:** Real-DB CBT lifecycle test (`test_chapter_exam_cbt_lifecycle_scoring_and_idempotency`) remains explicitly skipped because `data/demo/edunavika_release_candidate.db` is absent from both workspaces.
