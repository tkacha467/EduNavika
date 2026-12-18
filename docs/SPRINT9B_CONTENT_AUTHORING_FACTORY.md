# Sprint 9B — Scalable Academic Content Authoring Factory

## 1. Curriculum Mapping Reconciliation (`137` vs `138` Chapters & `SCI-10`)
- **Verified Chapter Count:** `SELECT COUNT(*) FROM chapters` in `data/edunavika_runtime.db` is **`137`** (`38` Grade 10 + `54` Class 11 + `45` Class 12; `511` topics total). The `138` figure in Sprint 9A prose resulted from counting Grade 10's `38` chapters as `39`.
- **Canonical Alias Strategy (`CurriculumMappingRegistry`):** `SCI-10` (`566dc91d-...`) and `science_and_technology` (`3bc01354-...`) both represent Grade 10 Science Ch. 1 (`Chemical Reactions and Equations`, topics `5a321a44-...` and `f35b0ee4-...`). Rather than deleting or merging persistent rows (which would break foreign keys, `LongitudinalCycle`, and `MCQQuestion` references), `CurriculumMappingRegistry` resolves canonical IDs and equivalent topic aliases non-destructively for duplicate/overlap screening.

## 2. Reusable Authoring Factory (`ContentAuthoringFactory`)
- Reuses `QuestionQualityValidator` (12 structural checks, `DRAFT`-only persistence), `AcademicReviewService.mcq_content_fingerprint` (stale-review protection), and `ResearchPilotReadinessService` (`shuffle_question_options`, `_answer_distribution`, `_find_near_duplicate_stems`).
- Enforces idempotency by `(topic_id, generation_version)`, exact + semantic stem overlap screening (`Jaccard >= 0.75` across topic aliases), cross-round overlap prevention, source provenance + usage rights metadata, and `quarantine_candidate()`.
- Automated screening is explicitly tagged `SCREENING_ONLY_NOT_ACADEMIC_CERTIFICATION`; all created candidates remain `DRAFT` with `formal_assessment_eligible=False`.

## 3. First Controlled Batch (`Acids, Bases and Salts` — Disposable DB)
- Authored **66** original NCERT Ch. 2 candidates in disposable test DB: `10 R1_DIAGNOSTIC + 15 R2_GUIDED_PRACTICE + 10 R3_IMMEDIATE + 10 R4_DELAYED + 10 R5_CONSOLIDATION + 11 RESERVE`.
- `answer_key_bias_detected: false`, `near_duplicate_stem_pairs: []`, `all_candidates_draft: true`.
- Remaining `198` candidates (Ch. 3, Ch. 4, Ch. 11) were **not** generated in this batch.

## 4. Reviewer Integration
- `AcademicReviewService.list_mcq_review_queue()` and `AcademicContentReviewPanel.ts` now expose `source_content_id`, `explanation`, `round_slot`, `quality_flags`, and `content_fingerprint` for every candidate.
