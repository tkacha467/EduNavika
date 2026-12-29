# EduNavika — PR-05.4 Academic Remediation Report

**Date:** 2026-12-28  
**Branch / Base Commit:** `main` @ `85da119` (no DB writes, no approvals fabricated, no ML training, no commit/push)  
**Pilot Gate Verdict:** **`NO-GO`** (active Std 11–12 reviewed bank does not exist yet in `data/edunavika_runtime.db`)

---

## 1. Ground-Truth Runtime MCQ Audit (`data/edunavika_runtime.db`, Read-Only)

| Metric | Observed Value | Finding |
| :--- | :--- | :--- |
| Total `mcq_questions` | `146` | Separate from absent local `ed_pilot_03_research_bank.json` |
| Grade distribution | **`{10: 146}`** | **CRITICAL:** 100% are retired Grade 10; **`0` Std 11–12 MCQs** exist in runtime DB |
| Status distribution | **`{'DRAFT': 146}`** | `0` `APPROVED`, `0` `UNDER_REVIEW` |
| `formal_assessment_eligible` | **`0 / 146`** | None eligible for formal R1–R5 assessments |
| `source_content_id` populated | **`66 / 146` (45.2%)** | **`80 / 146` (54.8%) lack canonical provenance FK** |
| Answer-key distribution | **`A: 97 (66.4%), B: 17, C: 16, D: 16`** | **Severe option-A bias** requiring reproducible shuffling + re-review |
| Difficulty distribution | `EASY: 73, MEDIUM: 54, HARD: 19` | Intended difficulty only (not empirically calibrated) |
| Missing/blank explanations | `0 / 146` | Explanations present (not yet human-verified for correctness) |
| Unmapped topic/grade | `0 / 146` | All rows link to legacy Grade 10 topics |
| Exact duplicate normalized stems | `0` (`146/146` unique) | Exact-match clean; semantic near-duplicate audit pending |

### Subject Distribution (All Grade 10 — Retired Scope)
| Subject Code | Count | Disposition |
| :--- | ---: | :--- |
| `SCI-10` | `74` | Out of scope (retired Grade 10; alias split with `science_and_technology`) |
| `mathematics` | `32` | Out of scope (retired Grade 10) |
| `science_and_technology` | `29` | Out of scope (retired Grade 10; alias split with `SCI-10`) |
| `english_literature_and_language` | `4` | Out of scope (non-PCMB, Grade 10) |
| `computer_studies` | `3` | Out of scope (non-PCMB, Grade 10) |
| `10_black-buck_supplementry_reader` | `1` | Out of scope (non-PCMB, Grade 10) |
| `commerce_and_economics` | `1` | Out of scope (non-PCMB, Grade 10) |
| `sanskrit` | `1` | Out of scope (non-PCMB, Grade 10) |
| `shrimad_bhagwat_gita` | `1` | Out of scope (non-PCMB, Grade 10) |

---

## 2. Academic Remediation Plan (No Automatic Approval)

1. **Preserve legacy Grade 10 rows as historical only** — do not delete or auto-promote them; they remain excluded from active Std 11–12 workflows by `ProductScopePolicy`.
2. **Author / stage Std 11–12 PCMB pilot items separately** — never reuse Grade 10 items for the Std 11–12 knowledge-retention pilot.
3. **Eliminate option-A bias** before human review via reproducible option permutation with answer-key remapping and invalidation of prior review metadata.
4. **Require two-stage independent review** (`author != reviewer`) transitioning strictly `DRAFT -> UNDER_REVIEW -> APPROVED | REJECTED` with mandatory `reviewer_id`, UTC timestamp, SHA-256 content fingerprint, and written rationale.
5. **Backfill canonical `source_content_id`** (or exclude) every item lacking documentary provenance before any formal eligibility flag can be set.

---

## 3. Gate-by-Gate Status

| Gate | Requirement | Status |
| :--- | :--- | :--- |
| **G1 — Technical Reliability** | PR-04/PR-04.1/PR-05.2 hardened, `pip check` clean, protected DBs intact | **PASS** |
| **G2 — Reviewed Std 11–12 Bank** | Human-reviewed, `APPROVED`, balanced, provenance-linked Std 11–12 PCMB items | **FAIL (`0` Std 11–12 MCQs in runtime DB)** |
| **G3 — Rights & Provenance** | Completed item-level register with documentary clearance | **FAIL (template created; `0` cleared items)** |
| **G4 — Ethics & Consent Governance** | Verified `ResearchApprovalRecord` + signed consent/guardian/assent | **FAIL (`0` approval records, `0` pseudonyms)** |
| **G5 — Feasibility Sub-Pilot Data** | Non-zero consented cohort with real R1–R5 events | **NOT_STARTED (`0` events)** |

**Next recommended milestone:** **PR-05.5 — Std 11–12 PCMB Pilot Bank Authoring & Reviewer Queue Preparation** (author/import *draft* Std 11–12 PCMB candidates in a disposable staging workspace with balanced answer keys and full provenance links, keeping all items `DRAFT` until authorized human reviewers approve them).
