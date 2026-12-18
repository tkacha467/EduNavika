# Sprint 8E — Research Dataset Quality, Feature Audit & Leakage Prevention

## 1. Research Authorization Integrity
- **Version-Bound Approval Records (`research_approval_records`):** An active `Institution` record or matching `institution.code` no longer establishes research authorization. `ResearchApprovalRecord` binds `approval_ref` + `protocol_version` to an explicit validity window (`valid_from`..`valid_until`), `verification_status` (`PENDING` / `VERIFIED` / `REVOKED`), `verified_by_user_id`, and `verified_at`.
- **Enforcement Points:** `LongitudinalAssessmentService.verify_research_authorization()` enforces `ResearchApprovalRecord` verification for `STRICT_RESEARCH` cycles, and `LongitudinalDatasetExporter.export()` blocks non-synthetic (`SCIENTIFIC_RESEARCH_DATA`) exports if any eligible observation lacks `institutional_authorization_externally_verified == True`.

## 2. Prediction Cutoff & Target Validity
- **Prediction Cutoff ($t_0$):** `LongitudinalCycle.r3_prediction_cutoff_at` (`R3.submitted_at`). All predictor features are strictly bounded by `timestamp <= t0` and `created_at <= t0` (preventing delayed-ingestion backfill leakage). R1/R2 round metrics additionally verify `submitted_at <= t0`.
- **Primary Binary Target:** `target_r4_delayed_recall_failure` (`1` if `R4.normalized_score < retention_failure_threshold`, else `0`), restricted to cycles passing R3 initial knowledge acquisition (`research_eligible == True`).
- **Censoring & Interventions:** Missing/expired R4 rounds remain `CENSORED_MISSING` (`target = None`) and are never imputed as forgetting. `sync_intervening_exposures()` distinguishes assigned/pending interventions (`TeacherAction.status == "ASSIGNED"`, `RevisionPlan.completion_state == PENDING`) from enacted/completed interventions; treated (`TREATED_INTERVENTION`) vs untreated (`VALID`) observations remain explicitly distinguishable. Uncontrolled external studying outside EduNavika remains an acknowledged unobserved confounder.

## 3. Audit of All 39 `MODEL_FEATURE_COLUMNS`

