# Sprint 8F — Scientific Pilot Readiness & Statistical Study Design

## 1. Seven-Dimension Research Readiness Matrix

| Dimension | Current Status | Evidence / Basis |
|---|---|---|
| Research software infrastructure | **IMPLEMENTED_AND_VALIDATED** | Five-round state machine, `research_approval_records` (`l8a9b0c1d2e3`), cutoff-guarded 39-feature extractor, quality diagnostics, student-grouped temporal splitter, train-only preprocessor, and `ScientificTrainingGate`. |
| Academic question bank | **NOT_READY** | `86` existing `DRAFT` items in `data/edunavika_runtime.db` (`66` pilot-bank + `8` legacy in Ch. 1; `4` in Ch. 2; `0` in Ch. 3; `4` in Ch. 4; `4` in Ch. 11); `0` human-reviewed, `0` formally eligible (`330` planned). |
| Institutional research approval | **NOT_OBTAINED** | `0` verified `ResearchApprovalRecord` rows in `data/edunavika_runtime.db`. |
| Participant authorization | **CONTROLS_IMPLEMENTED_ZERO_ENROLLED** | Consent, guardian verification, minor assent, protocol binding, expiry, and withdrawal gates enforced; `0` enrolled participants. |
| Statistical study design | **DOCUMENTED_PRE_PILOT** | Defined in Section 3 below; exploratory feasibility vs powered model development separated. |
| Scientific dataset availability | **ZERO_OBSERVATIONS** | `0` longitudinal cycles, `0` R3 prediction anchors, `0` authorized observations in `data/edunavika_runtime.db`. |
| Scientific ML training | **NOT_READY** | Blocked by `ScientificTrainingGate` (`SYNTHETIC_TEST_FIXTURE` rejected; real authorized, statistically powered data absent). |

---

## 2. Pilot Question-Bank Readiness Audit (`data/edunavika_runtime.db`)

### 2.1 Topic Inventory (Target: 330 Items = 66/Topic = 10 R1 + 15 R2 + 10 R3 + 10 R4 + 10 R5 + 11 Reserve)
| Topic | Chapter | Planned | Authored Drafts | Missing Pilot Items | Human-Reviewed | Formally Eligible |
|---|---|---:|---:|---:|---:|---:|
| Chemical Reactions and Equations | Ch. 1 | 66 | 74 (66 pilot-bank + 8 legacy) | 0 (pilot) | 0 | 0 |
| Acids, Bases and Salts | Ch. 2 | 66 | 4 (legacy) | 66 (pilot) | 0 | 0 |
| Metals and Non-metals | Ch. 3 | 66 | 0 | 66 (pilot) | 0 | 0 |
| Carbon and its Compounds | Ch. 4 | 66 | 4 (legacy) | 66 (pilot) | 0 | 0 |
| Electricity | Ch. 11 | 66 | 4 (legacy) | 66 (pilot) | 0 | 0 |
| **Total** | — | **330** | **86** | **264 (pilot)** | **0** | **0** |

### 2.2 Chapter 1 Quality Audit (`Chemical Reactions and Equations`, 74 Drafts)
- **Per-Round Slot Coverage (66 pilot-bank items):** `R1_DIAGNOSTIC`: 10 (6 EASY, 4 MEDIUM); `R2_GUIDED_PRACTICE`: 15 (12 EASY, 3 MEDIUM); `R3_IMMEDIATE`: 10 (6 EASY, 4 MEDIUM); `R4_DELAYED`: 10 (7 EASY, 1 MEDIUM, 2 HARD); `R5_CONSOLIDATION`: 10 (6 EASY, 4 MEDIUM); `RESERVE`: 11 (9 EASY, 2 MEDIUM).
- **Answer-Position Balance:** `A: 25, B: 17, C: 16, D: 16` (`answer_key_bias_detected: false`).
- **Overlap & Provenance:** `unique_stems: 74`, `duplicate_stems: 0`, `near_duplicate_stem_pairs: []`, `r2_practice_overlap_with_formal: 0`. The `8` legacy curriculum drafts have `missing_source_provenance: 8` and `missing_language: 8`.
- **Limitations:** `difficulty_calibration_status = AUTHOR_ESTIMATED_NOT_EMPIRICALLY_CALIBRATED`; `form_equivalence_status = UNESTABLISHED_PROVISIONAL_BLUEPRINT`. Empirical item difficulty and R1/R3/R4/R5 form equivalence cannot be claimed prior to pilot calibration.

