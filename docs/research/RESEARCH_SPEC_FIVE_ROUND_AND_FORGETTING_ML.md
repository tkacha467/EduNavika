# Research Specification: Five-Round Longitudinal Assessment & Forgetting Prediction (Phase E.1)

**Status:** `READY_FOR_ARCHITECTURE_REVIEW` (Design & Protocol Specification — Not Yet Implemented)  
**Target Branch:** `feat/longitudinal-assessment-engine` (branched from `chore/phase-d-foundation-checkpoint` @ `289ba2a`)  
**Scope:** M.Sc. Data Science Research Architecture & Commercial EdTech Longitudinal Assessment Specification

---

## 1. Current Repository & Research Baseline

### 1.1 Implemented Operational Intelligence (Phases 0–D)
The existing codebase provides deterministic operational heuristics and leakage-aware dataset tooling, **not** a longitudinal assessment controller or trained forgetting-prediction model:
- **Mastery Triage (`backend/app/services/knowledge_model.py`):** `KnowledgeModelService` classifies `(student_id, topic_id)` into `UNASSESSED`, `NOVICE`, `DEVELOPING` ($\ge 3$ attempts, $\ge 50\%$ accuracy), `PROFICIENT` ($\ge 3$, $\ge 70\%$), or `MASTERED` ($\ge 5$, $\ge 85\%$) using `TopicPerformance` and `LearningEvent`. `learning_pace` is intentionally `None` (`backend/app/schemas/knowledge_profile.py:26`).
- **Heuristic Decay Detection (`backend/app/domain/decay_engine/`):**
  - `LongitudinalDecayDetector` scans evaluative `LearningEvent` gaps $\ge \text{min\_delay\_days}$ (`7.0` days) for `ACCURACY_DROP_POST_DELAY` (baseline $\ge 70\%$, post-delay $\le 60\%$), `LATENCY_SPIKE_POST_DELAY` ($\ge 2.0\times$), and `CONSECUTIVE_POST_MASTERY_FAILURES`.
  - `EvidenceStrengthEvaluator` scores 7 observable factors into `STRONG` ($\ge 5$), `MODERATE` ($\ge 3$), or `WEAK`.
  - `SpacedRepetitionScheduler` schedules `RevisionPlan` entries using `[1, 3, 7, 14, 30]`-day baseline intervals; `SignalLifecycleStateMachine` resolves signals only when revision `correctness == True` and `score >= 80.0`.
- **Point-in-Time ML Pipeline (`backend/app/domain/prediction/`):**
  - `PointInTimeFeatureExtractor` queries strictly `LearningEvent` where `timestamp <= cutoff_utc` (never `TopicPerformance`, `ForgettingSignal`, or `RevisionPlan`), computing recency, cumulative volume, EWMA accuracy ($\alpha = 0.3$), winsorized response latency (`max_latency_ms = 180000`), hint usage, intervening activity, and static curriculum metadata.
  - `CausalDatasetGenerator` enforces `T_cutoff = target_dt - 1ms` and `lead_time > min_lead_time_seconds`.
  - `TargetValidityAuditor` classifies lead times into immediate (`<10m`), short delay (`10m–24h`), medium spaced (`1–7d`), and long spaced (`>=7d`), warning if `immediate_fraction > 0.50` and requiring `delayed_retention_count >= 10` for `can_model_forgetting=True`.
- **Research Boundary:** Heuristic `ForgettingSignal` records are **operational triage indicators**, never calibrated forgetting probabilities or ground-truth ML labels.

---

## 2. Research Objectives & Precise Research Question

### 2.1 Primary & Secondary Objectives
- **Primary Objective:** Design a server-authoritative longitudinal assessment engine that collects valid, causally ordered evidence for (1) initial knowledge, (2) knowledge acquisition, (3) learning improvement, (4) immediate mastery, (5) delayed retention, (6) knowledge forgetting, (7) knowledge stability, and (8) personalized revision requirements.
- **Secondary Objectives:**
  - Separate *failure to acquire* from *post-acquisition forgetting*.
  - Prevent repeated-item memorization from inflating delayed retention estimates.
  - Distinguish *untreated natural forgetting* from *post-intervention/post-revision retention*.
  - Produce pseudonymized, point-in-time-safe longitudinal datasets for Phase F–G modelling.

### 2.2 Primary Research Question
> Given a learner's causally ordered historical interactions with a specific curriculum topic up to immediate post-learning mastery ($t_{\text{cutoff}} = t_{\text{R3,submit}}$), can a supervised or survival model estimate the probability of unsuccessful delayed recall at a controlled future horizon ($t_{\text{R4}} \in [t_{\text{R3}} + \Delta t_{\min}, t_{\text{R3}} + \Delta t_{\max}]$) accurately enough to trigger personalized revision before retention falls below a mastery threshold?

