# Sprint 9A — Academic Content Intelligence, Coverage Audit & Content Factory Architecture

**Date:** 2026-12-18  
**Baseline Commit:** `7bf49ac` (`feat/longitudinal-assessment-engine`)  
**Scope:** Read-only coverage audit & architecture design (zero database mutations, zero bulk generation, zero auto-approvals).

---

## 1. Current Verified Content Inventory

### 1.1 Runtime Database (`data/edunavika_runtime.db`, Alembic `l8a9b0c1d2e3`)
| Scope | Subjects | Chapters | Topics | Learning Content | MCQs (All `DRAFT`) | Formally Eligible MCQs |
|---|---:|---:|---:|---:|---:|---:|
| **Grade 10 (GSEB)** | 9 | 39 | 47 | 473 | 146 | 0 |
| **Class 11 (NCERT)** | 4 | 54 | 233 | 0 | 0 | 0 |
| **Class 12 (NCERT)** | 4 | 45 | 231 | 0 | 0 | 0 |
| **Total** | **17** | **138** | **511** | **473** | **146** | **0** |

### 1.2 Grade 10 Subject-Level Coverage Matrix (`data/edunavika_runtime.db`)
| Subject (`code`) | Ch. | Topics | Learning Content | `DRAFT` MCQs | Missing Explanations | Missing `source_content_id` |
|---|---:|---:|---:|---:|---:|---:|
| Science & Technology (`science_and_technology`) | 18 | 27 | 204 | 29 | 29 | 29 |
| Science & Technology (`SCI-10`, pilot duplicate) | 1 | 1 | 8 | 74 | 8 | 74 |
| Mathematics (`mathematics`) | 9 | 9 | 157 | 32 | 32 | 32 |
| English Literature & Language (`english_literature_and_language`) | 4 | 4 | 98 | 4 | 4 | 4 |
| Computer Studies (`computer_studies`) | 2 | 2 | 2 | 3 | 3 | 3 |
| 10 Black-Buck Supplementary Reader | 1 | 1 | 1 | 1 | 1 | 1 |
| Commerce & Economics | 1 | 1 | 1 | 1 | 1 | 1 |
| Sanskrit | 1 | 1 | 1 | 1 | 1 | 1 |
| Shrimad Bhagwat Gita | 1 | 1 | 1 | 1 | 1 | 1 |

### 1.3 Class 11–12 Runtime vs. CE3B Staging (`data/ce3b_staging.db`)
| Standard & Subject | Runtime Ch. / Topics | Runtime LC / MCQ | Staged Volumes (`QUALITY_ASSESSED`) | Staged Pages | Staged LC / Concepts |
|---|---:|---:|---:|---:|---:|
| **Std 11 Biology** | 19 / 100 | 0 / 0 | 1 (`Combined/Single`) | 266 / 266 | — |
| **Std 11 Chemistry** | 8 / 23 | 0 / 0 | 2 (`Part 1`, `Part 2`) | 364 / 364 | — |
| **Std 11 Mathematics** | 14 / 41 | 0 / 0 | 1 (`Combined/Single`) | 376 / 376 | — |
| **Std 11 Physics** | 13 / 69 | 0 / 0 | 2 (`Part 1`, `Part 2`) | 350 / 350 | — |
| **Std 12 Biology** | 9 / 54 | 0 / 0 | 1 (`Combined/Single`) | 240 / 240 | — |
| **Std 12 Chemistry** | 10 / 83 | 0 / 0 | 2 (`Part 1`, `Part 2`) | 336 / 336 | — |
| **Std 12 Mathematics** | 13 / 19 | 0 / 0 | 2 (`Part 1`, `Part 2`) | 484 / 484 | — |
| **Std 12 Physics** | 13 / 75 | 0 / 0 | 2 (`Part 1`, `Part 2`) | 387 / 387 | — |
| **Total Class 11–12** | **99 / 464** | **0 / 0** | **13 Volumes** | **2,803 / 2,803** | **1,715 LC / 464 Concepts** |

- **CE3B Region Quality (`598` `textbook_regions`):** `17` `AUTOMATICALLY_VALIDATED`, `287` `RECOVERED_UNVERIFIED`, `239` `QUARANTINED`, `55` `FAILED`.

