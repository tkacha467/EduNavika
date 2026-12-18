# EduNavika — Sprint 8C: Five-Round Research Protocol & Participant Authorization

**Date:** 2026-12-17
**Branch:** `feat/longitudinal-assessment-engine`
**Alembic Head:** `k7f8a9b0c1d2`
**Scientific ML Status:** `NOT_READY` (`0` authorized longitudinal observations; `0/330` formally reviewed pilot items)

---

## 1. Formal Five-Round Longitudinal Protocol (`AssessmentProtocol`)

Each `LongitudinalCycle` binds immutably to a versioned, `config_digest`-locked `AssessmentProtocol` (`is_immutable_locked = True`):

| Round | Name | Purpose | Assessment Window / Gate | Item Selection & Completion |
|---|---|---|---|---|
| **R1** | Diagnostic Assessment | Pre-learning topic baseline | Available at cycle start | `r1_item_count` (default `5`; pilot `10`) disjoint unseen items; completed on submission |
| **R2** | Guided Practice | Active learning & formative practice | Unlocked after R1 completion | `r2_min_practice_attempts` (default `3`; pilot `15` items) + `r2_require_completed_event` |
| **R3** | Immediate Acquisition & Cutoff | Immediate post-practice mastery & **`t0` prediction anchor** | Unlocked after R2 completion | `r3_item_count` disjoint unseen items; sets `r3_prediction_cutoff_at = R3.submitted_at` & `research_eligible = (score >= r3_mastery_threshold)` (`0.60`) |
| **R4** | Delayed Recall Assessment | **Primary delayed retention outcome** | `[r4_min_delay_hours, r4_max_delay_hours]` after R3 (`[120h, 240h]`, target `168h` / 7d) | `r4_item_count` disjoint unseen items; expired/missed R4 -> `CENSORED_MISSING` (`r4_delayed_recall_failure = None`) |
| **R5** | Long-Term Consolidation | Extended consolidation follow-up | `[r5_min_delay_hours, r5_max_delay_hours]` after R3 (`[432h, 672h]`, target `504h` / 21d) | `r5_item_count` disjoint unseen items; eligible even if R4 was missed/expired |

- **Item Eligibility (`STRICT_RESEARCH`):** Only `MCQQuestion` items with `status IN (APPROVED, PUBLISHED)`, `formal_assessment_eligible == True`, non-empty `language`, `reviewer_id`, `reviewed_at`, and zero prior exposure to the student are eligible.
- **Missing-Outcome Policy:** Missed or expired R4/R5 windows are recorded as `ObservationValidity.CENSORED_MISSING` and excluded from binary recall-failure labels (never imputed as forgetting).

---

## 2. Research Authorization & Privacy Architecture (`ResearchPseudonym`, `k7f8a9b0c1d2`)

Institutional enrollment (`StudentEnrollment`) grants classroom learning access **only** and **never** implies research consent. Formal research participation (`verify_research_authorization` & `LongitudinalObservationBuilder`) requires all of:
1. **Informed Participant Consent:** `consent_status == "CONSENTED"` and `withdrawn_at is None`.
2. **Consent Versioning & Expiry:** `consent_version` recorded; if `consent_expires_at` is set, `consent_expires_at > now_utc`.
3. **Guardian Authorization:** `guardian_authorization_status == "VERIFIED"`.
4. **Minor Assent:** `minor_assent_status IN ("VERIFIED", "NOT_REQUIRED")` (when populated).
5. **Institutional Approval Record:** Non-empty `institutional_approval_ref` and `approval_expires_at > now_utc` (if set).
6. **Protocol Version Binding:** `authorized_protocol_version` (if set) must match `protocol.version`.
7. **Withdrawal & Pseudonymization:** Withdrawal (`WITHDRAWN`) sets `withdrawn_at` and immediately excludes the cycle from research dataset eligibility; exported datasets use opaque `pseudonym_id` UUIDs without student PII.

---

## 3. Academic Readiness Gates

- Automated structural checks (`QuestionQualityValidator`, answer-position distribution, near-duplicate stem detection) remain strictly separate from human academic approval.
- Reviewers (`REVIEWER` / `ADMIN`) inspect `round_slot`, `quality_flags`, `answer_position_distribution`, and `content_fingerprint` via `GET /api/v1/academic-review/mcq-queue` (exposed in `AcademicContentReviewPanel.ts`) and submit version-bound decisions via `POST /api/v1/academic-review/mcq/{id}/decision`.

---

## 4. Research Pilot Design & Statistical Planning

- **Hypotheses:**
  - *H1:* Point-in-time telemetry at `t0 = R3.submitted_at` (accuracy trend, spacing, latency variability, prior attempts) predicts fixed-horizon R4 recall failure (`r4_score < 0.60`) better than chance and better than R3 score alone.
  - *H2:* Intervening practice/revision exposures between R3 and R4 (`TREATED_INTERVENTION`) alter R4 recall relative to untreated intervals (`VALID`).
- **Participant Selection:** Grade 10 Science students who pass R3 acquisition (`score >= 0.60`) and hold verified consent, guardian authorization, minor assent, and institutional approval.
- **Sample-Size & Power Assumptions (Planning Only — No Guarantees):** Because binary logistic/tree models with `~10–39` candidate features require adequate events-per-variable and `GroupKFold` across students, pilot sample sizing depends on observed R4 failure base rates and attrition (`CENSORED_MISSING`), which are unknown prior to pilot data collection. Small-sample negative results remain explicitly reportable.
- **Confounders & Missing Data:** Intervening platform practice/revision is logged in `InterventionExposure`; external offline study is an unmeasured confounder mitigated only via questionnaire/self-report or sensitivity analysis. Missing R4 outcomes are analyzed for attrition bias (comparing R3 baseline features of completers vs `CENSORED_MISSING`) rather than imputed as failures.
- **Validation Strategy:** Strict student-grouped (`GroupKFold` by `pseudonym_id`) and temporal holdout splits; no model training is permitted until `ResearchPilotReadinessService` reports all gates green.
- **Privacy & Retention:** Operational PII stays in `users`/`student_profiles`; research exports contain only `pseudonym_id` and `MODEL_FEATURE_COLUMNS` + targets; withdrawn participants are excluded from future exports.