### 2.3 Formal Definitions & Inclusion Criteria
| Concept | Formal Definition |
|---|---|
| **Prediction Unit** | Tuple `(pseudonym_id, topic_id, cycle_id)` evaluated at $t_{\text{cutoff}} = t_{\text{R3,submit}}$. |
| **Observation Unit** | A single server-validated `LongitudinalRoundRecord` (or its assigned `RoundItemAssignment` items) with `observation_validity == VALID`. |
| **Learning Episode** | One `LongitudinalCycle` for `(student_id, topic_id)` spanning Round 1 through Round 5 under an immutable `AssessmentProtocol` version. |
| **Skill / Topic Identity** | Canonical `topics.id` (FK `topics`), paired with `question_version` and `language` on assigned items. |
| **Prediction Cutoff** | Server UTC timestamp $t_{\text{R3,submit}}$ when Round 3 completes. No post-$t_{\text{R3,submit}}$ telemetry may enter features for Round 4 prediction. |
| **Target Assessment Time** | Server UTC timestamp $t_{\text{R4,submit}}$ (or $t_{\text{R4,start}}$ for elapsed-delay calculation $\Delta t_4 = t_{\text{R4,start}} - t_{\text{R3,submit}}$). |
| **Retention Outcome** | Observed Round 4 score / correctness on unseen comparable items, interpreted conditional on Round 3 acquisition. |
| **Eligible Prediction Population** | Cycles where the learner completed Round 3 with `R3_score >= r3_mastery_threshold` (provisional `0.60`), establishing prior acquisition before measuring forgetting. |
| **Failure to Acquire vs. Forgetting** | If `R3_score < r3_mastery_threshold`, low Round 4 performance reflects *failure to acquire* (excluded from pure-forgetting labels). *Forgetting* requires `R3_score >= r3_mastery_threshold` followed by delayed recall decline. |
| **Observed Recall Failure vs. Inferred Latent Forgetting** | *Observed recall failure* is a concrete incorrect item/low Round 4 score under specific item difficulty and guessing noise. *Latent forgetting* is an unobservable cognitive construct inferred probabilistically from observed recall failure given prior mastery and item equivalence. |

**Scientific Limitations & Explicit Phase E.2 Refinements:**
1. **Unsuccessful acquisition is distinct from forgetting:** Cycles with `R3_score < r3_mastery_threshold` (`0.60` provisional) are classified as *failure to acquire* and excluded from pure-forgetting labels.
2. **Observed recall failure is an imperfect proxy for latent forgetting:** MCQ guessing (`~25%` on 4-option SCQ), item difficulty variance, and momentary slips mean observed R4 failure is a noisy indicator of latent memory decay.
3. **Coarse measurement resolution on 5-item forms:** A 5-item binary-scored form has only `0.20` step granularity (`0.0, 0.2, 0.4, 0.6, 0.8, 1.0`) and substantial binomial variance; larger configurable item counts are supported by `assessment_protocols`.
4. **R4 retrieval and feedback influence R5 retention:** Attempting R4 (testing effect) and viewing any post-R4 feedback/revision directly alter R5 outcomes; `intervention_exposures` explicitly records R4 retrieval and post-R4 activity so untreated vs. R4-retrieved/treated R5 observations are never conflated.
5. **Missing delayed assessments are not negative retention outcomes:** An expired/missed R4 (`CENSORED_MISSING`) must never be imputed as `forgetting = 1`.
6. **Missing observations are not automatically valid survival-analysis censoring events:** Voluntary dropout/attrition may be informative (MNAR) rather than non-informative right censoring; survival models must audit missingness mechanisms separately.
7. **Observation quality is separate from lifecycle state and intervention context:** `lifecycle_state` tracks operational state (`IN_PROGRESS`, `COMPLETED`, `EXPIRED`, `WITHDRAWN`), `observation_validity` tracks data quality (`VALID`, `CENSORED_MISSING`, `INVALID_TIMING`, etc.), and `intervention_exposures` tracks treatment context.
8. **Scheduled prediction horizon vs. realized delay:** `available_at` / `r4_target_delay_hours` (scheduled horizon) and `R4.started_at - R3.submitted_at` (actual realized delay) are persisted separately.
9. **Primary prospective prediction cutoff:** The primary cutoff is $t_0 = t_{\text{R3,submit}}$ (Round 3 completion), **not** immediately before Round 4. Events sharing `t_0` require deterministic tie-breaking (`sequence_order` / `id` / explicit pre-cutoff flag) rather than assuming timestamp equality proves pre-cutoff availability.
10. **Author-assigned difficulty is not calibrated difficulty:** `QuestionDifficulty` (`EASY`/`MEDIUM`/`HARD`) is uncalibrated metadata.
11. **No fixed sample-count threshold guarantees IRT calibration:** Reaching an arbitrary response count (e.g. `200` responses) does not by itself guarantee valid 1PL/2PL IRT fit without model diagnostics, identifiability, and invariance checks.
12. **Preliminary availability vs. scientific sufficiency:** `TargetValidityAuditor`'s `>= 10` delayed observations check is only a minimum software availability gate, **not** sufficient statistical power for model training or scientific claims.

### 2.4 Empirical Question-Bank Feasibility Baseline (`edunavika.db` Read-Only Audit)
A read-only audit of the protected historical database (`edunavika.db`) shows:
- `1,129` total curriculum topics, with `80` `PUBLISHED` Grade 10 `mcq_questions` (`27` `EASY`, `36` `MEDIUM`, `17` `HARD`; `0` missing `source_content_id`; max `8` approved items in any single topic; `0` topics with `>= 20` or `>= 40` disjoint approved items) plus `272` verified Grade 11–12 competitive `questions` (`200` `SCQ`/`RECONCILED_OFFICIAL_NTA`, `48` `SCQ`/`VERIFIED_PRIMARY_SOURCE`, `24` `MCQ_MULTI`/`VERIFIED_PRIMARY_SOURCE`).
- **Design Consequence:** Phase E.2 **must** support configurable item counts per protocol version, immutable item snapshots (`question_version` + `content_snapshot_json`), and `prior_exposure_count` tracking so future E.3 item selection can gracefully handle limited per-topic pools without fabricating AI questions.

---

## 3. Proposed Five-Round Longitudinal Protocol

> [!NOTE]
> The parameters below are **provisional engineering & research design candidates** requiring empirical pilot validation, not immutable scientific constants.

