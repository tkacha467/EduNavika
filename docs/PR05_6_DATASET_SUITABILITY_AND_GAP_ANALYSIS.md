# EduNavika — PR-05.6 Dataset Suitability, Gap Analysis & Target Architecture

**Date:** 2026-12-28

## 1. Suitability Matrix

| Use Case | Available Material | Suitability | Required Next Validation |
| :--- | :--- | :--- | :--- |
| **A. Curriculum-grounded RAG** | `13` Std 11–12 PDFs + `1,715` staged passages in `data/ce3b_staging.db` | **Partial (Staging Only)** | Rights clearance, OCR repair on `CHE11`, human approval before student-facing promotion |
| **B. Textbook-grounded Q-Gen** | `ce3b_staging.db` passages + `8` PR-05.5 draft items | **Draft Only** | Human expert review, provenance linking, answer-key verification |
| **C. JEE/NEET Practice & CBT** | `52` JEE Adv PDFs, `12` NEET PDFs, `602` runtime PYQ rows | **Partial (Missing JEE Main)** | Fix `JEE_ADV_2025_P1_EN` → `2025_2_English.pdf` mismatch, acquire official JEE Main papers + official final keys, clear redistribution rights |
| **D. PYQ → Std 11–12 Topic Mapping** | `602` PYQ rows + `464` Std 11–12 topics | **Partial** | Verify unmapped/fallback PYQs, normalize `CHE11`/`MAT11` topic granularity |
| **E. Difficulty & Cognitive Classification** | `intended_difficulty` labels only | **Unvalidated** | Empirical CTT/IRT calibration after real student response collection |
| **F. Knowledge Retention / Forgetting ML** | `0` real `learning_events` in runtime DB | **NOT READY (`BLOCKED`)** | Consented R1–R5 pilot cohort (`G2–G5` gates in PR-05.3/05.4) |

## 2. Rights & Provenance Risks
- **Redistribution rights:** Publicly downloadable NCERT/GSSTB/JEE/NEET PDFs are **NOT** automatically licensed for redistribution, commercial use, or unrestricted research reuse. All raw PDFs remain **`UNVERIFIED`**.
- **Duplicate/typo hygiene:** `Std-11_Maths_EnglishMedium.pdf` duplicated outside `SCIENCE/`; `Std-11_Bilology_EnglishMedium.pdf` and `neet-023.pdf` filename typos.

## 3. Recommended 5-Dataset Target Architecture (Strictly Separated)
1. **Curriculum & Textbook Corpus** (`ce3b_staging.db` → reviewed `learning_contents`, rights-gated)
2. **JEE Question Bank** (`JEE_MAIN` and `JEE_ADVANCED` strictly partitioned with official final answer keys)
3. **NEET Question Bank** (`NEET_UG`, year/booklet-versioned with official keys)
4. **GSEB Std 11–12 Practice Bank** (original, human-reviewed PCMB items — never mixed with retired Grade 10)
5. **Longitudinal Learner Interaction Data** (`learning_events`, `longitudinal_cycles`, `longitudinal_round_records`, pseudonymized & consent-gated for retention research)

## 4. Recommended Ingestion Priorities
1. Fix the `JEE_ADV_2025_P1_EN` → `2025_2_English.pdf` metadata mismatch in a controlled maintenance batch.
2. Clean `CHE11` OCR casing/exercise-stem topics and refine `MAT11`/`MAT12` topic granularity.
3. Acquire verified official **JEE Main** papers & final answer keys (`2019–2025`) with documented rights status.
4. Keep `data/research_drafts/pr05_5/` strictly `DRAFT` until human academic review and rights clearance.