### 1.4 Competitive PYQ & Simulation Inventory (`data/edunavika_runtime.db`)
| Examination | Total | `VERIFIED` / `CLEAN` | `REVIEW_REQUIRED` | Missing Answer Key | Missing Solution | Diagrams (`diagram_asset_url`) | `rights_status` |
|---|---:|---:|---:|---:|---:|---:|---|
| **NEET UG** | 200 | 187 (`ELIGIBLE_FOR_SCORING`) | 13 (`REVIEW_PENDING`) | 13 | 200 (all 200) | 13 | `PENDING_LEGAL_REVIEW` |
| **JEE Advanced** | 402 | 0 | 402 (`EXTRACTED`) | 402 | 402 | 91 | `PENDING_LEGAL_REVIEW` |
| **JEE Main** | 0 | 0 | 0 | 0 | 0 | 0 | — |
| **Total PYQs** | **602** | **187** | **415** | **415** | **602** | **104** | **0 duplicates (`content_hash`)** |

- **Concept Lab Simulations:** `5` deterministic interactive simulations (`Projectile`, `Ideal Gas`, plus 3 Sprint 3 physics/chemistry labs) in `ConceptLab.ts`.

---

## 2. Prioritized Content Gaps & Structural Issues

1. **P0 — Class 11–12 Runtime Content Void (`99/99` chapters empty):** All `1,715` extracted passages and `464` concepts reside in `data/ce3b_staging.db` (`QUALITY_ASSESSED`), with `239` quarantined and `287` unverified math regions blocking direct student publication.
2. **P0 — Zero Formally Approved MCQs (`0/146` runtime MCQs, `0/330` pilot bank):** `80` legacy Grade 10 MCQs lack explanations and `source_content_id`; `66` Ch. 1 research candidates remain `DRAFT` awaiting human review.
3. **P0 — Grade 10 Science Duplicate Subject Mapping:** `SCI-10` (1 ch, 1 topic, 8 LC, 74 MCQs) was created separately from `science_and_technology` (18 ch, 27 topics, 204 LC, 29 MCQs) — requires canonical topic reconciliation without breaking foreign keys.
4. **P1 — Competitive PYQ Verification & Coverage Gaps:** `0` JEE Main papers ingested; `402` JEE Advanced PYQs lack answer keys & solutions; `187` scoring-eligible NEET PYQs lack `solution_text`; `13` NEET visual items remain quarantined; all `602` PYQs have `rights_status = PENDING_LEGAL_REVIEW`.
5. **P1 — Missing Explanations, Diagrams & Provenance:** `100%` of PYQs (`602/602`) lack `solution_text`; `80/146` Grade 10 MCQs lack `explanation`; `8` legacy Ch. 1 Science drafts lack `language` and `source_content_id`.

---

## 3. Research Question-Bank Plan (66 Staged + 264 Remaining)

- **Existing 66 Pilot Candidates (`Chemical Reactions and Equations`, Ch. 1):** `10 R1 / 15 R2 / 10 R3 / 10 R4 / 10 R5 / 11 Reserve`, `0` duplicate stems, `A:25 / B:17 / C:16 / D:16` balanced keys, `48 EASY / 22 MEDIUM / 4 HARD` (author-estimated), `0` formally reviewed.
- **Remaining 264 Candidates (66 each across Ch. 2 `Acids, Bases and Salts`, Ch. 3 `Metals and Non-metals`, Ch. 4 `Carbon and its Compounds`, Ch. 11 `Electricity`):**
  - **Slot Quotas per Topic:** `10 R1_DIAGNOSTIC` (concept recall/misconception probes), `15 R2_GUIDED_PRACTICE` (scaffolded application, excluded from formal rounds), `10 R3_IMMEDIATE` (acquisition criterion), `10 R4_DELAYED` (parallel delayed recall), `10 R5_CONSOLIDATION` (transfer/synthesis), `11 RESERVE` (item replacement).
  - **Cognitive & Difficulty Mix:** Target `~50% EASY / ~35% MEDIUM / ~15% HARD` (explicitly marked `AUTHOR_ESTIMATED` until pilot IRT/classical calibration); single-best-answer 4-option MCQs with plausible misconception-based distractors (no "All/None of the above" crutches, no key-length bias).
  - **Independent Review Criteria:** Verified NCERT/GSEB `source_content_id`, `language='en'`, `QuestionQualityValidator` 12-check pass, independent `REVIEWER` sign-off (`reviewer_id`, `reviewed_at`, `formal_assessment_eligible=True`), and `rebalance_pilot_options()` prior to review.

---

## 4. Reusable Academic Content Factory Architecture

Reuse existing services (`CurriculumPromotionService`, `AcademicReviewService`, `QuestionQualityValidator`, `PYQProcessingEngine`, `ResearchPilotReadinessService`, `TemplateApprovalRecord`) rather than building parallel pipelines:

```text
Source (NCERT PDFs / GSEB / Official PYQs)
  │  [Provenance + Rights Metadata]
  ▼
Extraction & Region Recovery (PDFExtractor + ScientificRecoveryService + PYQProcessingEngine)
  │  [QUARANTINED / RECOVERED_UNVERIFIED / EXTRACTED_NO_CORRUPTION]
  ▼
Curriculum Mapping (Canonical Topic Resolver -> Standard/Subject/Chapter/Topic)
  │  [Reconcile SCI-10 vs science_and_technology; enforce topic_id]
  ▼
Candidate Authoring (QuestionGenerationService / TemplateApprovalRecord / Pilot Blueprints)
  │  [Always created as DRAFT; R2 disjoint from R1/R3/R4/R5]
  ▼
Automated Quality Validation (QuestionQualityValidator 12 checks + stem dedup + option balance)
  │  [Blocks missing language, missing provenance, near-duplicates]
  ▼
Human Academic Review (AcademicReviewService + AcademicContentReviewPanel.ts)
  │  [Active REVIEWER/ADMIN; invalidates review on edit]
  ▼
Versioned Publication & Purpose-Specific Eligibility Gates
```

### Purpose-Specific Eligibility Gates
1. **Learning (`LearningContent`):** Non-quarantined, curriculum-mapped, `APPROVED`/`PUBLISHED`, `safe_only` region gate (no `QUARANTINED` math regions).
2. **Practice (`MCQQuestion` / R2):** `APPROVED`/`PUBLISHED`, valid explanation & `topic_id`, `QuestionQualityValidator` pass (may include `formal_assessment_eligible=False` practice-only items).
3. **Formal Assessment (`ChapterExamService` / `TeacherInterventionService`):** `APPROVED`/`PUBLISHED`, `formal_assessment_eligible=True`, `reviewer_id` & `reviewed_at` present.
4. **Competitive Exams (`Question` / PYQs):** `verification_status='VERIFIED'`, `quarantine_status='CLEAN'`, `eligibility_for_scoring='ELIGIBLE_FOR_SCORING'`, verified `correct_answer_raw`, and cleared `rights_status` for external distribution.
5. **Scientific Research (`STRICT_RESEARCH`):** Formal assessment rules **plus** verified `language`, strict disjointness from R2/prior exposures, active `ResearchApprovalRecord`, and verified participant consent/assent.

---

## 5. Sprint 9B–9F Implementation Roadmap, Workload & Governance

- **Sprint 9B — Curriculum Reconciliation & Staging Promotion Pipeline:** Reconcile Grade 10 `SCI-10` vs `science_and_technology`; implement selective, idempotent promotion of clean Class 11–12 `LearningContent` from `data/ce3b_staging.db` into reviewable `DRAFT`/staged runtime records while keeping `239` quarantined regions blocked.
- **Sprint 9C — Grade 10 Ch. 1 Review & Legacy Remediation:** Academic reviewer pass on `66` Ch. 1 pilot candidates + remediation/quarantine of `80` legacy MCQs lacking explanations/provenance.
- **Sprint 9D — Authoring of Remaining 264 Pilot Items:** Grounded authoring + `QuestionQualityValidator` + option rebalancing across Ch. 2, Ch. 3, Ch. 4, and Ch. 11 (`66` each), queued into `AcademicContentReviewPanel.ts`.
- **Sprint 9E — PYQ Key/Solution & JEE Main Ingestion:** Official answer-key reconciliation for `402` JEE Advanced items, `13` NEET visual reviews, `solution_text` authoring, and JEE Main 2015–2026 ingestion.
- **Sprint 9F — Content Readiness Gate & Integrated Validation:** End-to-end promotion, review, CBT/research eligibility verification, and coverage dashboard update.

### Estimated Academic Review Workload
- **Grade 10 Pilot + Legacy:** `66` Ch. 1 candidates + `264` Ch. 2–4/11 candidates + `80` legacy MCQs = **`410` MCQ reviews** (`~2–3 min/item` $\approx 14$–$20$ reviewer-hours).
- **Competitive PYQs:** `402` JEE Advanced keys/solutions + `13` NEET visual reviews + `187` NEET solutions = **`602` PYQ reviews** (`~3–4 min/item` $\approx 30$–$40$ reviewer-hours).
- **Class 11–12 Math Regions:** `287` `RECOVERED_UNVERIFIED` + `239` `QUARANTINED` regions = **`526` region inspections**.

### Copyright, Provenance & Scientific Validity Restrictions
- `pymupdf` (AGPL) and NCERT/GSEB/JEE/NEET third-party textbook/exam rights (`rights_status = PENDING_LEGAL_REVIEW`) must be cleared before commercial or external public redistribution.
- Author-estimated item difficulties (`EASY`/`MEDIUM`/`HARD`) must never be presented as empirically calibrated psychometric parameters prior to pilot data analysis.
- No bulk AI generation may auto-approve or bypass human `REVIEWER` sign-off.
