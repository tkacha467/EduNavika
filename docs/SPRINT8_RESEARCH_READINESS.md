# EduNavika — Sprint 8A: Scientific Research Readiness & Runtime Preparation

**Date:** 2026-12-17
**Branch:** `feat/longitudinal-assessment-engine`
**Baseline Commit:** `a6dfa5f` (`738` backend passed, `5` skipped; `76` frontend passed)
**Alembic Head:** `j6e7f8a9b0c1`
**Persistent Runtime DB (`data/edunavika_runtime.db`):** `h4c5d6e7f8a9` (unmodified; SHA-256 `93E832709BA536D75979D3A1A2C305823C6DBA2489C2F3483D825179D96ECCED`)
**Protected Historical DB (`edunavika.db`):** `b2c3d4e5f6a7` (unmodified; SHA-256 `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`)

---

## 1. Runtime Migration Readiness (`data/edunavika_runtime.db`)

- **Verified Backup:** Created via `sqlite3.backup()` at `backups/runtime_backup_20261217_h4c5d6e7f8a9.db` (SHA-256 `1491CA9EA28AF61F74FA6EA3ED9DCAEE7459AC6DDA8F0C2B2F0E3929BDA3EEA8`).
- **Pre-Upgrade State:** Revision `h4c5d6e7f8a9`, `PRAGMA integrity_check = ok`, `0` FK violations, `44` tables (`users=3`, `standards=3`, `subjects=17`, `chapters=137`, `topics=511`, `learning_contents=473`, `mcq_questions=146`, `questions=602`, `revision_plans=0`, `teacher_actions=0`).
- **Disposable Clone Upgrade (`h4c5d6e7f8a9 -> j6e7f8a9b0c1`):** `PRAGMA integrity_check = ok`, `0` FK violations, `50` tables, `0` missing/extra tables vs ORM `Base.metadata.tables`, and 100% row preservation across all `10` checked tables.
- **Rollback Feasibility (`j6e7f8a9b0c1 -> h4c5d6e7f8a9`):** Clean downgrade restored `44` tables, `integrity_check = ok`, `0` FK violations, and identical row counts.
- **Readiness Verdict:** `READY_FOR_CONTROLLED_RUNTIME_UPGRADE` (deferred to Sprint 8B; persistent runtime DB remains untouched at `h4c5d6e7f8a9`).

---

## 2. Scientific Research Objectives & Capability Audit

### 2.1 Research Objectives
1. **Primary Objective:** Evaluate whether point-in-time learning telemetry anchored at Round 3 (`t0 = R3.submitted_at`) predicts **fixed-horizon delayed recall failure** at Round 4 (`r4_delayed_recall_failure = 1` when `r4_score < 0.60`) above heuristic/baseline predictors under student-grouped cross-validation (`GroupKFold`).
2. **Secondary Objective:** Measure post-R4 consolidation (`r5_consolidation_failure`) and separate intervening practice/revision exposure effects (`TREATED_INTERVENTION`) from pure retention decay.

### 2.2 Capability Status Matrix
- **Implemented:**
  - Five-round longitudinal protocol (`AssessmentProtocol`, `LongitudinalCycle`, `LongitudinalRoundRecord`, `RoundItemAssignment`, `InterventionExposure`, `ResearchPseudonym`).
  - `LongitudinalQuestionSelector` enforcing `STRICT_RESEARCH` disjoint unseen items with verified `language`, `reviewer_id`, `reviewed_at`, and `formal_assessment_eligible = True`.
  - Phase F leakage-free pipeline (`LongitudinalObservationBuilder`, `LongitudinalFeatureExtractor`, `LongitudinalDatasetDiagnosticsBuilder`, `LongitudinalPartitionValidator`, `LongitudinalDatasetExporter`).
  - Classical ML baseline scaffolding (`backend/app/domain/ml/`).
- **Partially Implemented:**
  - Pilot question bank (`66` `DRAFT` candidates in 1 of 5 target Grade 10 Science topics; `0/330` formally eligible).
  - Baseline ML evaluation harness (tested only on synthetic `SYNTHETIC_TEST_FIXTURE` data; `SCIENTIFIC_MODEL_TRAINING_READINESS: NOT_READY`).
- **Missing (Required Before Model Training):**
  - Human academic review, option-distribution balancing, and `formal_assessment_eligible = True` sign-off for `330` items across all `5` Grade 10 Science pilot topics (`66` items/topic: `R1=10`, `R2=15`, `R3=10`, `R4=10`, `R5=10`, `RESERVE=11`).
  - Real IRB/institutional approval references, verified guardian authorization, and participant consent records (`research_pseudonyms = 0`, `longitudinal_cycles = 0`).
  - Statistical power analysis, inter-round difficulty calibration, and negative-result reporting protocol.

---

## 3. Research Question-Bank Audit (`data/edunavika_runtime.db`)

- **Total `mcq_questions` in runtime DB:** `146` (`146/146` in `DRAFT` status; `0/146` `formal_assessment_eligible`; `0/146` have `reviewer_id`).
  - `80` legacy Grade 10 import items (`g10-ref-import:legacy-PUBLISHED`, `language = None`, demoted to `DRAFT` in Sprint 6B).
  - `66` representative pilot candidates (`pilot-bank-v2.0`, `language = 'en'`, all in topic `Chemical Reactions and Equations`, partitioned `R1=10`, `R2=15`, `R3=10`, `R4=10`, `R5=10`, `RESERVE=11`).