| # | Feature | Source | Timestamp Bound | Missing-Value Strategy | Predictive Relevance | Leakage Risk |
|---:|---|---|---|---|---|---|
| 1 | `r1_diagnostic_accuracy` | `LongitudinalRoundRecord(1).normalized_score` | `R1.submitted_at <= t0` | `None` + indicator #2; train-median impute | Baseline prior knowledge | **Low** (guarded `submitted_at <= t0`) |
| 2 | `r1_diagnostic_is_missing` | Derived from #1 | `<= t0` | Boolean (`False`/`True`) | Missingness pattern | **None** |
| 3 | `r3_immediate_accuracy` | `LongitudinalRoundRecord(3).normalized_score` | `R3.submitted_at == t0` | `None` (required for R3 anchor) | Immediate acquisition strength | **None** (defines $t_0$) |
| 4 | `prior_topic_attempts_count` | `LearningEvent` (topic, evaluative) | `ts <= t0, created_at <= t0` | `0` | Topic practice volume | **Low** (backfill-guarded) |
| 5 | `prior_topic_exposures_count` | `LearningEvent` (topic, all) | `ts <= t0, created_at <= t0` | `0` | Total topic exposure | **Low** (backfill-guarded) |
| 6 | `prior_topic_practice_count` | `LearningEvent` (`PRACTICE`) | `ts <= t0, created_at <= t0` | `0` | Guided/independent practice volume | **Low** |
| 7 | `prior_topic_revision_count` | `LearningEvent` (`REVISION`) | `ts <= t0, created_at <= t0` | `0` | Prior revision volume | **Low** |
| 8 | `prior_topic_accuracy` | `LearningEvent` (topic correctness) | `ts <= t0, created_at <= t0` | `None` + indicator #9; train-median impute | Cumulative topic mastery | **Low** |
| 9 | `prior_topic_accuracy_is_missing` | Derived from #8 | `<= t0` | Boolean | Cold-start indicator | **None** |
| 10 | `prior_ewma_topic_accuracy` | `LearningEvent` (EWMA $\alpha=0.3$) | `ts <= t0, created_at <= t0` | `None` + indicator #11; train-median impute | Recency-weighted mastery | **Low** |
| 11 | `prior_ewma_accuracy_is_missing` | Derived from #10 | `<= t0` | Boolean | Cold-start indicator | **None** |
| 12 | `prior_topic_accuracy_trend` | Second-half minus first-half accuracy ($\ge 4$ evals) | `ts <= t0, created_at <= t0` | `None` + indicator #13; train-median impute | Learning velocity | **Low** |
| 13 | `prior_topic_accuracy_trend_is_missing` | Derived from #12 | `<= t0` | Boolean | Insufficient-history flag | **None** |
| 14 | `prior_topic_hint_count` | `LearningEvent.hint_used` | `ts <= t0, created_at <= t0` | `0` | Scaffolding dependency | **Low** |
| 15 | `prior_topic_hint_rate` | `#14 / max(1, #4)` | `ts <= t0, created_at <= t0` | `0.0` | Normalized hint reliance | **Low** |
| 16 | `prior_global_attempts_count` | `LearningEvent` (all topics, evaluative) | `ts <= t0, created_at <= t0` | `0` | Overall platform engagement | **Low** |
| 17 | `prior_global_accuracy` | `LearningEvent` (all topics correctness) | `ts <= t0, created_at <= t0` | `None` + indicator #18; train-median impute | General learner proficiency | **Low** |
| 18 | `prior_global_accuracy_is_missing` | Derived from #17 | `<= t0` | Boolean | Cold-start indicator | **None** |
| 19 | `mean_response_time_ms` | `LearningEvent.response_time_ms` (winsorized $\le 180\text{s}$) | `ts <= t0, created_at <= t0` | `None` + indicator #22; train-median impute | Retrieval fluency | **Low** |
| 20 | `median_response_time_ms` | `LearningEvent.response_time_ms` | `ts <= t0, created_at <= t0` | `None` + indicator #22; train-median impute | Robust fluency | **Low** |
| 21 | `std_response_time_ms` | `pstdev` of winsorized topic latencies ($\ge 2$) | `ts <= t0, created_at <= t0` | `None` + indicator #22; train-median impute | Response stability | **Low** |
| 22 | `latency_is_missing` | Derived from #19–#21 | `<= t0` | Boolean | Missing-telemetry flag | **None** |
| 23 | `latency_winsorized_count` | Count clipped at `max_latency_ms` | `ts <= t0, created_at <= t0` | `0` | Distraction/outlier signal | **Low** |
| 24 | `delta_t_last_practice_days` | `(t0 - last topic event) / 86400` | `ts <= t0, created_at <= t0` | `None` + indicator #25; train-median impute | Topic recency | **Low** |
| 25 | `delta_t_last_practice_is_missing` | Derived from #24 | `<= t0` | Boolean | No-prior-interaction flag | **None** |
| 26 | `delta_t_last_success_days` | `(t0 - last correct topic event) / 86400` | `ts <= t0, created_at <= t0` | `None` + indicator #27; train-median impute | Time since successful recall | **Low** |
| 27 | `delta_t_last_success_is_missing` | Derived from #26 | `<= t0` | Boolean | No-prior-success flag | **None** |
| 28 | `mean_practice_gap_days` | Mean inter-event gap in days | `ts <= t0, created_at <= t0` | `None`; train-median impute | Spacing regularity | **Low** |
| 29 | `practice_consistency_cv` | `pstdev(gaps) / mean(gaps)` | `ts <= t0, created_at <= t0` | `None`; train-median impute | Cramming vs spaced practice | **Low** |
| 30 | `r2_active_practice_duration_seconds` | `LongitudinalRoundRecord(2).active_practice_duration_seconds` | `R2.submitted_at <= t0` | `None` + indicator #31; train-median impute | Guided practice effort | **Low** (guarded `submitted_at <= t0`) |
| 31 | `r2_active_practice_duration_is_missing` | Derived from #30 | `<= t0` | Boolean | Missing-duration flag | **None** |
| 32 | `r1_max_prior_exposure` | `max(RoundItemAssignment.prior_exposure_count)` for R1 | Assigned at R1 $\le t_0$ | `0` | Item familiarity control | **None** |
| 33 | `r3_max_prior_exposure` | `max(RoundItemAssignment.prior_exposure_count)` for R3 | Assigned at R3 $= t_0$ | `0` | Immediate item familiarity | **None** |
| 34 | `r3_difficulty_easy_frac` | Fraction of R3 items `EASY` | Assigned at R3 $= t_0$ | `0.0` | Assessment difficulty mix | **None** |
| 35 | `r3_difficulty_medium_frac` | Fraction of R3 items `MEDIUM` | Assigned at R3 $= t_0$ | `0.0` | Assessment difficulty mix | **None** |
| 36 | `r3_difficulty_hard_frac` | Fraction of R3 items `HARD` | Assigned at R3 $= t_0$ | `0.0` | Assessment difficulty mix | **None** |
| 37 | `scheduled_r4_target_delay_hours` | `AssessmentProtocol.r4_target_delay_hours` | Protocol config at $t_0$ | Required float | Intended retention horizon (distinct from `actual_r4_elapsed_delay_hours`) | **None** (scheduled, not realized) |
| 38 | `scheduled_r4_min_delay_hours` | `AssessmentProtocol.r4_min_delay_hours` | Protocol config at $t_0$ | Required float | Intended earliest R4 opening | **None** |
| 39 | `scheduled_r4_max_delay_hours` | `AssessmentProtocol.r4_max_delay_hours` | Protocol config at $t_0$ | Required float | Intended latest R4 closing | **None** |

## 4. Dataset Quality, Splitting & Scientific Training Gate
- **Quality Diagnostics (`LongitudinalDatasetDiagnosticsBuilder`):** Computes duplicate cycle counts, repeated `(pseudonym_id, topic_id)` counts, per-feature missingness and distributions (`min`, `max`, `mean`, `std`), invalid value detection (non-finite, out-of-range accuracies, negative counts/latencies, inverted schedule bounds), target imbalance ratio/minority class rate, and strict feature-key whitelist checks.
- **Splitting & Preprocessing:** `LongitudinalDatasetSplitter.split_student_grouped_temporal()` enforces zero `pseudonym_id` overlap and strict chronological cutoff separation. `TrainOnlyPreprocessor` fits medians, means, and standard deviations exclusively on `train_obs`.
- **Scientific Training Gate (`ScientificTrainingGate`):** Blocks `SYNTHETIC_TEST_FIXTURE`, unverified approvals, ineligible target leakage, duplicate/invalid/leakage-violating datasets, and requires explicit statistical power justification rather than arbitrary hardcoded sample-size cutoffs.