| Round | Name | Purpose | Item & Interaction Rules | Scoring & Timing |
|---|---|---|---|---|
| **R1** | **Diagnostic Baseline** | Measure initial knowledge, misconceptions, and prior exposure | `N_R1` (e.g., `5`) unseen topic items from stratum `DIAGNOSTIC`; **no hints**, no immediate answer reveal until submit | Normalized score $[0,1]$; server UTC `started_at`, `submitted_at`, per-item `response_time_ms` |
| **R2** | **Guided Learning & Practice** | Measure acquisition behavior, hints, latency, and explanation exposure | **Learning phase, not formal assessment.** Hints, worked explanations, and multiple practice attempts allowed (`EventType.PRACTICE` / `LEARN`) | Tracks `practice_attempts`, `hint_usage_count`, `active_learning_seconds`, and accuracy trajectory |
| **R3** | **Immediate Post-Learning Assessment** | Establish evidence of immediate mastery using comparable unseen items | `N_R3` (e.g., `5`) **unseen** items (`question_id` disjoint from R1/R2); no hints; answers withheld until submit | Sets `t_cutoff = R3.submitted_at`; `R3_score >= 0.60` qualifies cycle for forgetting analysis |
| **R4** | **Delayed Recall Assessment** | Measure natural retention after a controlled delay | `N_R4` (e.g., `5`) **unseen** comparable items; no hints; tracks intervening R2/revision exposure | Earliest: `R3 + 5d` (`120h`), Target: `R3 + 7d` (`168h`), Late expiry: `R3 + 10d` (`240h`) |
| **R5** | **Consolidation Assessment** | Measure longer-term stability and post-revision retention | `N_R5` (e.g., `5`) **unseen** items (or tracked-exposure fallback if bank exhausted) | Earliest: `R3 + 18d` (`432h`), Target: `R3 + 21d` (`504h`), Late expiry: `R3 + 28d` (`672h`) |

### 3.1 Round 4 & Round 5 Governance Policies
- **Intervening Practice / Revision:** Any `PRACTICE`, `LEARN`, or `REVISION` event on the same `topic_id` between $t_{\text{R3,submit}}$ and $t_{\text{R4,start}}$ is **permitted for ethical education** (never block a student from studying), but is logged in `intervention_exposures` and increments `intervening_practice_count` / `intervening_revision_count`. Untreated natural forgetting (`intervening_revision_count == 0`) and revision-treated retention (`intervening_revision_count > 0`) are **never pooled without explicit stratification/treatment indicators**.
- **Late Completion Policy:** Completions inside `[min_delay, max_delay]` are `VALID` (with exact `elapsed_delay_hours` recorded as a continuous covariate); completions after `max_delay` transition the round to `EXPIRED` (or `INVALID_TIMING` if a grace submission occurs), excluded from fixed-horizon binary labels but usable in continuous-time/survival models.
- **Missed R4 & R5 Follow-Up Policy:** If R4 expires (`now > r4.expires_at` without submission), R4 transitions to `lifecycle_state = EXPIRED` and `observation_validity = CENSORED_MISSING` (never `forgetting = 1`). Crucially, **missing R4 does NOT permanently terminate the cycle**: the server records that R4 retrieval did not occur (`r4_retrieval_occurred = False`) and keeps R5 eligible to open at its scheduled window (`R3.submitted_at + r5_min_delay_hours`) until R5 completes or expires. Cycle expiration occurs only when no remaining follow-up opportunities remain.
- **R4 Retrieval Exposure for R5:** When R4 *is* completed (or feedback is viewed), an `InterventionExposure` (`ASSESSMENT_RETRIEVAL` / `ASSESSMENT_FEEDBACK`) is recorded so R5 analyses always distinguish R4-retrieved cycles from R4-missed cycles.

---

## 4. Scientific Justification & Interval Trade-Offs

### 4.1 Verified Literature Foundations
1. **Ebbinghaus, H. (1885 / trans. 1913).** *Memory: A Contribution to Experimental Psychology.* Teachers College, Columbia University. Established non-linear (exponential/power-law) forgetting over retention intervals and savings upon relearning.
2. **Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T., & Rohrer, D. (2006).** Distributed practice in verbal recall tasks: A review and quantitative synthesis. *Psychological Bulletin*, 132(3), 354–380. Demonstrated that optimal inter-study lag scales with the desired retention interval (typically ~10–20% of the retention interval for longer delays).
3. **Roediger, H. L., & Karpicke, J. D. (2006).** Test-enhanced learning: Taking memory tests improves long-term retention. *Psychological Science*, 17(3), 249–255. Showed retrieval practice (testing) slows forgetting relative to passive restudy, motivating explicit separation of R2 guided practice from R3/R4 retrieval tests.
4. **Corbett, A. T., & Anderson, J. R. (1995).** Knowledge tracing: Modeling the acquisition of procedural knowledge. *User Modeling and User-Adapted Interaction*, 4(4), 253–278. Formalized latent binary mastery transitions (BKT) assuming no forgetting—highlighting why forgetting requires explicit temporal decay modelling.
5. **Settles, B., & Meeder, B. (2016).** A trainable spaced repetition model for language learning. *Proceedings of ACL 2016*, 1848–1858. Introduced Half-Life Regression (HLR), modelling recall probability $p = 2^{-\Delta / h}$ as a function of elapsed time $\Delta$ and interaction features.
6. **Piech, C., Bassen, J., Huang, J., Ganguli, S., Sahami, M., Guibas, L. J., & Sohl-Dickstein, J. (2015).** Deep Knowledge Tracing. *Advances in Neural Information Processing Systems (NeurIPS)*, 28. Demonstrated sequence modelling over longitudinal student interactions while highlighting item-ID memorization and calibration risks.
7. **Rubin, D. B. (1976).** Inference and missing data. *Biometrika*, 63(3), 581–592. Formalized MCAR, MAR, and MNAR missingness mechanisms—establishing why missed delayed assessments cannot be imputed as recall failures.

