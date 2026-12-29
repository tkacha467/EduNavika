# EduNavika — PR-05.1 Research Foundation Audit & Design

**Date:** 2026-12-28  
**Branch / Commit:** `main` @ `85da119` (`fix: harden longitudinal event recording and PR-04 reliability`, local, not pushed)  
**Mode:** Read-only scientific audit and design specification. Zero application source edits, zero model training, zero database mutations.

---

## 1. Evidence Status Legend

Every statement below is tagged with its exact evidentiary category:

- **[VERIFIED]** — directly observed in current code or read-only database inspection.
- **[ASSUMPTION]** — working scientific or operational assumption requiring empirical testing.
- **[PROPOSED]** — recommended PR-05 design pending approval and data availability.
- **[MISSING]** — required evidence not yet present in this repository or runtime database.
- **[BLOCKER]** — hard gate preventing valid domain model training or deployment.

---

## 2. Existing Architecture Inspection

### Reusable Components [VERIFIED]
- `backend/app/domain/prediction/longitudinal_contracts.py`: defines the frozen 39-feature whitelist (`MODEL_FEATURE_COLUMNS`), `LongitudinalTargetSet` (`TARGET_DEFINITION_VERSION = "v1.0-r4-recall-failure"`), `LongitudinalResearchMetadata`, `LongitudinalGovernanceInfo`, and `LongitudinalGroupingIds` (`pseudonym_id`, `topic_id`, `cycle_id`).
- `backend/app/domain/prediction/extractor.py`: `PointInTimeFeatureExtractor` filters strictly by `timestamp <= cutoff_timestamp`, never reads `TopicPerformance`/`ForgettingSignal`/`RevisionPlan`, sorts deterministically, and emits explicit missingness indicators.
- `backend/app/domain/prediction/target_validator.py`: `TargetValidityAuditor` distinguishes immediate retrieval (< 24h) from delayed retention and returns `DATA_NOT_YET_OBSERVABLE` when `learning_events` is empty.
- `backend/app/domain/prediction/temporal_retention_adapter.py`: `build_causal_temporal_features()` uses a strict min-heap keyed by `end_epoch` (`end_epoch <= current.start_epoch`), deterministic `blake2b` learner-level 70/15/15 split, and an explicit `EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS` blocklist.
- `backend/app/domain/prediction/external_research_adapter.py`: isolates external ASSISTments 2009–2010 interactions from EduNavika's active Std 11–12 curriculum.
- `backend/app/domain/prediction/research_inference_service.py`: SHA-256 artifact checksum verification, finite-numeric checks, history-sufficiency gate (`prior_skill_attempts >= 2`, `prior_skill_correct >= 1`), elapsed-hour OOD check (`[1.0, max_supported_elapsed_hours]`), and lazy `import joblib` (returning `MODEL_UNAVAILABLE` when `joblib` is absent).
- `backend/app/services/event_recorder.py` & `backend/app/api/v1/endpoints/learning_events.py`: hardened in commit `85da119` with SQLite `driver_connection` explicit `BEGIN` guard (preserving `auto_commit=False` rollback safety), durable unique `idempotency_key`, and deterministic `(timestamp DESC, id DESC)` pagination.

### Ground-Truth Runtime Database Volume (`data/edunavika_runtime.db`, read-only) [VERIFIED]
| Table | Row Count |
| :--- | ---: |
| `learning_events` | `0` |
| `topic_performances` | `0` |
| `longitudinal_cycles` | `1` |
| `longitudinal_round_records` | `5` |
| `intervention_exposures` | `0` |
| `mcq_questions` | `146` |
| `student_profiles` | `3` |

### Key Architectural & Environmental Gaps [BLOCKER / MISSING]
1. **Zero real longitudinal learner events [BLOCKER]:** `learning_events = 0` and `intervention_exposures = 0` in `data/edunavika_runtime.db`. EduNavika-domain forgetting models cannot be trained or validated yet.
2. **External benchmark ≠ domain validity [BLOCKER]:** Prior ASSISTments 2009–2010 and 2012–2013 benchmarks (`ED-ML-01/02/03`) cannot establish generalization to GSEB Standard 11–12 PCMB learners.
3. **Optional ML dependency absent [MISSING]:** `joblib` is not listed in `requirements.txt` or installed in `.venv` (`test_ed_ml_01_baselines.py` and `test_ed_ml_02_temporal_retention.py` cannot execute in this `.venv`).
4. **Missing local research bank fixture [MISSING]:** `data/staging/ed_pilot_03_research_bank.json` is git-ignored (`data/*`) and absent locally, blocking `test_ed_pilot_03_research_bank_integrity`.

