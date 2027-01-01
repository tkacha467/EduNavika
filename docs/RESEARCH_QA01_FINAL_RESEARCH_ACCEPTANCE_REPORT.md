# EduNavika — RESEARCH-QA-01 Final Research Acceptance Report

**Date:** 2027-01-01  
**Branch:** `feat/knowledge-decay-research-readiness`  
**Worktree:** `/Volumes/D-Drive/Developer/EduNavika-ml-ready`  
**Draft PR:** https://github.com/tkacha467/EduNavika/pull/5  
**Verdict:** **`RESEARCH ENGINEERING ACCEPTED WITH LIMITATIONS`** *(Research validation, privacy/export allowlist, censoring, and governance gates are hardened and frozen; `0` consented Std 11–12 learner observations exist, so `LEVEL 5–7` scientific validation remains blocked pending IRB approval and prospective data collection.)*

---

## 1. Confirmed Gaps Found & Narrow Fixes Applied

1. **Target Leakage & Temporal Split Gaps (`prospective_validation.py`):**
   - Added `TARGET_LEAKAGE_PREFIXES` (`target_`, `y_`, `r4_`, `r5_`, `actual_r4_`, `actual_r5_`, `future_`, `post_`) detection beyond static `EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS`.
   - Enforced `train <= val <= test` chronological split ordering and flagged `None` entries in `feature_timestamps` as temporal violations.
2. **Privacy, Nested PII & Pseudonymization Hardening (`research_export_validator.py`):**
   - Replaced static default salt in `pseudonymize_student_id()` with keyed HMAC-SHA256 requiring a non-default secret (`>= 16` chars), failing closed if missing.
   - Added `EXPORT_ALLOWLIST_KEYS` and recursive `contains_nested_pii()` / `validate_export_row_allowlist()` to reject unexpected fields, nested PII keys (`student_id`, `user_id`, `email`, `full_name`, `name`, `phone`, `address`, `dob`, `guardian_name`), and email-shaped strings.
   - Tightened `validate_consent_and_minor_safeguards()` to fail closed when `consent_version`, `institutional_approval_ref`, `consent_expires_at`, or `approval_expires_at` are missing.
3. **Metric Edge Cases & Subgroup Sample Sufficiency (`prospective_validation.py`):**
   - Added `_validate_binary_and_probs()` to reject empty inputs, `None`, `NaN`, `inf`, and non-binary labels (`bool` or values outside `{0, 1}`).
   - Added `single_class` and `minority_count` reporting in `compute_validation_metrics()`.
   - Flagged `insufficient_sample` (`n < min_subgroup_n`, default `30`) in `evaluate_subgroup_performance()` and blocked activation in `evaluate_activation_gate()` when any subgroup is underpowered.
4. **Censoring, Intervening Practice & Non-Causal Policy Guard (`prospective_validation.py`, `research_export_validator.py`):**
   - Computed `intervening_practice_count` between `pred_ts` and `assess_ts` during export and excluded `intervening_practice_count > 0` from clean delayed recall in `evaluate_dataset_eligibility()`.
   - Added `assignment_design` (`OBSERVATIONAL` vs `RANDOMIZED_TRIAL`), `is_causal_evidence`, and explicit `methodological_warning` (`OBSERVATIONAL_COMPARISON_NOT_CAUSAL`) to `compare_revision_policies()`.

---

## 2. Reproducible Prospective Research Protocol (Frozen Baseline)

- **Sample-Size Planning:** Minimum `200` observed eligible `R4` delayed-recall episodes for initial shadow gating (`>= 10` events per predictor parameter across `18` prospective features), with full `LEVEL 6` trial enrollment determined by cluster-adjusted power analysis accounting for learner-level intra-class correlation.
- **Uncertainty & Validation:** Learner-clustered bootstrap 95% confidence intervals on strictly learner-disjoint + chronologically held-out splits (`train <= val <= test`).
- **Baseline Comparisons:** Compare prospective `18`-feature calibrated models against (a) historical topic accuracy and (b) EduNavika's production heuristic spaced-repetition scheduler.
- **Acceptance Criteria:** `evaluate_activation_gate()` requires `integrity.valid`, `eligible_observed >= min_required_observations`, `roc_auc > baseline_roc_auc`, `ece10 <= 0.03`, and every adequately powered subgroup (`n >= 30`) achieving `roc_auc >= 0.60`.
- **Institutional Prerequisites:** Verified `ResearchApprovalRecord`, guardian authorization, minor assent, and non-withdrawn consent before any real learner observation enters research exports.

---

## 3. Remote Integration Status (Read-Only Fetch)

- `git fetch origin --prune` confirmed `origin/integration/isha-tushar-sync` remains at `fd85fc2` (`SYNC-02R.4`–`SYNC-05`). No merge or interference with Isha's workstream was performed.

---

## 4. Verification Evidence & Protected Database Checksums

- **`.venv-research` pytest (`test_research_qa01_regressions.py`, `test_data_ready01_longitudinal_export.py`, `test_ml_ready01_prospective_validation.py`, `test_ki*.py`):** **43 passed, 0 failed** (`4.00s`).
- **Core `.venv` pytest (`test_research_qa01_regressions.py`, `test_data_ready01_longitudinal_export.py`, `test_ml_ready01_prospective_validation.py`):** **11 passed, 0 failed** (`0.26s`).
- **`ruff check`:** **All checks passed!**.
- **Runtime Safeguards:** `HEURISTIC_ONLY` and `ENABLE_RESEARCH_ADAPTIVE_API=False` preserved; `0` real learner observations collected.
- **Protected Database Checksums (Unchanged):**
  - `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`
  - `data/edunavika_runtime.db`: `d926b85f115ce0fd491a1e8469652b2fa1ac5e7fe57aeadae2cbaf7ce794b2fb`
  - `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`
  - `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a`
