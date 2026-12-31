# EduNavika — Stage 1.7.22: NEET 2021 Reconciliation

- Paper: `NEET_2021_M4` | Raw rows: **`200`** | Canonical exact-text unique: **`199`** (`1` exact duplicate excess row, `1` group).
- Verification: `187` raw `VERIFIED` (`186` canonical), `13` `UNVERIFIED`.
- **Rights conflict retained fail-closed:** `rights_status='PENDING_LEGAL_REVIEW'` while legacy `publish_permission='APPROVED'`. Centralized `QuestionEligibilityPolicy` blocks all `200` rows from `STUDENT_PRACTICE`, `SCORED_EXAM`, and `PUBLIC_REDISTRIBUTION` (`0` eligible).