### 4.2 Interval Trade-Off Analysis (Evidence vs. Project Assumptions)
- **Why not 1–3 days for R4?** Short delays (1–3d) capture high completion rates and low attrition, but yield low forgetting variance (ceiling effect on recently learned concepts) and risk measuring short-term consolidation rather than durable retention.
- **Why provisional ~7d (window `5–10d`) for R4 and ~21d (window `18–28d`) for R5?** Aligns with `LongitudinalDecayDetector` (`min_delay_days = 7.0`) and `SpacedRepetitionScheduler` (`[1, 3, 7, 14, 30]`), produces measurable forgetting variance within a single academic semester/term, and bounds student attrition.
- **Evidence vs. Assumption Boundary:** That delayed recall decays monotonically with time and requires spaced intervals is **evidence-supported** (Ebbinghaus, Cepeda et al., Settles & Meeder). Specific cutoffs (`5–10d`, `18–28d`, `R3 >= 0.60`, `5 items/round`) are **project-specific operational assumptions** to be calibrated empirically in Phase E.5/F.

---

## 5. Existing Entity & Service Reuse Matrix

| Existing Entity / Service | Decision | Justification |
|---|---|---|
| `LearningEvent` (`learning_events`) | **REUSE (Extend via `event_metadata` / optional FK)** | Single immutable append-only telemetry stream; avoids duplicate event pipelines and preserves `PointInTimeFeatureExtractor` compatibility. |
| `MCQQuestion` (`mcq_questions`) & `Topic` (`topics`) | **REUSE** | Canonical item bank and curriculum taxonomy; item assignments reference `mcq_questions.id` + `updated_at`/version hash. |
| `Attempt` & `Answer` (`attempts`, `answers`) | **REUSE (Optional link) or Dedicated `LongitudinalRoundRecord`** | `Attempt` requires `assessment_id` (teacher-created `Assessment` FK NOT NULL). Rather than creating synthetic `TeacherProfile`-owned `Assessment` rows for automated cycles, `LongitudinalRoundRecord` is cleaner; `Attempt` remains untouched for teacher assessments. |
| `CompetitiveAssessmentSession` / `Response` | **DO NOT REPURPOSE** | Designed for timed JEE/NEET mocks (`+4/-1`, JEE Adv partial credit, `chapter_id`/`paper_id`), lacking `round_type`, `cycle_id`, `observation_validity`, and delayed windows. |
| `TopicPerformance`, `ForgettingSignal`, `RevisionPlan` | **DO NOT USE AS ML FEATURES OR LABELS** | Mutable/post-hoc operational aggregates and heuristics; querying them for ML features causes target leakage. |
| `KnowledgeModelService` & `AdaptivePracticeService` | **REUSE FOR R2 / OPERATIONAL UI** | R2 guided practice reuses `AdaptivePracticeService` and `EventRecorderService`; R1/R3/R4/R5 formal rounds use a dedicated `LongitudinalAssessmentService`. |
| `PointInTimeFeatureExtractor`, `CausalDatasetGenerator`, `TargetValidityAuditor` | **REUSE & EXTEND (Phase F)** | Already enforce `timestamp <= cutoff_utc`; Phase F extends `CausalDatasetGenerator` to pair `R3_cutoff` features with `R4`/`R5` `VALID` labels. |

---

## 6. Domain Architecture, State Machine & Proposed Schema

### 6.1 Server-Authoritative State Machine
Lifecycle state (`lifecycle_state`) and research validity (`observation_validity`) are **strictly decoupled**:

```text
Cycle Lifecycle:
  NOT_STARTED -> IN_PROGRESS (R1..R3) -> AWAITING_DELAYED_ASSESSMENT (waiting R4/R5)
      -> COMPLETED (R5 submitted) | EXPIRED (window missed) | WITHDRAWN (participant opt-out)

Round Lifecycle (per Round 1..5):
  NOT_STARTED -> AVAILABLE (server UTC >= available_at & prior required round COMPLETED)
      -> IN_PROGRESS (round started; immutable RoundItemAssignment snapshot created)
      -> INTERRUPTED (app/browser restart; recoverable while now <= expires_at)
      -> COMPLETED (submitted inside window; observation immutable)
      -> EXPIRED (now > expires_at without submission -> observation_validity = CENSORED_MISSING)
```

**Mandatory Invariants:**
1. **No out-of-order rounds:** `R(k)` cannot enter `AVAILABLE`/`IN_PROGRESS` until `R(k-1)` is `COMPLETED` (except `R2` practice, which is optional/continuous before `R3` unlock criteria are met).
2. **No premature delayed recall:** `R4` cannot start before `server_utc >= R3.submitted_at + protocol.r4_min_delay_hours`.
3. **Concurrency & idempotency:** Round start and submit acquire a DB transaction with unique constraints `(cycle_id, round_number)` and idempotency keys; duplicate submissions return the persisted `COMPLETED` record (`409` on conflicting payload, `200` on identical idempotency key).
4. **Immutable completed observations:** Once `COMPLETED`, `RoundItemAssignment`, `submitted_at`, and item responses are write-once.
5. **Server-only timestamps:** All timestamps use UTC from the server clock; client-supplied timestamps are rejected or stored only as untrusted telemetry metadata.

