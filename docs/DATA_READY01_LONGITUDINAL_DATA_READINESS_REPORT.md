# EduNavika — DATA-READY-01 Longitudinal Data Readiness Report

**Date:** 2027-01-01  
**Branch:** `feat/knowledge-decay-research-readiness`  
**Worktree:** `/Volumes/D-Drive/Developer/EduNavika-ml-ready`  
**Draft PR:** https://github.com/tkacha467/EduNavika/pull/5  
**Verdict:** **`LONGITUDINAL DATA FRAMEWORK READY WITH LIMITATIONS`** *(Consent, minor safeguards, event deduplication, censoring, and pseudonymized export contracts are verified and connected to `ML-READY-01`; real learner collection remains disabled pending institutional approval and participant enrollment.)*

---

## 1. Existing Schema Inspection & Identified Gaps

Inspected `LearningEvent`, `TopicPerformance`, `RevisionPlan` (`backend/app/models/adaptive_models.py`), `Attempt` (`backend/app/models/assessment_models.py`), `LongitudinalCycle`, `LongitudinalRoundRecord`, `ResearchPseudonym`, `ResearchApprovalRecord` (`backend/app/models/longitudinal_models.py`), and `longitudinal_contracts.py`:

| Existing Asset | Current Coverage | Identified Prospective Research Gap | Resolution in `DATA-READY-01` |
|---|---|---|---|
| `LearningEvent` | Immutable event log with `timestamp`, `event_type`, `attempt_id`, `score`, `correctness`, `response_time_ms`, `hint_used`, unique nullable `idempotency_key` | Nullable `idempotency_key` allows legacy duplicates; no built-in future-timestamp / negative-latency export filter | Deterministic deduplication fallback + temporal/outcome anomaly filtering in `validate_and_deduplicate_event_sequence()` |
| `ResearchPseudonym` & `ResearchApprovalRecord` | Stores `consent_status`, `guardian_authorization_status`, `minor_assent_status`, `institutional_approval_ref`, `consent_expires_at`, `approval_expires_at`, `withdrawn_at` | No unified export gate combining minor assent, guardian auth, expiry, withdrawal, and `is_synthetic` exclusion | Enforced fail-closed via `validate_consent_and_minor_safeguards()` |
| `LongitudinalCycle` / `longitudinal_contracts.py` | Models `R1`–`R5`, `r4_observation_validity`, `MODEL_FEATURE_COLUMNS` | Needed direct pseudonymized export bridge into `ML-READY-01` `prospective_validation.py` | Added `export_pseudonymized_prospective_records()` returning `ResearchExportBundle` with `FeatureIntegrityResult` and `EligibilitySummary` |

No production database schemas were altered.

---

## 2. Event Provenance, Prediction Cutoffs, Censoring & Point-in-Time Guarantees

- **Provenance & Deduplication:** Events deduplicate on `idempotency_key` when present, or deterministically on `(student_id, topic_id, event_type, timestamp, attempt_id)`. Events with `timestamp > reference_time_utc`, negative `response_time_ms`, or non-boolean `correctness` are excluded and counted in `EventSequenceAudit`.
- **Prediction Cutoff (`t0`) vs. Assessment Timestamp (`t_assess`):** `export_pseudonymized_prospective_records()` enforces `ev.timestamp <= pred_ts` when computing `prior_skill_attempts`, `prior_skill_correct`, `prior_skill_accuracy`, and `prior_mean_response_time_ms`, and rejects episodes where `pred_ts > assess_ts` (`TEMPORAL_CUTOFF_INVERSION`).
- **Censoring & Mastery Eligibility:** Tracks `OBSERVED`, `RIGHT_CENSORED`, `DROPOUT`, and `INTERVENING_PRACTICE` explicitly, alongside `has_baseline_mastery` and `[1.0, 2160.0]`h horizon bounds via `ML-READY-01`'s `evaluate_dataset_eligibility()`.

---

## 3. Privacy-by-Design, Consent & Underage Learner Safeguards

- **Underage Safeguards:** When `is_minor=True`, export requires **both** `guardian_authorization_status == "AUTHORIZED"` and `minor_assent_status == "ASSENTED"`, alongside `consent_status == "CONSENTED"`, `withdrawn_at is None`, non-expired `consent_expires_at` / `approval_expires_at`, and `institutional_approval_verified=True`.
- **Data Minimization & Pseudonymization:** `PII_FORBIDDEN_EXPORT_KEYS` (`student_id`, `user_id`, `email`, `full_name`, `name`, `phone`) are stripped; learners are mapped to `pseudonym_id` (or `sha256` hash via `pseudonymize_student_id()`).
- **Withdrawal & Synthetic Isolation:** Withdrawn records (`CONSENT_WITHDRAWN`) and synthetic records (`SYNTHETIC_RECORD_EXCLUDED`) are excluded automatically. Real collection remains **disabled** pending approvals.

---

## 4. Synthetic Sequence Validation & ML-READY-01 Integration

Implemented in [`backend/app/domain/prediction/research_export_validator.py`](file:///Volumes/D-Drive/Developer/EduNavika-ml-ready/backend/app/domain/prediction/research_export_validator.py) and tested in [`backend/tests/test_data_ready01_longitudinal_export.py`](file:///Volumes/D-Drive/Developer/EduNavika-ml-ready/backend/tests/test_data_ready01_longitudinal_export.py):
- Validated duplicate submission handling, future-timestamp rejection, negative response-time filtering, withdrawn/synthetic/minor-consent exclusion, post-`t0` event isolation, and end-to-end connection to `audit_prospective_feature_integrity()` and `evaluate_dataset_eligibility()`.

---

## 5. Unresolved Requirements (External Approvals & Future Data)

1. **Institutional Ethics / IRB Approval:** Verified `ResearchApprovalRecord` entries from participating institutions.
2. **Guardian Consent & Minor Assent:** Signed `PILOT_CONSENT_AND_ASSENT_FORMS.md` workflows before activating longitudinal collection.
3. **Real Learner Participation:** `0` consented Std 11–12 longitudinal observations currently exist.
4. **Future Schema / Migration Alignment:** Any `INT-03` curriculum schema (`p1q2r3s4t5u6` syllabus mapping) must be reconciled before mapping exported `topic_id`s to canonical GSEB syllabus units.

---

## 6. Verification & Protected Database Checksums

- **`.venv-research` pytest (`26 passed, 0 failed`, `2.12s`):**
  - `test_data_ready01_longitudinal_export.py` (`3` passed)
  - `test_ml_ready01_prospective_validation.py` (`4` passed)
  - `test_ki01_knowledge_intelligence_validation.py` (`12` passed)
  - `test_ki04_governance_and_lineage.py` (`3` passed)
  - `test_ki06_calibration_and_contracts.py` (`2` passed)
  - `test_ki09_acceptance_and_security.py` (`2` passed)
- **Core `.venv` pytest (`7 passed, 0 failed`, `0.23s`):**
  - `test_data_ready01_longitudinal_export.py` (`3` passed) + `test_ml_ready01_prospective_validation.py` (`4` passed)
- **Ruff (`research_export_validator.py`, `test_data_ready01_longitudinal_export.py`):** `All checks passed!`.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`
