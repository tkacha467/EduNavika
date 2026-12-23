# EI-7B.3 — Unified PYQ Catalogue API

**Date:** 2026-12-23  
**Mode:** Backend API & policy binding only (no frontend changes, runtime writes, migrations, downloads, or commits)  
**Status:** **`IMPLEMENTED_VERIFIED / FAIL_CLOSED`**

---

## 1. Endpoint Implemented
`GET /api/v1/exams/pyq-catalogue` ([exams.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/exams.py) → `ChapterExamService.get_unified_pyq_catalogue()` in [chapter_exam_service.py](file:///D:/EduNavika/backend/app/services/chapter_exam_service.py))

### Supported Query Filters & Pagination
- `exam_code`, `year`, `exam_date`, `session`, `shift`, `paper`, `language`
- `subject_id`, `chapter_id`, `topic_id`, `question_type`
- `eligibility` (`PUBLICATION_ELIGIBLE`, `KEY_VERIFIED_RIGHTS_PENDING`, `EXTRACTED_UNVERIFIED`, `QUARANTINED`, `UNMAPPED`, `MISSING`)
- `page` (default `1`, min `1`), `page_size` (default `25`, `1..100`)

### Separated Status Dimensions Returned
Every catalogue item exposes distinct, non-collapsed status fields:
- `availability_status`
- `extraction_status`
- `answer_verification_status`
- `curriculum_mapping_status` (`MAPPED` vs `UNMAPPED`)
- `marking_policy_id` & `marking_policy_status` (`VERIFIED` vs `UNVERIFIED_OR_PENDING`)
- `publication_rights_status`
- `publication_eligible` (strict boolean)

### Language-Variant Deduplication & Separation
- Groups `EN`/`HI` variants under the same canonical identity without double-counting (`available_languages`, `variant_count`).
- Tracks `unmapped_questions_total` and `unresolved_identity_questions_total` separately in `summary`.
- Strips raw nested `variants` payloads from student responses.

---

## 2. Role-Based Visibility
- Requires authenticated user (`401` when unauthenticated).
- **Students:** receive safe catalogue metadata only; **never** receive restricted `question_text`, `correct_answer_raw`, restricted `diagram_asset_url`, or internal `source_pdf_path` / `local_filenames`.
- **Reviewers / Teachers / Admins:** receive full review/provenance fields including `source_pdf_path` and `correct_answer_raw`.

---

## 3. Policy-to-Paper Binding & Subject-Specific Section Caps
- Added `validate_policy_for_paper(policy, exam_code, exam_year, question_type)` in [marking_policies.py](file:///D:/EduNavika/backend/app/domain/marking_policies.py).
- Wired into `ChapterExamService.start_pyq_paper_session()` (validates **before** creating a session and snapshots verified `marking_policy_snapshots`) and `CompetitiveAssessmentService.submit_assessment()`.
- Updated `apply_optional_section_caps()` to key counts by `(subject_code, section_code)` so NEET Physics/Chemistry/Biology Sec B (`10/15` each) and JEE Main Physics/Chemistry/Mathematics Sec B (`5/10` each) are capped independently per subject.

---

## 4. Verification Evidence
- **Pytest (EI-7B.3 + EI-7B.2 + EI-7B.1):** **`10/10 passed`** (zero failures).
- **Ruff:** `All checks passed!` across all EI-7B.3 files (after removing 1 unused import in `chapter_exam_service.py`).
- **Database Hashes (Untouched):**
  - `D:\EduNavika\edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - `D:\EduNavika\data\edunavika_runtime.db`: `282FBB2D7AC7B26E50D611B9A3010607B7FC62C6E4F1554CDCDA9E3AF0E4CB04`
