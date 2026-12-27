# Controlled Content Promotion Runbook (ED-CONTENT-02)

1. **Dry-Run First (Read-Only):** Run `dry_run_promote_assessments(candidates, Path("data/edunavika_runtime.db"))` via `backend/app/domain/content/promotion_dry_run.py`. Confirm `eligible_count` > 0 and `rejected_count` reasons are understood.
2. **Disposable Verification:** Run `promote_eligible_to_disposable_db(candidates, disposable_db_path)` on a SQLite Backup API clone first to verify atomic transaction commit, rollback on error, and idempotency.
3. **Hard Gates:** Candidates without `human_review_state == "SCIENTIFICALLY_APPROVED"`, valid rights clearance, `publication_eligible == True`, and active Std 11–12 `topic_id` are automatically rejected.