- **Critical Audit Findings:**
  1. **Formal Eligibility Shortfall:** `0 / 330` formally eligible items across the 5 pilot topics (`Chemical Reactions and Equations`, `Acids, Bases and Salts`, `Life Processes`, `Electricity`, `Light — Reflection and Refraction`).
  2. **Answer-Key Distribution Bias Defect:** All `66/66` (`100%`) `pilot-bank-v2.0` candidates currently have `correct_option = 'A'`. Option positions MUST be balanced across `A/B/C/D` during academic authoring/review before approval; otherwise a constant-`A` policy achieves 100% accuracy.
  3. **Stem Uniqueness & Source Provenance:** All `146` stems are unique (`146/146`) and `pilot-bank-v2.0` items link to `source_content_id`, but human domain-expert verification of scientific accuracy, distractor plausibility, and round-level difficulty equivalence (`R1`/`R3`/`R4`/`R5`) has not yet occurred.

---

## 4. Prediction Target, Feature & Leakage Audit

- **Cutoff Invariant (`t0 = R3.submitted_at`):** `LongitudinalFeatureExtractor.extract_at_r3_cutoff()` queries `LearningEvent.timestamp <= t0` and rejects late-recorded backfill (`created_at > t0`).
- **Feature Whitelist (`MODEL_FEATURE_COLUMNS`, `39` features):** Includes pre-`t0` R1/R3 accuracies, historical `LearningEvent` counts/EWMA/trends/hints, winsorized latency stats, spacing/recency (`delta_t_last_practice_days`, `delta_t_last_success_days`, `practice_consistency_cv`), R2 active duration, item difficulty/exposure metadata `<= t0`, and **scheduled** R4 horizon (`scheduled_r4_target_delay_hours`, `min`, `max`). Excludes PII, grouping IDs, `actual_r4_elapsed_delay_hours`, post-`t0` outcomes, and mutable heuristic tables (`TopicPerformance`, `ForgettingSignal`, `RevisionPlan`).
- **Target Validity (`TARGET_DEFINITION_VERSION = "v1.0-r4-recall-failure"`):**
  - **Fixed-Horizon vs. Time-to-Forgetting:** The pipeline models **fixed-horizon delayed recall failure** at the scheduled R4 window (`1` if `r4_score < 0.60` else `0`, plus continuous `r4_continuous_score` and `r4_score_delta_from_r3`), **not** continuous time-to-forgetting / survival hazard estimation.
  - **Missing Outcomes:** `EXPIRED` or `CENSORED_MISSING` R4 rounds map to `MISSING_DELAYED_ASSESSMENT` with `r4_delayed_recall_failure = None` (never imputed as forgetting).
  - **Intervention Separation:** Post-`t0` practice/revision/retrieval exposures are logged in `InterventionExposure` and flagged as `TREATED_INTERVENTION`.
  - **Synthetic Isolation:** `LongitudinalDatasetExporter.export()` defaults to `source_data_classification = "SYNTHETIC_TEST_FIXTURE"`, and institutional enrollment never substitutes for `ConsentStatus.CONSENTED` + `GuardianAuthorizationStatus.VERIFIED`.

---

## 5. Statistical Limitations, Pilot Methodology & Sprint 8B–8F Roadmap

- **Statistical Limitations:** Binary thresholding (`0.60`) discards within-pass/within-fail variance (mitigated by also logging `r4_continuous_score`); R4 non-response (`CENSORED_MISSING`) may be non-random (MNAR); small pilot sample sizes risk high variance in `GroupKFold` AUC/Brier estimates; and single-topic (`Chemical Reactions`) dominance in current drafts prevents cross-topic generalization until all 5 topics are populated.
- **Pilot Methodology:**
  1. Author & balance (`A/B/C/D`) `330` items (`66` x `5` topics) with independent human `REVIEWER` sign-off (`formal_assessment_eligible = True`).
  2. Obtain institutional approval reference (`institutional_approval_ref`), guardian verification, and explicit student consent (independent of classroom enrollment).
  3. Collect longitudinal R1–R5 cohorts, export pseudonymized `LongitudinalObservationRecord` datasets, and evaluate calibrated logistic/gradient-boosted models vs dummy/heuristic baselines using `GroupKFold` (by `pseudonym_id`) and temporal splits, reporting negative results transparently if predictors fail to beat baselines.
- **Sprint 8B–8F Roadmap:**
  - **Sprint 8B:** Controlled runtime DB upgrade (`h4c5d6e7f8a9 -> j6e7f8a9b0c1`), option-key balancing & pilot bank authoring workflow (`330` `DRAFT` candidates across 5 topics, human review queue ready).
  - **Sprint 8C:** Academic reviewer sign-off tooling for longitudinal round-eligibility & difficulty parity checks (without auto-approving content).
  - **Sprint 8D:** Consent/guardian governance workflow & pilot cohort readiness verification (`ResearchPilotReadinessService` all-green gate).
  - **Sprint 8E:** Leakage-audited baseline vs calibrated model training & `GroupKFold` evaluation harness (triggered only when `eligible_observations` threshold is met).
  - **Sprint 8F:** Scientific evaluation report, negative-result/calibration audit, and research release checkpoint.
