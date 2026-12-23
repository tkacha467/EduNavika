# EI-7A — Comprehensive PYQ Catalogue Architecture & Coverage Audit

**Date:** 2026-12-23  
**Mode:** Strictly Read-Only Audit (no downloads, OCR, ingestion, runtime DB writes, migrations, approvals, or commits)  
**Runtime DB Audited:** `D:\EduNavika\data\edunavika_runtime.db` (Alembic `n0c1d2e3f4a5`)  
**Machine-Readable Coverage Matrix:** [ei7a_pyq_coverage_matrix.json](file:///D:/EduNavika/data/processed/reports/ei7a_pyq_coverage_matrix.json)

---

## 1. Existing Infrastructure Audit

| Component | Location | Current State & Gaps |
|---|---|---|
| **Data Models** | [competitive_models.py](file:///D:/EduNavika/backend/app/models/competitive_models.py) | Complete normalized tables: `examinations`, `exam_subjects`, `exam_topics`, `exam_papers`, `questions`, `question_options`, `question_verification_logs`, `competitive_assessment_sessions`, `competitive_assessment_responses`. **Gaps:** No `syllabus_version` / `language` / `session` / `shift` dedicated columns on `exam_papers` (currently packed into `session_or_shift` and `paper_code`); no `answer_key_versions` table (history lives only in `question_verification_logs` JSON notes); `exam_date` is `NULL` on all 4 rows. |
| **PYQ Engine** | [pyq_processing_engine.py](file:///D:/EduNavika/backend/app/services/pyq_processing_engine.py) | Supports `NEET_2021_M4` audit ingest, layout-aware JEE Advanced PDF block segmentation (`layout_block_v2`), visual diagram cropping, `ingest_jee_main_paper()`, and `reconcile_official_answer_key()` (composite `(topic_id, qnum)`, `DROPPED_FULL_MARKS`/`DROPPED_EXCLUDED`, `BONUS`, `MCQ_MULTIPLE`). **Gaps:** (1) `_ensure_fallback_topic_id()` maps every PYQ to the first DB topic (`1.1 INTRODUCTION`, Grade 11 Physics); (2) JEE Advanced re-runs did not quarantine or remove `257` stale legacy non-JSON rows; (3) `extract_paper_metadata()` mislabeled `2025_2_English.pdf` as `P1`; (4) no `MCQ_MULTIPLE` section classification survived in runtime DB (`0` rows). |
| **Scoring Engine** | [competitive_assessment_service.py](file:///D:/EduNavika/backend/app/services/competitive_assessment_service.py) | Supports `SCQ`, `MCQ_MULTIPLE` (JEE Adv partial credit `+4/+3/+2/+1/0/-2`), `NUMERICAL`, and `DROPPED_FULL_MARKS`/`DROPPED_EXCLUDED`. **Gaps:** (1) `evaluate_numerical()` hardcodes `0.0` for wrong numericals instead of reading year-specific negative marking (`-1` for JEE Main 2022+); (2) `evaluate_scq()` hardcodes `+3/-1` (JEE Adv) and `+4/-1` (JEE Main/NEET) rather than reading a versioned `marking_scheme` snapshot; (3) `MATCHING` has no dedicated partial/tuple evaluator; (4) `ACTIVE_ASSESSMENT_SESSIONS` in-memory dict remains alongside DB persistence. |
| **Student UI** | [PyqWorkspace.ts](file:///D:/EduNavika/frontend/src/features/student/PyqWorkspace.ts) | Displays 2015–2026 papers filtered by `exam_family` and `year`, availability badges, and concept coverage table. **Gaps:** No Subject → Chapter → Topic drill-down filter, no question-type filter (`SCQ` / `MCQ_MULTIPLE` / `NUMERICAL` / `MATCHING`), no session/shift/language selectors, no explicit distinction between `key-verified` and `rights-cleared` publication status, and no `syllabus_version` badge. |
| **Manifests & Inventory** | `ce1_corpus_inventory.json`, `sprint1_pyq_acquisition_manifest.json`, `sprint2_pyq_granular_manifest.json` | `64` local PDFs inventoried (`52` JEE Adv `2007–2025`, `12` NEET `2013–2024`, **`0` JEE Main**). `sprint2_pyq_granular_manifest.json` tracks authority, session, shift, language, and key version. |

---

## 2. 2015–2026 Coverage Matrix Summary

Full per-slot matrix (by year, exam date, session, shift, paper, language, checksum, extraction/verification/quarantine/publication counts) is saved in [ei7a_pyq_coverage_matrix.json](file:///D:/EduNavika/data/processed/reports/ei7a_pyq_coverage_matrix.json).

| Exam Family | Total Slots (2015–2026) | Local PDF Available | Missing Locally | Extracted Rows (DB) | Key-Verified (`ELIGIBLE_FOR_SCORING`) | Quarantined (`REVIEW_REQUIRED`) | Publication-Eligible (`rights` cleared) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **JEE Main (Paper 1)** | 20 *(4 single + 16 S1/S2)* | **0** | **20** | **0** | **0** | **0** | **0** |
| **JEE Advanced (P1 & P2)** | 24 | **22** *(2015–2025)* | **2** *(2026 P1/P2)* | **402** *(145 v2 + 257 legacy)* | **0** | **402** | **0** |
| **NEET UG** | 12 | **9** *(2016–2024)* | **3** *(2015, 2025, 2026)* | **200** *(2021 M4)* | **187** | **13** | **0** |
| **TOTAL** | **56** | **31** | **25** | **602** | **187** | **415** | **0** |

*Note on local PDFs outside 2015–2026:* `GSEB-Dataset/Dataset/Dataset/jee` also contains `2007–2014` papers (`52` total JEE PDFs including EN/HI variants), and `Neet` contains `2013–2014` papers (`12` total NEET PDFs). File `neet-023.pdf` has a filename typo representing `2023`. Zero JEE Main PDFs exist anywhere on disk.

---

## 3. Runtime PYQ Record Audit (`602` Rows in `data/edunavika_runtime.db`)

### Critical Defects Found (Do Not Auto-Delete)
1. **Paper Identity Mismatch (`JEE_ADV_2025_P1_EN`):** DB row has `paper_identifier = "JEE_ADV_2025_P1_EN"`, `paper_code = "P1"`, `session_or_shift = "Paper 1"`, **but** `source_pdf_path = "GSEB-Dataset\Dataset\Dataset\jee\2025_2_English.pdf"` (**Paper 2 file**).
2. **Stale Legacy Duplicate Extraction (`257` of `402` JEE Advanced Rows):**
   - `JEE_ADV_2023_P1_EN` (`128` rows): **`51`** `layout_block_v2` candidates (`Math: 17, Phy: 17, Chem: 17`, `0` repeated `(subject, qnum)` pairs) + **`77`** stale non-JSON legacy rows.
   - `JEE_ADV_2024_P1_EN` (`130` rows): **`51`** `layout_block_v2` candidates (`Math: 17, Phy: 17, Chem: 17`, `0` repeated pairs) + **`79`** stale non-JSON legacy rows.
   - `JEE_ADV_2025_P1_EN` (`144` rows): **`43`** `layout_block_v2` candidates (`Math: 15, Phy: 14, Chem: 14`, `0` repeated pairs) + **`101`** stale non-JSON legacy rows.
   - Exact `content_hash` values are unique (`602/602`), so these escaped hash deduplication because the legacy parser produced different whitespace/prefixes.
3. **Single Fallback Curriculum Anchor (`602/602` Rows):**
   - **Every** question across NEET UG and JEE Advanced is currently linked to **one** topic: `1.1 INTRODUCTION` (`UNITS AND MEASUREMENTS`, Grade 11 `Physics`).
   - `exam_subjects` = **`0` rows** and `exam_topics` = **`0` rows**.
4. **Rights vs Publication Contradiction (`187` NEET Rows):**
   - All `602/602` rows have `rights_status = "PENDING_LEGAL_REVIEW"`, **yet** `187` `NEET_2021_M4` rows have `publish_permission = "APPROVED"`.
   - Under strict governance, **true publication-eligible count is `0/602`** until legal rights review is recorded.
5. **Missing Metadata & Explanations:**
   - `solution_text`: **`0/602`** populated (`602` missing).
   - `ncert_citation`: **`0/602`** populated (`602` missing).
   - `evaluation_policy`: **`UNRESOLVED_POLICY`** on all `602/602` rows.
   - `exam_date`: **`NULL`** on all `4/4` `exam_papers` rows.
   - `diagram_asset_url`: `13/200` NEET 2021 M4 (all quarantined), `26/128` JEE Adv 2023, `22/130` JEE Adv 2024, `43/144` JEE Adv 2025 (`104` total).
   - Math-like stems (heuristic Unicode/LaTeX/keyword scan): `46/200` NEET, `82/128` JEE Adv 2023, `102/130` JEE Adv 2024, `133/144` JEE Adv 2025 (`363/602` total require equation QA before publication).
   - Question type distribution in JEE Adv DB: `MCQ_MULTIPLE = 0`, `MATCHING = 191`, `SCQ = 115`, `NUMERICAL = 96` — indicates `MATCHING` is over-classified (likely section regex bleed) and needs re-classification during cleanup.

---

## 4. Target Catalogue Navigation Architecture (Zero-Duplication)

Reuse existing `Standard → Subject → Chapter → Topic` tables + `CurriculumMappingRegistry` + `exam_subjects` + `exam_topics`:

1. **Canonical Examination Tree:**
   - `Examination` (`JEE_MAIN`, `JEE_ADVANCED`, `NEET_UG`)
     → `SyllabusVersion` (additive lightweight column on `exam_topics` or JSON registry mapping, e.g. `NTA_NEET_2024_V1`, `NTA_JEE_MAIN_2025_V1`, `IIT_JAB_2025_V1`, capturing `IN_SYLLABUS` / `REMOVED_RATIONALIZED` / `ADDED` status without deleting historical PYQs)
     → `Subject` (`exam_subjects`)
     → `Chapter` (ordered by official NCERT/syllabus order)
     → `Topic` (`exam_topics` with `inclusion_status` and `verification_status`)
2. **Canonical Question Identity Key:**
   - `(exam_code, exam_year, session, shift, paper_code, language, subject_code, section_code, official_question_number)` — independent of curriculum `topic_id` so re-mapping a question to its real chapter/topic never breaks historical scoring or paper identity.
3. **Strict Six-State Content Lifecycle (Never Collapsed):**
   - `MISSING` → `LOCAL_PDF_AVAILABLE` → `EXTRACTED_UNVERIFIED` → `KEY_VERIFIED_REVIEW_PENDING` → `QUARANTINED` → `PUBLICATION_ELIGIBLE` (requires **both** `answer_verification_status == VERIFIED`, `quarantine_status == CLEAN`, AND cleared `rights_status` + `publish_permission == APPROVED`).
4. **Catalogue Browse & Filter Modes (`PyqWorkspace.ts`):**
   - Mode A: **Paper Archive** (`Exam → Year → Date/Session/Shift → Paper → Language`).
   - Mode B: **Syllabus Explorer** (`Exam → Syllabus Version → Subject → Chapter → Topic → Question Type`).
   - Explicit badges for `Key Verified`, `Diagrams Attached`, `Rights Pending`, `Out of Current Syllabus`, and `Unavailable Locally`.

---

## 5. Year-Specific Marking Schemes & Question-Type Design

Move marking rules out of hardcoded `if exam_code == ...` branches into a **versioned declarative policy registry** (`marking_policy_id` stored on `exam_papers` / `questions` and snapshotted immutably inside `competitive_assessment_sessions.question_snapshot`):

| Exam / Era | `SCQ` | `MCQ_MULTIPLE` | `NUMERICAL` | `MATCHING` | Notes |
|---|---|---|---|---|---|
| **NEET UG (2015–2020)** | `+4 / -1 / 0` | N/A | N/A | N/A | 180 Qs, 720 marks |
| **NEET UG (2021–2024)** | `+4 / -1 / 0` | N/A | N/A | N/A | 200 Qs (attempt 180: Sec A 35 + Sec B 10/15), 720 marks |
| **NEET UG (2025–2026)** | `+4 / -1 / 0` | N/A | N/A | N/A | Verify official NTA bulletin before scoring |
| **JEE Main (2015–2019)** | `+4 / -1 / 0` | N/A | N/A | N/A | 90 Qs, 360 marks |
| **JEE Main (2020)** | `+4 / -1 / 0` | N/A | `+4 / 0 / 0` | N/A | 75 Qs, 300 marks (no negative on numericals) |
| **JEE Main (2021–2024)** | `+4 / -1 / 0` | N/A | Verify per year (`-1` from 2022+) | N/A | 90 Qs (attempt 75), 300 marks |
| **JEE Main (2025–2026)** | `+4 / -1 / 0` | N/A | `+4 / -1 / 0` | N/A | 75 Qs (mandatory), verify bulletin |
| **JEE Advanced (2015–2026)** | Paper/section-specific (typically `+3 / -1 / 0`) | Partial credit (typically `+4 / +3 / +2 / +1 / 0 / -2`) | Paper/section-specific (`0` or `-1`, tolerance/range) | Paper/section-specific (SCQ-mapped or matrix) | **Must bind directly from official paper instructions + final key** |

Special official outcomes supported: `REGULAR`, `REVISED_KEY`, `BONUS`, `DROPPED_FULL_MARKS`, `DROPPED_EXCLUDED`.

---

## 6. Minimal Necessary Architectural Changes

No duplicate services or rewrite needed. Reuse `PYQProcessingEngine`, `CompetitiveAssessmentService`, `ExamPaper`, `Question`, `CurriculumMappingRegistry`, and `PyqWorkspace.ts`:
1. **Declarative Marking Policy Registry** (`backend/app/domain/marking_policies.py`): pure Python, versioned, zero-DB-migration lookup used by `CompetitiveScoringEngine`.
2. **Legacy Row Hygiene & Identity Repair Script** (non-destructive: mark `257` stale JEE Adv rows `quarantine_status = SUPERSEDED_LEGACY_PARSE`, never hard-delete; correct `2025_2_English.pdf` paper identifier mapping on a backup-first basis).
3. **Syllabus-Versioned `exam_subjects` & `exam_topics` Seeder**: populate `exam_subjects` / `exam_topics` from existing canonical curriculum (`137` chapters, `511` topics) with explicit `inclusion_status` and `syllabus_version`.
4. **Strict Legal Publication Gate**: enforce `rights_status` clearance alongside `publish_permission == "APPROVED"` in `CompetitiveAssessmentService` and `PyqWorkspace.ts` (distinguishing internal research/review practice from public redistribution).
5. **Additive Future Migration (only when needed in EI-7B/7C):** nullable `syllabus_version`, `language`, `session`, `shift` columns on `exam_papers`, and `canonical_question_key` + `section_code` on `questions`.

---

## 7. Bounded EI-7B Implementation Plan

1. **Marking Policy Registry & Scoring Engine Integration:** Create `backend/app/domain/marking_policies.py` covering NEET UG (2015–2026), JEE Main (2015–2026), and JEE Advanced section-specific policies; wire `CompetitiveScoringEngine` to read `evaluation_policy` / `scoring_policy_version` (fixing hardcoded numerical `0.0` negative marking).
2. **Catalogue Read API (Zero Runtime Writes Required):** Extend `/api/v1/exams/*` with syllabus-aware `GET /api/v1/exams/pyq-catalogue` supporting filters for `exam_code`, `year`, `session`, `shift`, `paper`, `language`, `subject_id`, `chapter_id`, `topic_id`, `question_type`, and `eligibility_state` (explicitly returning `rights_status` + `publication_eligible`).
3. **PyqWorkspace.ts Enhancement:** Add Subject → Chapter → Topic and Question Type filters, explicit `Rights Pending` / `Key Verified` / `Superseded` / `Unavailable` badges, and paper-level identity warning display.
4. **Non-Destructive Hygiene Plan (Disposable DB Verification Only First):** Test superseding the `257` stale legacy JEE Adv rows and correcting `2025_2_English.pdf` metadata on a disposable runtime clone before requesting owner authorization for any persistent runtime DB update.
5. **Focused Tests:** Unit tests for year-specific marking schemes (`SCQ`, `MCQ_MULTIPLE` partial credit, `NUMERICAL` `-1` vs `0`, `DROPPED`), canonical identity uniqueness, strict rights gate, and catalogue filter APIs.

---

## 8. Verification of Read-Only Constraints
- No files downloaded, no OCR run, no ingestion executed, no database writes or migrations performed, no approvals granted, no dependencies added, no full regression run, no commit or push.
- Only two artifacts were created: this report and [ei7a_pyq_coverage_matrix.json](file:///D:/EduNavika/data/processed/reports/ei7a_pyq_coverage_matrix.json).