### 6.2 Minimal Proposed Database Schema (5 Core Tables + 1 Privacy Table)
1. **`assessment_protocols`** (`id` PK, `version` unique string e.g. `"v1.0"`, `r1_item_count`, `r3_item_count`, `r4_item_count`, `r5_item_count`, `r3_mastery_threshold`, `r4_min_delay_hours`, `r4_target_delay_hours`, `r4_max_delay_hours`, `r5_min_delay_hours`, `r5_target_delay_hours`, `r5_max_delay_hours`, `is_active`, `created_at`).
2. **`longitudinal_cycles`** (`id` PK, `student_id` FK `student_profiles.id`, `topic_id` FK `topics.id`, `protocol_id` FK `assessment_protocols.id`, `current_round` int `1..5`, `lifecycle_state` enum, `research_eligible` bool, `started_at`, `completed_at`, `withdrawn_at`).
3. **`longitudinal_round_records`** (`id` PK, `cycle_id` FK `longitudinal_cycles.id`, `round_number` int `1..5`, `round_type` enum `R1_DIAGNOSTIC|R2_PRACTICE|R3_IMMEDIATE|R4_DELAYED|R5_CONSOLIDATION`, `lifecycle_state` enum, `observation_validity` enum `VALID|INVALID_TIMING|INVALID_CONTAMINATED|INVALID_INCOMPLETE|CENSORED_MISSING|TREATED_INTERVENTION`, `invalidity_reason` nullable text, `available_at`, `expires_at`, `started_at`, `submitted_at`, `raw_score`, `max_score`, `normalized_score`, `intervening_practice_count`, `intervening_revision_count`, `response_payload` JSON). Unique `(cycle_id, round_number)`.
4. **`round_item_assignments`** (`id` PK, `round_record_id` FK `longitudinal_round_records.id`, `question_id` FK `mcq_questions.id`, `question_version` string, `item_order` int, `prior_exposure_count` int, `selected_option` nullable enum, `is_correct` nullable bool, `response_time_ms` nullable int, `answered_at` nullable UTC). Unique `(round_record_id, question_id)`.
5. **`intervention_exposures`** (`id` PK, `cycle_id` FK `longitudinal_cycles.id`, `student_id` FK `student_profiles.id`, `topic_id` FK `topics.id`, `intervention_type` enum `R2_PRACTICE|REVISION_SESSION|EXPLANATION_VIEW|EXTERNAL_REVIEW`, `occurred_at` UTC, `source_event_id` nullable FK `learning_events.id`, `metadata_json` JSON).
6. **`research_pseudonyms`** (`student_id` PK/FK `student_profiles.id`, `pseudonym_id` unique UUID, `consent_status` enum `NOT_ASKED|CONSENTED|DECLINED|WITHDRAWN`, `guardian_consent_verified` bool, `consent_version` string, `consented_at`, `withdrawn_at`).

---

## 7. Telemetry Data Dictionary (Minimum Valid Fields)

| Field | Type | Source | Units | Null | Collection Time | Validation | Privacy | Contribution / Leakage Risk |
|---|---|---|---|---|---|---|---|---|
| `pseudonym_id` | UUID str | `research_pseudonyms` | — | No | Export | Valid UUIDv4; never `email`/`name` | Pseudonymous | Grouping key for `GroupKFold`; zero direct PII |
| `topic_id` | UUID str | `topics.id` | — | No | Cycle start | Active `Topic` + `verify_curriculum_standard_access` | Non-PII | Skill stratification; static curriculum |
| `cycle_id` | UUID str | `longitudinal_cycles` | — | No | Cycle start | Valid FK | Pseudonymous | Episode grouping |
| `protocol_version` | str | `assessment_protocols` | — | No | Cycle start | Immutable once started | Non-PII | Controls protocol comparability |
| `round_type` | enum | `longitudinal_round_records` | — | No | Round start | `R1..R5` enum | Non-PII | Separates baseline/learning/immediate/delayed/consolidation |
| `question_id` & `question_version` | UUID/str | `round_item_assignments` | — | No | Round start | Approved `MCQQuestion` | Non-PII | Item difficulty & exposure tracking |
| `prior_exposure_count` | int | Server query on `LearningEvent` + `RoundItemAssignment` | count | No | Round start | `>= 0` | Non-PII | Prevents memorization confounding; must be `< cutoff` |
| `started_at` / `submitted_at` | DateTime | Server UTC clock | ISO-8601 UTC | Yes (before start/submit) | Server transition | `submitted_at >= started_at` | Pseudonymous | Defines `t_cutoff` & elapsed delay; **leakage if post-cutoff used as feature** |
| `normalized_score` | float | Server grading | `[0, 1]` | Yes | Round submit | `0.0 <= s <= 1.0` | Pseudonymous | R1/R3 feature; R4/R5 target; **high leakage if R4/R5 leaks into R3** |
| `response_time_ms` | int | Client duration clamped by server | ms | Yes | Item/round submit | `0 <= rt <= 180000` (winsorized) | Pseudonymous | Cognitive fluency; **leakage if R4 latency used to predict R4 outcome** |
| `hint_used` | bool | `LearningEvent` (R2 only) | bool | No | R2 practice | Always `False` in R1/R3/R4/R5 | Non-PII | Distinguishes scaffolded vs. independent mastery |
| `elapsed_delay_hours` | float | `R4.started_at - R3.submitted_at` | hours | Yes | R4 start | `>= r4_min_delay_hours` | Non-PII | Primary forgetting-curve covariate $\Delta t$ |
| `intervening_revision_count` | int | `intervention_exposures` in `(R3, R4)` | count | No | R4 start | `>= 0` | Non-PII | Separates untreated vs. treated retention |
| `observation_validity` | enum | Server state machine | — | No | Round close | Enum check | Non-PII | Filters valid research samples |

---

## 8. Candidate Research Target Variables (Phase F/G)

