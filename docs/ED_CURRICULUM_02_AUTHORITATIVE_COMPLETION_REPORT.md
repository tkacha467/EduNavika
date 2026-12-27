# ED-CURRICULUM-02 — Authoritative Curriculum Completion, Semantic Integrity & Versioned Knowledge Foundation Report

**Phase:** `ED-CURRICULUM-02`  
**Status:** `PROPOSED_CURRICULUM_READY / LIVE_MIGRATION_REQUIRES_APPROVAL`  
**Scope:** Standard 11 & Standard 12 Science (Physics, Chemistry, Mathematics, Biology; JEE Main, JEE Advanced, NEET UG). Standards 9 & 10 permanently excluded.

---

## 1. Authoritative Source Extraction & Registry
- **13 GSSTB English-Medium Textbooks (`GSSTB_OFFICIAL_PORTAL_2025_2026`):** Extracted **`1,723`** total sections (**`1,215`** top-level sections, **`508`** subsections) into `data/curriculum/source_section_registry_v2.json`.
  - **11 volumes** extracted via `pypdfium2` native text (`1,689` sections).
  - **Std 12 Mathematics Part 2** extracted via `pypdfium2` + `RapidOCR` on TOC pages 13–14 (`34` top-level sections `7.1`–`13.5`) due to custom ToUnicode font encoding.
  - **Std 12 Mathematics Part 1** (`6` chapters): TOC page 12 lists chapter titles only (`SOURCE_TOC_CHAPTER_ONLY`); no subsection headings were invented.
- **Chapter Audit:** `100/106` chapters `VERIFIED_SOURCE_ALIGNED`, `6/106` `SOURCE_TOC_CHAPTER_ONLY`.

---

## 2. Positional Mapping Revalidation & Semantic Curriculum v2
- **Revalidation of 171 `ED-CURRICULUM-01` proposals:** `157` reclassified as `PROPOSED_PLACEHOLDER_REASSIGNMENT`, `14` `UNMAPPED`, plus `11` `CANONICAL_IDENTITY_VERIFIED` manual overrides.
- **Proposed Semantic Curriculum (`data/curriculum/canonical_curriculum_manifest_v2.json` & `data/manifests/canonical_curriculum_manifest_v2_proposed.json`):**
  - **Total topics in manifest:** `1,295` (`11` `CANONICAL_IDENTITY_VERIFIED` + `613` placeholder slots [`541` `PROPOSED_PLACEHOLDER_REASSIGNMENT`, `72` `UNMAPPED_PLACEHOLDER_RETAINED` with `student_visible=False`] + `671` `SOURCE_SECTION_VERIFIED_NEW_TOPIC`).
  - **Student-visible topics:** **`1,223`** (`0` student-visible `<Chapter> - Topic <N>` placeholders).
- **Manifest Generator (`scripts/generate_canonical_manifest.py`):** Added deterministic `generate_source_driven_manifest()` reading `source_section_registry_v2.json` + `special_topics`, enforcing Standards 11–12 scope and duplicate checks.

---

## 3. Content, Assessment & Knowledge Alignment
- **Staging Topics (`365` total):** `312` `VERIFIED_SOURCE_MATCH`, `26` `PROVISIONAL_CHAPTER_MATCH`, `27` `UNMAPPED`.
- **Staged `learning_contents` (`1,498` total):** `1,303` `VERIFIED_CONTENT_MAPPING`, `49` `PROVISIONAL_MAPPING`, `146` `UNMAPPED`.
- **Original Candidates (`data/staging/ed_content_02_candidates.json`):** `24/24` LCs, `80/80` MCQs, and `8/8` delayed-retention pairs aligned; **`0` human-reviewed, `0` rights-cleared, `0` publication-eligible** (`NEET 2021` remains `publish_permission=FORBIDDEN`).
- **Knowledge Relationships (`data/curriculum/curriculum_knowledge_relationships_v2.json`):** `1,223` structural `PARENT_CHAPTER` relationships.

---

## 4. Disposable Migration, Browser E2E & Regression Verification
- **Disposable Proposed DB (`data/staging/ed_curriculum_02_proposed.db`):** Created via SQLite Backup API (`create_disposable_copy`) with strengthened path + filename + allowlist guards (`assert_safe_disposable_target`); applied `1,284` changes atomically (`applied_count=1284`, idempotent re-run `skipped_idempotent_count=1284`, `PRAGMA integrity_check=ok`, `PRAGMA foreign_key_check=[]`, `1,223` active topics, `72` retired, `0` active placeholders).
- **Live Browser E2E (`msedge_headless` on `127.0.0.1:3012` / `8012`):** `/api/v1/curriculum/hierarchy?grade=11` returned HTTP `200`, `4` subjects, `694` visible topics, `0` placeholders (`1.1 Diversity In The Living World`, `2.1 Kingdom Monera`, etc.); `/api/v1/auth/register` returned `422` due to payload field mismatch in the test script.
- **Regressions:** Targeted backend `pytest` **`24 passed, 0 failed`**; `pip check` clean; Frontend `tsc` `0` errors, Vitest **`84 passed`**, `vite build` `PASS`. Reduced-scope full backend baseline remains `720 passed, 96 failed, 13 skipped` (`8` AppControl PyMuPDF files excluded).
