# EI-7B.2 — Versioned Examination Marking & Scoring Engine

**Date:** 2026-12-23  
**Mode:** Code & disposable `TEST_ONLY` verification (zero runtime DB writes, zero migrations, zero commits)  
**Status:** **`IMPLEMENTED_VERIFIED / FAIL_CLOSED`**

---

## 1. Summary of Changes

| File | Change |
|---|---|
| [marking_policies.py](file:///D:/EduNavika/backend/app/domain/marking_policies.py) | New declarative `MARKING_POLICY_REGISTRY` covering **NEET UG, JEE Main, and JEE Advanced (2015–2026)** with explicit `official_source_reference` on every verified policy, fail-closed `resolve_marking_policy()` raising `UnresolvedMarkingPolicyError` on unverified/`PENDING`/`UNRESOLVED_POLICY`/unknown IDs, `evaluate_question_with_policy()`, and `apply_optional_section_caps()`. |
| [competitive_assessment_service.py](file:///D:/EduNavika/backend/app/services/competitive_assessment_service.py) | Added `CompetitiveScoringEngine.evaluate_matching()`, `evaluate_mcq_multiple()` alias, and `evaluate_with_policy()`. Snapshots `_scoring_policy_version` and `_official_status` into session questions, blocks unresolved/pending policies in `submit_assessment()`, and persists immutable `marking_policy_snapshots` inside `submission_payload`. |
| [chapter_exam_service.py](file:///D:/EduNavika/backend/app/services/chapter_exam_service.py) | Fixed broken `evaluate_mcq_multiple` / `evaluate_numerical` calls inside `_evaluate_question_response()` by routing policy-bound questions through `evaluate_question_with_policy()` and adding `MATCHING` + `MCQ_MULTIPLE` + correct numerical argument binding for legacy questions. Snapshots `_evaluation_policy`, `_scoring_policy_version`, and `_official_status`. |
| [pyq_identity.py](file:///D:/EduNavika/backend/app/domain/pyq_identity.py) | Removed **`PUBLIC_OFFICIAL_KEY`** from `CLEARED_PUBLICATION_RIGHTS` so official answer-key availability alone never authorizes question redistribution. |
| [pyq_processing_engine.py](file:///D:/EduNavika/backend/app/services/pyq_processing_engine.py) | Updated `ingest_jee_main_paper()` to check `is_rights_cleared(rights_status)` instead of `rights_status in ("PUBLIC_OFFICIAL_KEY", "CLEARED")`. |
| [test_ei7b2_versioned_exam_scoring.py](file:///D:/EduNavika/backend/tests/test_ei7b2_versioned_exam_scoring.py) | Focused verification covering registry source refs, unresolved policy blocking, all question types, partial credit, tolerance, optional section caps, immutable snapshots, and `PUBLIC_OFFICIAL_KEY` fail-closed semantics. |

---

## 2. Declarative Policy Coverage (2015–2026)

- **Verified Policies (with official source references):**
  - `NEET_UG_2015_2020_V1` (`+4/-1/0`)
  - `NTA_NEET_2021_V1` / `NEET_UG_2021_2024_V1` (`+4/-1/0`, `SEC_B` optional cap `10`)
  - `JEE_MAIN_2015_2019_V1` (`+4/-1/0`)
  - `JEE_MAIN_2020_V1` (SCQ `+4/-1`, Numerical `+4/0`)
  - `JEE_MAIN_2021_V1` (SCQ `+4/-1`, Numerical `+4/0`, `SEC_B` optional cap `5`)
  - `JEE_MAIN_2022_2024_V1` (SCQ `+4/-1`, Numerical `+4/-1`, `SEC_B` optional cap `5`)
  - `JEE_MAIN_2025_V1` (SCQ `+4/-1`, Numerical `+4/-1`, mandatory)
  - `JEE_ADV_SCQ_PLUS3_MINUS1_V1`, `JEE_ADV_MCQ_MULTI_PARTIAL_V1` (`+4/+3/+2/+1/0/-2`), `JEE_ADV_NUMERICAL_PLUS3_ZERO_V1`, `JEE_ADV_NUMERICAL_PLUS4_ZERO_V1`, `JEE_ADV_MATCHING_PLUS3_MINUS1_V1`
  - Legacy aliases: `NTA_SCQ_PLUS4_MINUS1`, `NTA_NUMERICAL_PLUS4_MINUS1`
- **Explicitly Unverified / Blocked:**
  - `NEET_UG_2025_2026_PENDING`, `JEE_MAIN_2026_PENDING`, `UNRESOLVED_POLICY`, `*_PENDING`, unknown/missing IDs → raise `UnresolvedMarkingPolicyError` during official scoring.

## 3. Rights Semantics Correction (`PUBLIC_OFFICIAL_KEY`)
Official answer-key availability (`PUBLIC_OFFICIAL_KEY`) does **not** grant redistribution rights for examination question stems, diagrams, or options. It now fails closed in both `is_rights_cleared()` and `ingest_jee_main_paper()`.

## 4. Verification Evidence
- **Pytest (EI-7B.2 + EI-7B.1):** **`8 passed, 4 warnings in 5.37s`** (exit code `0`).
  - `test_ei7b2_registry_source_references_and_fail_closed_unresolved` — **PASSED**
  - `test_ei7b2_all_question_types_partial_credit_tolerance_dropped_and_caps` — **PASSED**
  - `test_ei7b2_immutable_snapshot_and_unresolved_policy_blocks_scoring` — **PASSED**
  - `test_ei7b2_public_official_key_fails_closed_for_redistribution` — **PASSED**
  - All 4 `test_ei7b1_pyq_governance_identity.py` tests — **PASSED**
- **Ruff:** `All checks passed!` across all 6 EI-7B.2 files.
- **Database Hashes (Untouched):**
  - `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - `D:\EduNavika\data\edunavika_runtime.db`: `282FBB2D7AC7B26E50D611B9A3010607B7FC62C6E4F1554CDCDA9E3AF0E4CB04`