| Target | Definition | Scientific Meaning | Pros | Limitations / Censoring / Leakage | Suitable Models |
|---|---|---|---|---|---|
| **A. Binary Delayed Recall Failure** | $y = \mathbb{I}(\text{R4\_score} < \tau_{\text{ret}})$ (e.g., $\tau_{\text{ret}} = 0.60$) given $\text{R3\_score} \ge 0.60$ | Probability recall drops below operational mastery | Directly actionable for revision triggers; aligns with `GroupKFold` ROC-AUC / Brier calibration | Loses continuous severity; threshold-sensitive; `CENSORED_MISSING` cannot be labeled `1` | Logistic Regression, GBDT (XGBoost/LightGBM), calibrated BKT/DKT |
| **B. Continuous Delayed Score** | $y = \text{R4\_score} \in [0, 1]$ | Expected delayed retention level | Preserves partial knowledge & granularity | Sensitive to uncalibrated item difficulty across forms | Ridge/GBDT regression, Beta/Ordinal regression |
| **C. Immediate-to-Delayed Delta** | $y = \text{R3\_score} - \text{R4\_score}$ | Observed retention loss magnitude | Controls partially for learner baseline | Ceiling effect when $\text{R3\_score}=1.0$; difference of two noisy scores | Linear/GBDT regression with R3 covariate |
| **D. Time-to-Threshold Failure** | $(T, \delta)$ where $T = \Delta t$ at R4/R5 and $\delta = \mathbb{I}(\text{score} < \tau_{\text{ret}})$ | Survival / hazard of retention decay over continuous $\Delta t$ | Naturally handles variable completion delays and right-censoring (`EXPIRED` at last valid check) | Interval-censored (exact failure moment between R3 and R4 unobserved); requires sufficient $\Delta t$ spread | Cox PH, Weibull AFT, Half-Life Regression |

**Hard Rule:** Heuristic `ForgettingSignal` records are **never** used as ground-truth ML labels. Unobserved future forgetting time is **never** treated as directly measured data.

---

## 9. Learning-Rate Measurement Strategy (`learning_pace`)
Current `KnowledgeModelService` sets `learning_pace = None` (`knowledge_model.py:147`). A single percentage gain $\text{R3} - \text{R1}$ is **not** a valid learning rate because it ignores ceiling effects ($\text{R1}=0.8 \to \text{R3}=1.0$ vs. $\text{R1}=0.2 \to \text{R3}=0.8$), active practice time, and item difficulty.

- **Candidate Operationalizations (Evaluated in Phase G, NOT implemented in E.1):**
  1. **Normalized Gain (Hake):** $g = (\text{R3} - \text{R1}) / (1 - \text{R1})$ for $\text{R1} < 1.0$ (mitigates ceiling compression, unstable near $\text{R1} \to 1$).
  2. **Gain per Practice Opportunity:** $(\text{R3} - \text{R1}) / \max(1, N_{\text{R2,attempts}})$.
  3. **Gain per Active Learning Minute:** $(\text{R3} - \text{R1}) / \max(1.0, T_{\text{R2,active\_min}})$ using winsorized item latencies.
  4. **Trials-to-Criterion:** Count of R2 opportunities required to achieve rolling accuracy $\ge 0.80$ over 3 consecutive items.
- **Recommended Baseline for Phase F/G:** Report **both** *Opportunities-to-Criterion* (discrete, robust to idle-tab clock noise) and *Winsorized Normalized Gain per Active Minute* as candidate features, keeping `learning_pace=None` in operational UI until Phase G validation.

---

## 10. Leakage, Confounding & Question-Selection Strategy

### 10.1 Formal Leakage Audit
- **Prohibited Feature Sources:** `TopicPerformance`, `ForgettingSignal`, `RevisionPlan`, post-$t_{\text{R3,submit}}$ `LearningEvent`s, R4/R5 `response_time_ms`, and future-computed empirical item difficulty must **never** enter $X(t_{\text{R3,submit}})$.
- **Partitioning Rules:** Mandatory student-grouped `GroupKFold` (by `pseudonym_id`) AND temporal forward split (train on earlier `started_at` cohorts, evaluate on later cohorts) so neither student memorization nor cohort drift leaks across folds.
- **Integration with `PointInTimeFeatureExtractor`:** Phase F extends `extract_from_db(..., cutoff_timestamp=R3.submitted_at)` so only events with `timestamp <= R3.submitted_at` are aggregated, while `R4` labels are joined separately from `longitudinal_round_records` with `observation_validity == VALID`.

### 10.2 Question Selection & Measurement Quality
- Enforce curriculum eligibility (`verify_curriculum_standard_access`), topic alignment, `QuestionStatus.APPROVED`/`PUBLISHED`, and `language` match.
- Select **disjoint unseen items** across R1, R3, R4, and R5 (`question_id` not in prior rounds or R2 `LearningEvent`s for that student).
- **No Uncalibrated IRT Claims:** Existing `QuestionDifficulty` (`EASY`/`MEDIUM`/`HARD`) is heuristic/author-assigned; IRT 1PL/2PL calibration will not be claimed unless empirical sample size reaches $\ge 200$ responses per item.
- **Item Bank Exhaustion Fallback:** If unseen items are exhausted, select the least-recently-seen item, set `prior_exposure_count > 0`, and flag the round if exposure exceeds protocol limits. Never generate unreviewed AI items for formal R1/R3/R4/R5 rounds.

---

## 11. Privacy & Research Participation Governance
Because EduNavika serves school students (including minors):
- **Consent & Assent:** Operational learning (R2 practice, standard assessments) **never** requires research consent. Inclusion in exported research datasets requires `consent_status == CONSENTED` and `guardian_consent_verified == True` (for minors) under institutional/ethics approval.
- **Pseudonymization & Separation:** Operational tables use `student_id`; research exports join `research_pseudonyms` to emit `pseudonym_id` only, stripping `email`, `full_name`, and contact metadata.
- **Withdrawal & Erasure:** Transitioning `consent_status -> WITHDRAWN` marks active cycles `WITHDRAWN` and excludes/purges the learner from subsequent research dataset exports.