---

## 3. Formal Research Problem Definition [PROPOSED]

- **Objective:** Given a learner's causal, point-in-time interaction history on a curriculum topic/skill up to cutoff `t0`, estimate the probability that the learner fails a subsequent **delayed** retrieval check after a scheduled spacing window (rather than immediate working-memory recall).
- **Observation unit:** `(pseudonym_id, topic_id, cycle_id)` anchored at `t0 = R3.submitted_at` for EduNavika five-round protocol data; `(learner_research_id, external_skill_id, start_epoch)` for external timestamped replay (`temporal_retention_adapter.py`).
- **Knowledge state definition [ASSUMPTION]:** Latent mastery is *not* directly observable; it is proxied solely by pre-`t0` evaluative performance (`r1_diagnostic_accuracy`, `r3_immediate_accuracy`, EWMA historical accuracy, hint rate, and latency).
- **Forgetting event definition:**
  - *Primary (EduNavika protocol):* Binary `r4_delayed_recall_failure` conditioned on prior acquisition at `R3` (distinguishes forgetting of acquired knowledge from never having acquired it).
  - *Proxy (external ASSISTments):* `target_incorrect = 1 - row.correct` on a follow-up event with `prior_skill_correct >= 1` and elapsed delay `>= min_elapsed_hours` (observational unsuccessful response, *not* pure cognitive forgetting).
- **Prediction horizon:** Scheduled R4 window known at `t0` (`scheduled_r4_target_delay_hours`, `min`, `max`), **never** the realized post-hoc R4 completion timestamp.
- **Minimum evidence before emitting a prediction:** Require explicit history sufficiency (`prior_skill_attempts >= 2` and `prior_skill_correct >= 1` in `research_inference_service.py`) plus valid consent/pseudonym/research-approval metadata for EduNavika cohort data. Otherwise emit `INSUFFICIENT_HISTORY` or `NOT_READY`.

---

## 4. Feature Audit & Leakage Classification

| Feature Concept | Existing Field / Source | Point-in-Time Safe (`<= t0`)? | Missing-Data Strategy | Leakage Risk | Expected Predictive Value |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Time since last practice | `delta_t_last_practice_days` / `elapsed_hours_since_last_skill` | Yes (`<= t0` / `start_epoch - last_end`) | Explicit `*_is_missing` flag | Low if derived from scheduled window / prior `end_epoch`; **HIGH** if actual future R4 timestamp used | High (subject to selection confounding noted in ED-ML-03) |
| Practice frequency | `prior_topic_practice_count`, `prior_skill_practice_frequency_per_day` | Yes | Count `0` when no prior events | Low | Moderate |
| Historical accuracy | `prior_topic_accuracy`, `prior_global_accuracy`, `r1_diagnostic_accuracy`, `r3_immediate_accuracy` | Yes | `*_is_missing` indicator | Low (strictly pre-`t0`) | High (top SHAP driver in ED-ML-03) |
| Accuracy trend | `prior_topic_accuracy_trend`, `prior_ewma_topic_accuracy` | Yes | `*_is_missing` indicator | Low | Moderate–High |
| Response time | `mean/median/std_response_time_ms`, `latency_winsorized_count` | Yes (prior events only) | `latency_is_missing` flag + winsorization | **HIGH** if current-attempt `ms_first_response` is included | Moderate |
| Hint usage | `prior_topic_hint_count`, `prior_topic_hint_rate` | Yes (prior events only) | Distinguish `NULL` (unavailable) vs explicit `0` (`hint_telemetry_available`) | **HIGH** if current-attempt `hint_count`/`bottom_hint` is included | Moderate |
| Skill / item difficulty | `r3_difficulty_easy/medium/hard_frac` | Yes (intended difficulty metadata) | Keep separate from empirical difficulty | Low | Moderate |
| Previous mastery (heuristic) | `TopicPerformance.mastery_state` | **EXCLUDED** | Do not feed aggregate mutable table into training | **HIGH** (mutable aggregate risks future contamination) | Excluded by invariant |
| Knowledge stability | Not yet empirically estimable | — | Marked **PROPOSED** once longitudinal R4/R5 data exists | High if computed over post-`t0` outcomes | High (future) |
| Session spacing | `mean_practice_gap_days`, `practice_consistency_cv`, `prior_mean_gap_hours`, `prior_gap_std_hours` | Yes | Missing flag / `-1.0` sentinel for `< 2` gaps | Low | Moderate |

