# EduNavika — PR-05.3 Pilot Readiness Acceptance Criteria

**Current Verdict:** **`NO-GO`** (0 of 4 governance/content gates satisfied locally)

---

## Gate Matrix

| Gate | Requirement | Current Evidence | Status |
| :--- | :--- | :--- | :--- |
| **G1 — Technical Reliability** | Idempotent event recording, SQLite rollback safety, deterministic pagination, checksum-verified optional ML inference, zero core dependency breaks | PR-04 / PR-04.1 (`85da119`), PR-05.2 (`15 passed, 3 skipped`, `pip check` clean) | **PASS** |
| **G2 — Reviewed Academic Bank** | Human-reviewed, `APPROVED`, `formal_assessment_eligible=True` items across Std 11–12 PCMB rounds `R1–R5` with fingerprint-bound reviewer records | `146/146` runtime MCQs are `DRAFT`, `0 APPROVED`; `ed_pilot_03_research_bank.json` absent locally | **FAIL** |
| **G3 — Rights & Provenance** | Documentary usage-rights clearance and verified source provenance for every pilot item | `0` rights-cleared items | **FAIL** |
| **G4 — Ethics & Consent Governance** | Verified `ResearchApprovalRecord` bound to protocol version + signed adult/guardian consent & minor assent workflow + pseudonymous IDs | `0` `research_approval_records`, `0` `research_pseudonyms` | **FAIL** |
| **G5 — Feasibility Sub-Pilot Data** | Non-zero consented cohort with measurable R3 acquisition, R4 completion, ICC, and failure-class balance | `0` `learning_events` | **NOT_STARTED** |

## Decision Definitions
- **`NO-GO`:** One or more of **G1–G4** is `FAIL`. No participant enrollment permitted.
- **`CONDITIONAL GO`:** **G1–G4** all `PASS`, approved only for a small bounded feasibility sub-pilot (no production ML activation).
- **`GO`:** Feasibility sub-pilot metrics empirically validate target observability, attrition bounds, and formal sample-size power calculations under supervisor sign-off.
