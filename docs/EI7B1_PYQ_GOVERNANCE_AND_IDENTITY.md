# EI-7B.1 — PYQ Governance & Canonical Identity Protection

**Date:** 2026-12-23  
**Mode:** Code & tests only (zero runtime DB writes, zero hard deletions, zero migrations, zero commits)  
**Status:** **`IMPLEMENTED_VERIFIED / NO_RUNTIME_MUTATION`**

---

## 1. Summary of Protections Implemented

Single pure-Python source of truth: [pyq_identity.py](file:///D:/EduNavika/backend/app/domain/pyq_identity.py) (no database migration required).

1. **Fail-Closed Publication-Rights Allowlist:**
   - `CLEARED_PUBLICATION_RIGHTS = {"PUBLIC_OFFICIAL_KEY", "CLEARED", "LICENSED_EDUCATIONAL", "OPEN_LICENSE", "OWNED_ORIGINAL", "EXPLICITLY_CLEARED"}`.
   - `PENDING_LEGAL_REVIEW`, `RESTRICTED`, `FORBIDDEN`, `UNKNOWN`, and `None` all **fail closed**.
   - Key verification alone (`answer_verification_status == "VERIFIED"`) **never** authorizes student publication or sets `publish_permission = "APPROVED"`.
   - Enforced across:
     - [exams.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/exams.py): `GET /api/v1/exams/assets/{asset_path}`, `operational-status`, `concept-lab/{topic_id}`.
     - [competitive_assessment_service.py](file:///D:/EduNavika/backend/app/services/competitive_assessment_service.py): `start_assessment_session()`.
     - [chapter_exam_service.py](file:///D:/EduNavika/backend/app/services/chapter_exam_service.py): `_collect_eligible_pool()`, `get_pyq_papers_catalog()` (now also surfaces `rights_pending_count`), `start_pyq_paper_session()`, and `get_concept_performance_map()`.
     - [pyq_concept_intelligence_service.py](file:///D:/EduNavika/backend/app/services/pyq_concept_intelligence_service.py): `compute_historical_concept_stats()`.
     - [pyq_processing_engine.py](file:///D:/EduNavika/backend/app/services/pyq_processing_engine.py): `process_neet_2021_audit()` and `reconcile_official_answer_key()` now fail closed to `publish_permission = "FORBIDDEN"` unless `is_rights_cleared(rights_status)`.

2. **Canonical Paper & Question Identity (Independent of `topic_id`):**
   - `build_canonical_paper_identity(exam_code, exam_year, session, shift, paper_code, exam_date)` — language-independent paper event key.
   - `build_canonical_question_identity(..., subject_code, section_code, official_question_number)` — strictly independent of curriculum `topic_id` and language.
   - `deduplicate_language_variants(records)` — preserves `EN` and `HI` variants under `variants[]` and `available_languages` without double-counting questions.

3. **Fallback Curriculum Mappings Treated as `UNMAPPED`:**
   - `detect_single_topic_fallback_ids()` detects paper-wide single-topic collapse (`>= 10` questions 100% on one topic, matching the current `1.1 INTRODUCTION` runtime anchor).
   - `is_fallback_curriculum_mapping()` excludes fallback-mapped questions from `compute_historical_concept_stats()` (reported under `unmapped_question_count`) and `get_concept_performance_map()` (`verified_pyq_count`).

---

## 2. Source PDF Verification: 2025 JEE Advanced Paper 1 / Paper 2 Mismatch

Confirmed directly from actual PDF page-1 text and SHA-256 checksums:

| Local File | Pages | SHA-256 | Page 1 Header |
|---|---:|---|---|
| `2025_1_English.pdf` | 31 | `563a68ebca24815d1bee98c1025bc91437ccb96695bc5f1b6da1d6193567b920` | `JEE (Advanced) 2025 | Paper 1 | 1/9` |
| `2025_2_English.pdf` | 21 | `bdc7e174f608718a8e409e52bdfee43b22b74be8a01b6291761fdc0adf930bac` | `JEE (Advanced) 2025 | Paper 2 | 1/6` |

- Runtime DB row `JEE_ADV_2025_P1_EN` (`paper_code = "P1"`) stores `source_pdf_path = GSEB-Dataset\Dataset\Dataset\jee\2025_2_English.pdf` and `source_pdf_hash = bdc7e174f608718a8e409e52bdfee43b22b74be8a01b6291761fdc0adf930bac`.
- **Conclusion:** Confirmed ingestion mislabeling — the stored rows came from **Paper 2**, not Paper 1.

---

## 3. Non-Destructive Legacy Candidate Classification (`257` Rows)

Rather than assuming all `257` legacy non-JSON JEE Advanced rows are duplicates, each row was classified against the `145` `layout_block_v2` candidates:

| Paper | `layout_block_v2` | Legacy Total | Exact Normalized Match | `>= 60`-char Substring Overlap | **Unique / Unmatched** | Legacy Diagrams |
|---|---:|---:|---:|---:|---:|---:|
| `JEE_ADV_2023_P1_EN` | 51 | 77 | 45 | 32 | **0** | 0 |
| `JEE_ADV_2024_P1_EN` | 51 | 79 | 36 | 40 | **3** | 0 |
| `JEE_ADV_2025_P1_EN` *(actually P2)* | 43 | 101 | 21 | 54 | **26** | 0 |
| **TOTAL** | **145** | **257** | **102** | **126** | **29** | **0** |

**Disposable Clone Plan Verified:**
- Mark **only** the `228` exact/substring-overlap legacy rows `quarantine_status = 'SUPERSEDED_LEGACY_PARSE'` (zero hard deletions).
- **Retain all `29` unique/unmatched legacy rows** (mostly missed `2024`/`2025` numerical questions) for human/source verification.
- Relabel `JEE_ADV_2025_P1_EN` → `JEE_ADV_2025_P2_EN` (`paper_code = 'P2'`, `session_or_shift = 'Paper 2'`) only after backup and explicit owner authorization.

---

## 4. Proposed Future Persistence Schema (If Required in EI-7B.2 / EI-7C)

No migration was created or run in EI-7B.1. When persistent canonical identity is authorized:
- On `exam_papers` (all nullable for backward compatibility):
  - `canonical_paper_id VARCHAR(192)` (unique index, language-independent)
  - `language VARCHAR(16)` (e.g. `EN`, `HI`)
  - `session_name VARCHAR(64)`
  - `shift_name VARCHAR(64)`
  - `syllabus_version VARCHAR(64)`
- On `questions` (all nullable for backward compatibility):
  - `canonical_question_id VARCHAR(256)` (non-unique index so EN/HI variants share one key)
  - `section_code VARCHAR(32)`
  - `language VARCHAR(16)`
  - `topic_mapping_status VARCHAR(32)` (`UNMAPPED`, `CANDIDATE`, `REVIEWER_CONFIRMED`)

---

## 5. Verification Evidence
- **Pytest:** `backend/tests/test_ei7b1_pyq_governance_identity.py` → **`4 passed, 4 warnings in 4.28s`** (exit code `0`).
  - `test_ei7b1_fail_closed_rights_gate_across_cbt_stats_and_assets` — **PASSED** (student `403`, reviewer `200`, CBT/stats blocked when `rights_status = PENDING_LEGAL_REVIEW`, `reconcile_official_answer_key` sets `FORBIDDEN`, cleared + approved succeeds).
  - `test_ei7b1_canonical_identity_and_language_deduplication` — **PASSED**.
  - `test_ei7b1_single_topic_fallback_excluded_as_unmapped` — **PASSED**.
  - `test_ei7b1_disposable_runtime_clone_hygiene_preserves_unmatched_legacy` — **PASSED** (`228` superseded, `29` unmatched retained, `0` deleted).
- **Ruff:** `All checks passed!` across all 7 modified/added files.
- **Database Hashes (Untouched):**
  - `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - `D:\EduNavika\data\edunavika_runtime.db`: `282FBB2D7AC7B26E50D611B9A3010607B7FC62C6E4F1554CDCDA9E3AF0E4CB04`
