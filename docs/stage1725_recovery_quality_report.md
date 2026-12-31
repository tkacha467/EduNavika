# EduNavika — Stage 1.7.25 Recovery Quality Report

See `docs/stage1725_recovery_lineage.json` and `docs/stage1725_remaining_corruption.json` for complete record-level metrics.

- **Character Error Rate (CER):** `NOT_EVALUATED` (no independent human reference transcriptions exist).
- **Word Error Rate (WER):** `NOT_EVALUATED` (no independent human reference transcriptions exist).
- **Tokens Decoded (verified printable ASCII `/c32..126`):** `405,644`
- **Tokens Preserved Unresolved (`<32` or `>126`):** `4,683`
- **Remaining records with unresolved corruption:** `236` (`222` `PARTIALLY_RECOVERED` + `14` `UNRECOVERABLE_WITH_CURRENT_TOOLS`).
- **Records clean of detected corruption pending source/human review:** `29` (`RECOVERED_PENDING_REVIEW`).
- **Math semantic preservation:** `265/265` passed (`0` Greek, subscript/superscript, operator, decimal, or chemical-charge losses).
- **Idempotency verification:** `0` changes on second pass across metadata & `learning_content_recovery_candidates`.
