# ED-CURRICULUM-01 — Semantic Curriculum Reconstruction & Canonical Content Alignment Report

**Phase:** `ED-CURRICULUM-01`  
**Status:** `SEMANTIC_RECONSTRUCTION_READY / LIVE_MIGRATION_REQUIRES_APPROVAL`  
**Scope:** Standard 11 & Standard 12 Science (Physics, Chemistry, Mathematics, Biology; JEE Main, JEE Advanced, NEET UG). Standards 9 & 10 remain permanently excluded.

---

## 1. Root-Cause Audit

Inspection of `scripts/generate_canonical_manifest.py` and `data/edunavika_runtime.db` (read-only) confirmed:
- **Canonical runtime totals:** `106` active chapters, `624` active topics, `0` missing descriptions.
- **Placeholder topics before reconstruction:** `613` (`<Chapter> - Topic <N>`).
- **Meaningful override topics before reconstruction:** `11` (defined in `TOPIC_OVERRIDES`).
- **Root cause:** `scripts/generate_canonical_manifest.py` defines the `106` NCERT/GSSTB chapters using integer topic-count tuples (e.g., `("Units and Measurements", 7)`), auto-generating numbered placeholder titles except for the `11` manual `TOPIC_OVERRIDES`.
- **Staging source (`data/staging/ed_content_02_staging.db`):** Contains `365` staging topics corresponding to actual numbered textbook subsection headings (`1.1 DIVERSITY IN THE LIVING WORLD`, `1.2 TAXONOMIC CATEGORIES`, `6.1 THE TISSUE SYSTEM`, etc.).

---

## 2. Semantic Reconstruction Results (Disposable DB)

All reconstruction writes were isolated to disposable `data/staging/ed_curriculum_01_reconstructed.db` and `data/staging/ed_curriculum_01_manifest.json`. `data/edunavika_runtime.db` and `edunavika.db` were **never modified**.

| Semantic Status | Count | Notes |
|---|---:|---|
| `SOURCE_SECTION_PROPOSED` | **171** | Grounded in verified textbook subsection headings (`0 < len(staging) <= len(canonical)` and target was a placeholder) |
| `UNMAPPED_PLACEHOLDER_RETAINED` | **442** | No invented titles; retained where staging count exceeded canonical count or source headings were absent/ambiguous |
| `EXISTING_MEANINGFUL_PRESERVED` | **11** | All `11` manual `TOPIC_OVERRIDES` preserved untouched |
| **Total Canonical Topics** | **624** | **100% UUID preservation (`624/624`)** |

### Coverage by Grade & Subject

| Grade & Subject | Chapters | Topics | Meaningful Before | Proposed Semantic | Retained Placeholder |
|---|---:|---:|---:|---:|---:|
| Std 11 Biology | 19 | 101 | 0 | 46 | 55 |
| Std 11 Chemistry | 9 | 74 | 1 | 21 | 52 |
| Std 11 Mathematics | 14 | 63 | 1 | 28 | 34 |
| Std 11 Physics | 14 | 99 | 4 | 4 | 91 |
| Std 12 Biology | 13 | 76 | 0 | 30 | 46 |
| Std 12 Chemistry | 10 | 69 | 0 | 0 | 69 |
| Std 12 Mathematics | 13 | 60 | 5 | 21 | 34 |
| Std 12 Physics | 14 | 82 | 0 | 21 | 61 |

---

## 3. Staging & Candidate Content Alignment

- **Staging topics (`365` total):** `171` `SOURCE_POSITION_VERIFIED_MAPPING`, `137` `AMBIGUOUS_MAPPING`, `57` `UNMAPPED`.
- **Staged `learning_contents` (`1,498` total):** `876` mapped to verified canonical topic IDs, `622` unmapped/ambiguous.
- **Original candidates (`data/staging/ed_content_02_candidates.json`):** `24/24` learning-content candidates, `80/80` MCQ candidates, and `8/8` delayed-retention pairs aligned to canonical topic UUIDs.

---

## 4. Versioned Migration Engine & Verification

Implemented `backend/app/domain/curriculum/curriculum_migration.py`:
- `plan_curriculum_migration(proposals, target_db_path)` (read-only SQLite URI): validates UUIDs, chapter ownership, duplicate titles within a chapter, retired grades `9/10`, and `learning_events` / `topic_performances` learner-history protection.
- `apply_curriculum_migration_disposable(proposals, disposable_db_path, ...)`: refuses protected DB filenames (`edunavika.db`, `edunavika_runtime.db`, `ce3b_staging_reconstructed.db`, `ce3b_staging_work.db`), executes atomic transactions with `ed_curriculum_version_log`, supports rollback on failure, and is idempotent on re-run.

### Automated Verification
- **Targeted Backend Pytest (`19 passed, 0 failed`):** `test_ed_curriculum_01_reconstruction.py`, `test_ed_content_02_reconciliation_and_promotion.py`, `test_ed_content_01_pipeline.py`, `test_ed_adapt_01_engine_and_api.py`.
- **`pip check`:** `No broken requirements found.`
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest (`84 passed`), `vite build` (`PASS`).