---

## 12. Proposed API Contracts & Minimal Frontend Integration

### 12.1 Minimal API Surface (`/api/v1/longitudinal/*` — Implemented in Phase E.3)
- `POST /api/v1/longitudinal/cycles`, `GET /api/v1/longitudinal/cycles/{cycle_id}`, `GET /api/v1/longitudinal/cycles/{cycle_id}/readiness`, `POST .../rounds/{round_number}/start`, `POST .../save`, `POST .../rounds/2/complete-practice`, `POST .../submit`, `GET /api/v1/longitudinal/schedule`, and `POST .../withdraw` with ownership, curriculum RBAC, `idempotency_key`, `409` state-conflict enforcement, `STRICT_RESEARCH`/`LEARNING_PRACTICE` item selection (`LongitudinalQuestionSelector`), automatic `EventRecorderService` intervention tracking, and zero answer exposure prior to submission.

### 12.2 Minimal Frontend Workflow (Implemented in Phase E.4)
- Integrated `LongitudinalCheckpoints` (`frontend/src/features/student/LongitudinalCheckpoints.ts`) into `student/dashboard` (`Knowledge Checkpoints`), `student/checkpoints` (full 5-round runner with browser-refresh recovery, `idempotency_key` retry reuse, and zero answer-key exposure), and `student/revision` (distinct from rule-based revision & unimplemented Phase G ML predictions).

---

## 13. Implementation Roadmap & Acceptance Test Plan

### 13.1 Milestone Boundaries
- **E.1 (Current):** Scientific protocol, domain model, state machine, telemetry contract, and API/UI specification.
- **E.2:** Alembic migration + SQLAlchemy models (`assessment_protocols`, `longitudinal_cycles`, `longitudinal_round_records`, `round_item_assignments`, `intervention_exposures`, `research_pseudonyms`) + server-authoritative state machine & unit tests.
- **E.3:** `/api/v1/longitudinal/*` endpoints, unseen-item selector, and `LearningEvent` telemetry integration.
- **E.4:** Minimal `StudentViews.ts` longitudinal workflow & delayed reminder scheduling.
- **E.5:** Independent validation, synthetic pilot rehearsal, and research-readiness gate.
- **F:** `CausalDatasetGenerator` + `PointInTimeFeatureExtractor` integration + pseudonymized dataset export.
- **G:** `learning_pace` evaluation, baseline/advanced forgetting models, `GroupKFold` & calibration.
- **H:** Calibrated personalized revision policy & analytics.

### 13.2 Phase E.2–E.5 Acceptance Test Matrix (21 Required Categories)
Software correctness tests (using synthetic fixtures, never real participant data):
1. Valid cycle creation & resume idempotency; 2. Student horizontal IDOR (`verify_student_ownership`, `403`); 3. Curriculum boundary (`verify_curriculum_standard_access`, `403`); 4. Legal R1→R2→R3→R4→R5 transitions; 5. Invalid out-of-order rejection (`409`); 6. Early R4 rejection before `r4_min_delay_hours` (`409`); 7. Late completion → `EXPIRED` / `CENSORED_MISSING`; 8. Duplicate submit idempotency; 9. Concurrent start/submit race safety; 10. App restart recovery (`IN_PROGRESS`/`INTERRUPTED`); 11. `prior_exposure_count` tracking; 12. Disjoint unseen question selection & fallback flagging; 13. Hint isolation (`hint_used=False` in R1/R3/R4/R5); 14. Missing assessment ≠ forgetting label; 15. `InterventionExposure` tracking between R3 and R4; 16. Server-only UTC timestamp enforcement; 17. Immutable completed `RoundItemAssignment` & `LongitudinalRoundRecord`; 18. `research_pseudonyms` PII stripping; 19. `PointInTimeFeatureExtractor` zero post-cutoff leakage; 20. Alembic upgrade/downgrade & schema parity; 21. Zero regression in existing `StudentViews.ts` & `/adaptive/*` workflows.

Scientific-validity evaluation (deferred to Phase F/G with real consented cohort data): empirical R4 forgetting variance, item equivalence verification, attrition bias (MCAR/MAR/MNAR) audit, and `GroupKFold` calibration curves.

---

## 14. Pilot Question-Bank Readiness & Recommended Grade 10 Topics (Phase E.5)
- **Schema & Quality Gate (`d0e1f2a3b4c5`):** `mcq_questions` includes `language` (`NULL` = unverified), `learning_objective`, `reviewer_id`, `reviewed_at`, and `formal_assessment_eligible` (`False` by default). `QuestionQualityValidator` enforces 12 structural checks without ever auto-approving items. `STRICT_RESEARCH` requires `status in (APPROVED, PUBLISHED)`, `formal_assessment_eligible == True`, and non-empty `language`.
- **Recommended 5 Pilot Topics (Grade 10 Science & Technology — Provisional Pending Academic Review):**
  1. `5a321a44-bc06-4db4-a50f-5e53f913b612` — *Chemical Reactions and Equations* (Ch. 1: `8` legacy `PUBLISHED`, `8` `learning_contents`, `0` formally verified)
  2. `efee2da2-bd20-42bb-ad01-df2516530b1f` — *Acids, Bases and Salts* (Ch. 2: `4` legacy `PUBLISHED`, `4` `learning_contents`, `0` formally verified)
  3. `0a40d615-e590-4088-bbb5-3ab26de1c1e4` — *Metals and Non-metals* (Ch. 3: `4` legacy `PUBLISHED`, `2` `learning_contents`, `0` formally verified)
  4. `9b029f78-a6e2-4776-93a1-0af927cfea40` — *Carbon and its Compounds* (Ch. 4: `4` legacy `PUBLISHED`, `2` `learning_contents`, `0` formally verified)
  5. `ea3cb4fd-f34d-409b-b0f6-d69b70db05b0` — *Electricity* (Ch. 11: `4` legacy `PUBLISHED`, `3` `learning_contents`, `0` formally verified)
