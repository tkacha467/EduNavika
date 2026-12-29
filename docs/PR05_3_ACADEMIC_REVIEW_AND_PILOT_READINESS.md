# EduNavika — PR-05.3 Academic Review & Pilot Readiness Report

**Date:** 2026-12-28  
**Branch / Base Commit:** `main` @ `85da119` (no commits, pushes, model training, or participant enrollment)  
**Final Recommendation:** **`NO-GO` (for participant enrollment and live pilot data collection)**

---

## 1. Phase 1 — Research Bank Audit (Ground-Truth Evidence)

| Check | Verified Local Status | Evidence |
| :--- | :--- | :--- |
| Runtime `mcq_questions` | `146` total — **`146 DRAFT`**, **`0 APPROVED`**, **`0 formal_assessment_eligible`** | Read-only SQLite query on `data/edunavika_runtime.db` |
| Runtime `research_approval_records` | **`0`** | Read-only SQLite query on `data/edunavika_runtime.db` |
| Runtime `research_pseudonyms` | **`0`** | Read-only SQLite query on `data/edunavika_runtime.db` |
| Runtime `learning_events` / `topic_performances` / `intervention_exposures` | **`0` / `0` / `0`** | Verified in PR-05.1 |
| `data/staging/ed_pilot_03_research_bank.json` | **NOT PRESENT locally** (git-ignored under `.gitignore:64 data/*`) | Verified in PR-05.2 |
| `ed_pilot_03_research_bank.json` reported scope (`PROJECT_STATUS.md` / `ROADMAP.md`) | Reported only (not locally verifiable here): `8` Std 11–12 PCMB skills, `120` original `DRAFT` items, `24` `R3->R4` retention pairs, `0` human-reviewed, `0` rights-cleared | Historical doc reference only — **NOT verified locally** |

**Explicit honesty statement:** No generated question in this runtime database has been human-reviewed or cleared for publication/research use, and `data/staging/ed_pilot_03_research_bank.json` could not be audited item-by-item in this checkout because the git-ignored file is absent. No questions were fabricated and no approvals were recorded.

---

## 2. Phase 2 — Academic Review Workflow

State transitions enforced (no automatic promotion to `APPROVED`):

`DRAFT` → `UNDER_REVIEW` → `APPROVED` | `REJECTED`

Every decision **must** record:
- Reviewer identity (`reviewer_id`, verified `REVIEWER` / authorized academic role)
- Review timestamp (UTC ISO-8601)
- Content fingerprint (SHA-256 of stem + options + answer + explanation)
- Decision (`APPROVED` or `REJECTED`) and publication purpose (`LEARNING_PRACTICE` vs. `STRICT_RESEARCH`)
- Written rationale (mandatory for rejections and edits; edits reset status to `DRAFT` and invalidate prior review)

