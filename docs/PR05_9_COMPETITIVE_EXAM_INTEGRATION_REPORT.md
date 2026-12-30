# PR-05.9 — Unified Competitive Examination Intelligence Report

**Date:** 2026-12-29  
**Branch / Baseline:** `main` @ `7d68281`  
**Verdict:** `PR05_9_ENGINEERING_VERIFIED / ACADEMIC_AND_RIGHTS_GATED`  
**Active Production Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`, `0` formally approved items)

---

## 1. PR-05.8 Closure & Reusable Implementations

- **Dataset Portability CLI (`backend/app/domain/curriculum/dataset_portability.py`):** Added CLI entrypoint (`python -m backend.app.domain.curriculum.dataset_portability --validate-manifest --bundle`), verifying `canonical_curriculum_manifest_v2.json` (`1,297` topics, `1,249` `student_visible`, `0` duplicates, `0` Std 9–10, `0` visible placeholders) and portable SHA-256 asset bundle.
- **Versioned Examination Asset Registry (`backend/app/services/exam_asset_registry.py` → `data/processed/reports/pr05_9_exam_asset_registry.json`):**
  - Reconciles `52` JEE Advanced disk PDFs + `12` NEET disk PDFs + `77` unique `ce4r_corpus_inventory.json` PDFs separately across `JEE_MAIN`, `JEE_ADVANCED`, and `NEET_UG`:
    - **JEE Main:** `8` local PDFs (`2026` Apr Session 2), `20` missing slots (`2015–2025`), `0` verified keys (`https://jeemain.nta.nic.in/`).
    - **JEE Advanced:** `56` local PDFs (`2007–2026`), `0` missing slots, `0` standalone verified keys (`https://jeeadv.ac.in/archive.html`).
    - **NEET UG:** `13` local PDFs/keys (`2016–2026`), `2` missing slots, `1` verified key (`2026` re-exam final key, `https://neet.nta.nic.in/`).

---

## 2. Marking Policies, Mapping & CBT Verification

- **Marking Policies (`backend/app/domain/marking_policies.py`):** Verified `JEE_MAIN` (`+4/-1`), `NEET_UG` (`+4/-1`), `JEE_ADVANCED` (partial credit / numerical / matching), and fail-closed `UnresolvedMarkingPolicyError` on unverified/unknown policies.
- **Curriculum Mapping (`CE.5R` baseline reused):** `187` NEET 2021 candidates → `134` (`71.66%`) candidate mappings, `53` abstained, `13` quarantined (`0` unreviewed promoted as confirmed).
- **Regression Suite (`21 passed`):** `test_pr05_9_unified_exam_intelligence.py`, `test_ed_exam_01_cbt_and_policies.py`, `test_pr05_8_portability_and_retrieval.py`, `test_pr05_7_corpus_validation.py`, and `test_ed_arch_01_security_hardening.py`; `ruff` critical (`E9,F821,F822,F823`) passed.

---

## 3. Separate Readiness Classification

| Dimension | Status | Evidence / Gate |
|---|---|---|
| **Engineering Readiness** | **`READY`** | Versioned asset registry, portability CLI, grounded retrieval, marking policies, and `21/21` CBT/PYQ/security tests PASS |
| **Academic Readiness** | **`GATED`** | `0` human-reviewed / `formal_assessment_eligible` items; historical JEE Main/Adv answer keys incomplete |
| **Rights Readiness** | **`GATED`** | All local PDFs remain `LOCAL_PDF_KEY_UNVERIFIED` / `UNVERIFIED` for redistribution; `pymupdf` AGPL check open |
| **Publication Readiness** | **`BLOCKED`** | Awaits human academic sign-off, official final answer keys, and publisher copyright clearance |

---

## 4. Protected Databases

- `edunavika.db`: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` (`sha256_match: true`, `integrity: ok`)
- `data/recovery/validated/nl03r/ce3b_staging_reconstructed.db`: `8ed58431a8e3a0ee146aae558c39a7375f28161cb3e0bb86e72979fdd8d03ce2` (`sha256_match: true`, `integrity: ok`)
- `data/recovery/validated/nl_validate/ce3b_staging_work.db`: `815147ad5b17f5f916c73b4647404fe622714aac52782991eb19b4564ce6df5a` (`sha256_match: true`, `integrity: ok`)