- **Pilot Target (`v1.0-pilot-10items`):** `10` formal items/round (`R1, R3, R4, R5`) + `15` separate `R2` items + `20%` reserve = `66` items/topic (`330` total across 5 topics). Current shortfall: `330` formally verified items (`306` new items + academic re-review/language-verification of the `24` legacy `PUBLISHED` items). **Pilot question bank is `NOT_READY`.**

## 15. Research Ethics, Participation & Pilot Plan
- **Ethics Status:** Institutional/IRB approval and guardian-consent collection have **not** been obtained; zero real participants are enrolled.
- **Mandatory Controls Before Pilot Launch:** Institutional review approval reference (`institutional_approval_ref`), plain-language participant information, guardian authorization (`guardian_authorization_status == VERIFIED`) for minors, voluntary opt-in (`NOT_ASKED` default), non-coercive separation from ordinary learning, `WITHDRAWN` opt-out propagation, `research_pseudonyms` isolation, and defined retention/deletion schedule.
- **Feasibility Pilot vs. Model Dataset:** An initial feasibility pilot measures operational completion, attrition (`CENSORED_MISSING`), and R4 delay adherence; sample-size estimation for Phase G requires pilot estimates of R4 forgetting base rate, intra-student topic correlation, and attrition rate.

## 16. Phase F Dataset Construction Interface Contract
Phase F will extend `PointInTimeFeatureExtractor`, `CausalDatasetGenerator`, `ObservationSampler`, `DatasetDiagnostics`, and `TargetValidityAuditor` with:
- **Anchor & Cutoff:** Join `LongitudinalCycle.r3_prediction_cutoff_at` (`t_0`) so features include strictly `LearningEvent.timestamp <= t_0` with deterministic tie-breaking.
- **Pseudonymization & Consent Filter:** Emit `ResearchPseudonym.pseudonym_id` only for `consent_status == CONSENTED` (and `guardian_authorization_status == VERIFIED` where required), excluding `WITHDRAWN` cycles/students and stripping all PII.
- **Outcome & Context Fields:** Persist `scheduled_delay_hours`, `actual_delay_hours`, `observation_validity` (`VALID`, `TREATED_INTERVENTION`, `CENSORED_MISSING`), `r4_retrieval_occurred` on R5, `InterventionExposure` counts, and `research_eligible` (excluding `LEARNING_PRACTICE` fallback items from primary labels).
- **Evaluation Splits:** Enforce student-grouped `GroupKFold(groups=pseudonym_id)` and temporal forward splits.

## 17. Phase F Implementation Summary & Readiness Status
- **Implemented Modules (`backend/app/domain/prediction/`):**
  - `longitudinal_contracts.py`: Versioned contracts (`DATASET_SCHEMA_VERSION = "1.0.0"`, `FEATURE_SPEC_VERSION = "1.0.0"`, `TARGET_DEFINITION_VERSION = "v1.0-r4-recall-failure"`), strict `MODEL_FEATURE_COLUMNS` whitelist, `LongitudinalTargetSet`, `LongitudinalResearchMetadata`, `LongitudinalGovernanceInfo`, `LongitudinalGroupingIds`, `LongitudinalObservationRecord`, `LongitudinalDatasetDiagnostics`, `LongitudinalDatasetManifest`, and `PartitionIntegrityReport`.
  - `longitudinal_pipeline.py`: `LongitudinalFeatureExtractor` (anchored at $t_0 = \text{R3.submitted\_at}$, filtering both `LearningEvent.timestamp <= t0` and `created_at <= t0`), `LongitudinalObservationBuilder` (enforcing consent, guardian verification, institutional approval ref, `STRICT_RESEARCH`/`DISJOINT_UNSEEN_FIRST`, verified `language`, `formal_assessment_eligible`, `reviewer_id`, `reviewed_at`, and `research_eligible`), `LongitudinalDatasetDiagnosticsBuilder`, `LongitudinalPartitionValidator` (`STUDENT_GROUP_SPLIT` and `CHRONOLOGICAL_TEMPORAL_SPLIT`), and `LongitudinalDatasetExporter` (CSV + JSON manifest with `reproducibility_sha256`).
  - `longitudinal_question_selector.py`: Tightened `STRICT_RESEARCH` eligibility to require `reviewer_id` and `reviewed_at`.
- **Missing-Data & Outlier Policies:** Missing R4 outcomes (`EXPIRED` / `CENSORED_MISSING`) remain `None` (never coerced to `1` or `0.0`); R5 outcomes remain separate; missing feature values retain explicit `*_is_missing` flags; latencies are winsorized at `max_latency_ms = 180000`; `learning_pace` remains absent (`None`/unavailable).
- **Readiness Verdicts:**
  - `DATASET_ENGINEERING_READINESS: PASS`
  - `SCIENTIFIC_MODEL_TRAINING_READINESS: NOT_READY` (zero real consented observations, zero formally verified pilot items, institutional/guardian approvals not yet obtained).
  - **Sprint 5 Pilot Readiness (`ResearchPilotReadinessService`):** Audits the `330`-item blueprint (`10` R1 + `15` R2 + `10` R3 + `10` R4 + `10` R5 + `11` reserve = `66`/topic across 5 Grade 10 Science topics), prepares `66` on-demand `DRAFT` candidates (`formal_assessment_eligible=False`, not persisted in `edunavika.db` or `data/edunavika_runtime.db`), enforces `0` overlap between R2 and formal rounds, and maintains `SCIENTIFIC_MODEL_TRAINING: NOT_READY`.