### 2.3 Structured Authoring & Reviewer Work Queue (264 Remaining Pilot Items)
1. **Phase Q1 (Academic Review of Existing Ch. 1 Bank):** Qualified `REVIEWER` evaluates all 66 Ch. 1 `pilot-bank-v2.0` drafts in `AcademicContentReviewPanel` (verify scientific accuracy, distractors, `language='en'`, and `formal_assessment_eligible=True`); quarantine/remediate the 8 legacy Ch. 1 drafts lacking provenance/language.
2. **Phase Q2 (Authoring Ch. 2 — Acids, Bases and Salts, 66 items):** Author 10 R1 + 15 R2 + 10 R3 + 10 R4 + 10 R5 + 11 Reserve grounded in NCERT Ch. 2 `LearningContent` (`4` sources present), run `rebalance_pilot_options()`, then submit for `REVIEWER` approval.
3. **Phase Q3 (Curriculum Ingestion + Authoring Ch. 3, Ch. 4, Ch. 11 — 198 items):** Ensure Ch. 3 `LearningContent` is approved (`0` sources currently linked in pilot topic), author 66 items per topic following the `10/15/10/10/10/11` slot blueprint, check `<0.75` stem similarity, and complete `REVIEWER` sign-off before any pilot activation.

---

## 3. Statistical Pilot Design & Sample-Size Planning

1. **Primary Research Hypothesis ($H_1$):** Among Grade 10 Science learners who demonstrate initial topic acquisition at Round 3 (`R3.normalized_score >= 0.60`), point-in-time behavioral, temporal-spacing, and latency features extracted strictly at $t_0 = \text{R3.submitted\_at}$ predict fixed-horizon Round 4 delayed recall failure (`R4.normalized_score < 0.60` within 144–240 hours) with discrimination and calibration superior to a baseline using only `r3_immediate_accuracy`.
2. **Outcome & Censoring:** Primary binary outcome `r4_delayed_recall_failure` ($Y \in \{0, 1\}$). Missing/expired R4 rounds are recorded as `CENSORED_MISSING` (`Y = None`) and analyzed separately for attrition bias rather than imputed as forgetting.
3. **Clustering & Repeated Measurements:** Each student may complete up to 5 pilot topics, inducing within-student correlation ($\text{ICC} > 0$). All cross-validation and holdout evaluations MUST use student-grouped partitioning (`LongitudinalDatasetSplitter.split_student_grouped_temporal()`) with cluster-robust confidence intervals (student-level bootstrap).
4. **Model Complexity & Evaluation Metrics:**
   - Enforce `StatisticalPowerJustification` (`min_events_per_predictor >= 10.0` in the minority class — **note: EPV $\ge 10$ is a preliminary rule-of-thumb heuristic, NOT proof of statistical power**; formal sample-size power must be calibrated from empirical pilot variance, prevalence, and clustering).
   - Start with a low-dimensional L2-regularized logistic regression baseline ($p \le 8$–$12$ pre-specified predictors from the 39 whitelisted features) before evaluating tree/ensemble models.
   - Report **Calibration** (Brier score, calibration slope/intercept, reliability curve) and **Discrimination** (PR-AUC as primary under class imbalance, ROC-AUC).
5. **Exploratory Feasibility vs. Powered Model Development (Sensitivity Analysis):**
   - *Exploratory Feasibility Pilot (no ML training claims):* e.g., 15–25 consented learners across 1–2 reviewed topics to measure R1→R4 completion rate, attrition rate, empirical R4 failure prevalence, and item timing/difficulty stability.
   - *Powered Predictive-Model Development (planning assumptions, not a claim of current readiness):* For a pre-specified $p = 10$ predictor parameters at $\text{EPV} = 10$ ($\ge 100$ minority-class events) and assuming $20\%$ attrition of R4 outcomes:
     - At $35\%$ R4 failure prevalence: $\lceil 100 / 0.35 \rceil = 286$ observed R4 cycles ($\approx 358$ R3-eligible cycles).
     - At $25\%$ R4 failure prevalence: $\lceil 100 / 0.25 \rceil = 400$ observed R4 cycles ($\approx 500$ R3-eligible cycles).
     - At $15\%$ R4 failure prevalence: $\lceil 100 / 0.15 \rceil = 667$ observed R4 cycles ($\approx 834$ R3-eligible cycles).
   - Final sample-size targets MUST be re-calculated after the exploratory feasibility pilot measures actual R4 prevalence, attrition, and within-student design effect.