**Explicitly excluded post-outcome / leaky features [VERIFIED]:**
- `correct`, `target_incorrect`, current-event `ms_first_response`, `hint_count`, `attempt_count`, `bottom_hint`, `actions`, `first_action`, `overlap_time`, affective detector columns (`Average_confidence(*)`) in `temporal_retention_adapter.py`.
- `actual_r4_elapsed_delay_hours`, `intervening_practice_count`, `intervening_revision_count`, `r4_retrieval_occurred` in `longitudinal_contracts.py` (stored under `meta_*` only, excluded from `MODEL_FEATURE_COLUMNS`).

---

## 5. Target, Split & Validation Design [PROPOSED]

- **Learner-level separation:** Zero learner overlap across train/validation/test (`GroupKFold` or deterministic `blake2b` learner split 70/15/15).
- **Temporal validation:** Strict chronological ordering within learner (`end_epoch <= current.start_epoch`) and cutoff alignment (`<= R3.submitted_at`). Evaluate forward-in-time cohorts separately from random learner splits.
- **Repeated observations:** Cluster-bootstrap CIs at the **learner level** (not row level) to respect within-learner correlation.
- **Class imbalance:** Monitor positive failure rate per subgroup and delay bin; report PR-AUC alongside ROC-AUC and do **not** apply synthetic oversampling inside validation/test splits.
- **Calibration & OOD:** Evaluate Brier Score, Log Loss, Expected Calibration Error (ECE), reliability curves, and subgroup calibration; compare Platt vs. Isotonic calibration strictly on held-out validation data. Flag unseen delay horizons (`< 1.0h` or `> max_supported_elapsed_hours`) as `OUT_OF_DISTRIBUTION`.
- **Domain transfer rule:** ASSISTments results are reported strictly as *external methodology validation*. GSEB Std 11–12 claims require prospective consented cohort data collected through EduNavika's R1–R5 protocol.

---

## 6. Baseline Model Sequence & Evaluation Metrics [PROPOSED]

1. **Logistic Regression** (interpretable linear baseline; checks monotonic/confounding relationships).
2. **Random Forest** (non-linear bagging baseline; note: verify Windows Smart App Control compatibility if running `sklearn.ensemble.RandomForestClassifier` in target environment).
3. **XGBoost** (regularized gradient boosting + native TreeSHAP).
4. **LightGBM** (fast histogram GBDT + native TreeSHAP).
- **Sequence models (LSTM / Transformer-KT):** **DEFERRED** until consented EduNavika longitudinal volume provides dense multi-session sequences per learner justifying sequence modeling over tabular causal features.

**Required evaluation metrics:** Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC (Average Precision), Brier Score, ECE + calibration plots, TreeSHAP/coefficient explainability, training time, and single/batch inference latency (p50/p95).

---

## 7. Production Safety Gates [VERIFIED]

- `ENABLE_RESEARCH_ADAPTIVE_API = False` (confirmed via runtime `settings`).
- `ALLOW_DEV_DEMO_FIXTURES = False` (confirmed via runtime `settings`).
- Production adaptive decisions remain `HEURISTIC_ONLY`.
- Artifact SHA-256 verification remains enforced in `research_inference_service.py`.
- Protected databases unchanged:
  - `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`

---

## 8. Recommended PR-05 Implementation Sequence & Acceptance Criteria

| Step | Scope | Acceptance Criteria |
| :--- | :--- | :--- |
| **PR-05.2** | Reconcile optional research ML test deps (`joblib` documentation/marker) & `ed_pilot_03_research_bank.json` skip-gate | Clean pytest collection with zero hard `ImportError`; missing local fixtures reported as `SKIPPED` with explicit reason |
| **PR-05.3** | Human academic review & consent pilot readiness for Std 11–12 R1–R5 bank | Approved, version-bound items + verified institutional approval + non-zero consented pilot cohort |
| **PR-05.4** | Domain dataset extraction & target validity audit on first real cohort | `TargetValidityAuditor` moves from `DATA_NOT_YET_OBSERVABLE` to quantified delayed-recall counts with `0` learner overlap |
| **PR-05.5** | Model comparison (LR → RF → XGB → LGBM) + calibration + subgroup fairness + TreeSHAP | Reproducible seed-locked run, learner-clustered bootstrap CIs, ECE/Brier/ROC-AUC/PR-AUC report, zero leakage assertions |
| **PR-05.6** | Shadow-mode review gate (no automatic production activation) | Formal owner review before any change to `ENABLE_RESEARCH_ADAPTIVE_API` |
