# ED-CONTENT-01 Scientific Knowledge Engineering & Assessment Report

**Project:** EduNavika (`D:\EduNavika`, branch `feat/longitudinal-assessment-engine`)  
**Environment:** Python `3.11.9` (`.venv`), `sympy==1.14.0`, `pip check` exit `0`

---

## 1. Staging Audit, Curriculum Coverage & Rights
- **Working Staging DB:** Cloned `ce3b_staging_reconstructed.db` (`SHA-256: 8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`) via SQLite Backup API to `data/staging/ed_content_01_staging.db`.
- **Reconciled Staging Counts:** `13` GSSTB textbooks (`2,812` pages), `3,286` regions (`AUTOMATICALLY_VALIDATED=110`, `RECOVERED_UNVERIFIED=1368`, `QUARANTINED=1604`, `FAILED=204`), `1,498` candidate `learning_contents` (`1,460` clean text, `37` short/empty, `1` OCR/formula-flagged, `7` duplicate text, `931` math/formula, `569` diagram mentions), `365` staging topics (`95` chapters).
- **Topic ID Reconciliation Finding:** `ce3b_staging_reconstructed.db` uses `365` staging topic UUIDs that do not directly match the `624` canonical runtime topic UUIDs (`106` chapters) in `data/edunavika_runtime.db`; title/chapter/subject alignment is required before any future promotion.
- **Rights & Restrictions:** `13` GSSTB textbooks remain `RESTRICTED_INTERNAL_PROCESSING_ONLY`; NEET 2021 remains `publish_permission=FORBIDDEN`; live runtime has `0` MCQs and `0` `learning_contents`.

---

## 2. Scientific Validators & Original Authoring Pilots
- **Validator Module:** [scientific_validator.py](file:///D:/EduNavika/backend/app/domain/content/scientific_validator.py) implements SymPy equivalence, Physics unit checks, Chemistry stoichiometry balance, Biology terminology checks, and MCQ structural/duplicate gates.
- **Original Pilots (`data/staging/ed_content_01_candidates.json`, isolated from live DB):**
  - `24` original `LearningContentCandidate` items (`3` per grade-subject across Std 11–12 PCMB; `24/24` automated validation passed).
  - `80` original `AssessmentCandidate` items (`10` per grade-subject; `78/80` automated validation passed, `2` quarantined by duplicate-option gate; SymPy `4/4`, stoichiometry `20/20`, Physics units `20/20`, Biology terms `20/20`).
  - `8` `DelayedRetentionAssessmentPair` items (`1` per grade-subject; `psychometrically_calibrated=False`).
  - **Human Reviewed:** `0` | **Rights Cleared:** `0` | **Publication Eligible:** `0` (`LIVE_CONTENT_PROMOTION_READINESS = BLOCKED`).

---

## 3. Verification & Database Protection
- **Targeted Backend Suite:** **`42 passed, 0 failed`** (`25.75s`) across [test_ed_content_01_pipeline.py](file:///D:/EduNavika/backend/tests/test_ed_content_01_pipeline.py), `test_ed_adapt_01_engine_and_api.py`, `test_ed_ml_03_scientific_validation.py`, `test_ed_ml_02_temporal_retention.py`, `test_ed_core_02_research_pipeline.py`, `test_learning_events.py`, `test_learning_event_telemetry.py`, and `test_pr03*`.
- **Frontend:** `npx tsc --noEmit` (`0` errors), Vitest **`15` files / `84` tests passed**, `npm run build` passed.
- **Protected DBs:** `edunavika.db` (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`), `data/edunavika_runtime.db` (`ee75e6aa414411403ee0f8f199a2860d97c2df369acbab29bb33097fe083a12b`, `integrity_check = ok`, `0` FK violations, `106` chapters, `624` topics, `0` MCQs/LCs), and `ce3b_staging_reconstructed.db` (`8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2`) untouched.