Detailed template: [PR05_3_ACADEMIC_REVIEWER_CHECKLIST.md](file:///D:/EduNavika/docs/PR05_3_ACADEMIC_REVIEWER_CHECKLIST.md).

---

## 3. Phase 3 — Retention Study Protocol (Summary)

Full specification: [PR05_3_RETENTION_PROTOCOL_SPECIFICATION.md](file:///D:/EduNavika/docs/PR05_3_RETENTION_PROTOCOL_SPECIFICATION.md).

- **R1 (Baseline diagnostic):** measures prior knowledge before controlled exposure.
- **R2 (Guided learning/practice exposure):** controlled, logged topic practice with hint telemetry distinguishing `NULL` (missing) from explicit `0`.
- **R3 (Immediate acquisition assessment — cutoff `t0 = R3.submitted_at`):** establishes whether the learner actually acquired the skill before delay.
- **R4 (Delayed retention assessment):** scheduled window known at `t0`; primary binary label `r4_delayed_recall_failure` conditioned on `R3` acquisition.
- **R5 (Optional consolidation / reassessment):** secondary long-term retention check after optional tracked revision.

**Separating forgetting from confounders:**
- *Initial non-mastery:* excluded from primary forgetting numerator via `R3` acquisition gating.
- *Guessing:* mitigated with 4-option multi-item skill sets, distractor quality review, and recording response latency.
- *Item difficulty:* tracked separately as intended difficulty metadata (never treated as empirically calibrated until pilot IRT/CTT data exists).
- *Inconsistent exposure:* intervening `PRACTICE` / `REVISION` events logged between `R3` and `R4` as metadata for stratified analysis, never leaked into `t0` features.

---

## 4. Phase 4 — Research Governance

1. **Institutional approval:** Requires a verified, protocol-version-bound `ResearchApprovalRecord` with reference ID, validity dates, and authorized verifier before `STRICT_RESEARCH` cycle creation.
2. **Consent & minor assent:** Informed adult/guardian consent **and** age-appropriate minor assent (for Std 11–12 learners aged typically 15–18); institutional enrollment **never** implies research consent.
3. **Privacy & data minimization:** Pseudonymous participant identifiers (`research_pseudonyms`), strict separation of PII from research exports, and zero raw names/emails in flat ML datasets.
4. **Withdrawal & deletion:** Immediate withdrawal flag excludes participant records from future training/export; deletion requests follow documented retention-policy procedures.
5. **Security & access:** Role-based access (`REVIEWER`/`ADMIN`/authorized researcher only), `ENABLE_RESEARCH_ADAPTIVE_API=False`, `ALLOW_DEV_DEMO_FIXTURES=False`, read-only audit trails.
6. **Academic supervision:** Faculty supervisor signs off on protocol version, item bank review, and reporting of limitations.

---

## 5. Phase 5 — Statistical Feasibility Analysis (No Fabricated Sample Size)

Because **no empirical Std 11–12 variance, attrition rate, or class balance exists yet** in EduNavika's runtime database, committing to a single "magic" sample size would be scientifically dishonest. Instead, feasibility depends on five measurable pilot parameters:

1. **Learner-level variation (ICC):** Within-learner correlation across multiple PCMB skills requires **learner-clustered** confidence intervals and effective sample size adjustment ($N_{\text{eff}} = N_{\text{obs}} / [1 + (m-1)\cdot \text{ICC}]$).
2. **Skill-level variation:** Evaluate across all 4 subjects (Physics, Chemistry, Mathematics, Biology) to prevent single-subject dominance.
3. **Repeated measurements:** Each consented learner contributing multiple `(skill, cycle)` pairs improves statistical power for within-learner elapsed-time effects, provided `R3` acquisition is achieved.
4. **Missing delayed assessments (attrition):** Expect non-trivial R4 non-completion; analyze attrition bias explicitly (`CENSORED_MISSING` vs. observed) rather than dropping silently.
5. **Class imbalance & temporal generalization:** Report PR-AUC, Brier Score, and ECE alongside ROC-AUC; reserve a strict forward-in-time test cohort with zero learner overlap.

**Recommended pilot approach:** Execute a small **feasibility sub-pilot** *after* all GO gates clear to empirically measure R3 acquisition rate, R4 completion rate, ICC, and failure-class balance — and **only then** compute a formal power-based sample size for the main study.

---

## 6. Final Recommendation: **`NO-GO`** (for Live Participant Enrollment)

| Gate | Status |
| :--- | :--- |
| Technical infrastructure (PR-04 / PR-04.1 / PR-05.2) | **PASS** |
| Reviewed & approved Std 11–12 R1–R5 item bank | **FAIL (`0` approved, `ed_pilot_03` absent locally)** |
| Rights & provenance clearance | **FAIL (`0` rights-cleared items)** |
| Institutional / ethics approval (`ResearchApprovalRecord`) | **FAIL (`0` records)** |
| Consent / guardian / minor-assent workflow verified with real forms | **FAIL (`0` pseudonyms)** |

Detailed acceptance matrix: [PR05_3_PILOT_READINESS_ACCEPTANCE_CRITERIA.md](file:///D:/EduNavika/docs/PR05_3_PILOT_READINESS_ACCEPTANCE_CRITERIA.md).

**Protected DB SHA-256 checksums (unchanged):**
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
