# Sprint 9D — Competitive Examination Intelligence & CBT Expansion

## 1. Competitive Question Inventory (`data/edunavika_runtime.db`, 602 PYQs)
- **NEET UG (`200` items, `NEET_2021_M4`):** `187` `VERIFIED` (`ELIGIBLE_FOR_SCORING`), `13` `REVIEW_PENDING` (`diagram_asset_url` present, missing keys), `200` missing `solution_text`.
- **JEE Advanced (`402` items):** `2023 P1` (`128`, `26` diagrams), `2024 P1` (`130`, `22` diagrams), `2025 P1` (`144`, `43` diagrams); all `402` at `EXTRACTED`/`REVIEW_REQUIRED`, missing official answer keys & `solution_text`.
- **Identity Reconciliation Finding:** Within each JEE Advanced Paper 1, `paper_question_number` repeats `5–8` times across Mathematics, Physics, and Chemistry sections (`1..17` / `1..16`). `PYQProcessingEngine.audit_competitive_question_inventory()` reconciles identities by `(exam_code, exam_year, paper_code, topic_id, section, paper_question_number)` without deleting existing records.
- **JEE Main Blocker:** `0` local JEE Main PDFs or official NTA answer keys exist in `data/` or `ce1_corpus_inventory.json`. No questions or keys were invented.

## 2. JEE Main Ingestion & Versioned Answer-Key Intelligence
- Added `PYQProcessingEngine.ingest_jee_main_paper()` (reusable NTA `+4/-1` SCQ & numerical pipeline with `content_hash` dedup, validated on a disposable DB with `TEST_ONLY` fixtures).
- Enhanced `reconcile_official_answer_key()` with `key_version`, composite `(topic_id, paper_question_number)` / `question_id` lookup, multiple-correct (`"A,C"`), numerical tolerance bounds, `DROPPED_FULL_MARKS` / `DROPPED_EXCLUDED`, and `QuestionVerificationLog` audit entries (never LLM-inferred).
- Updated `CompetitiveScoringEngine` / `CompetitiveAssessmentService.submit_assessment()` for dropped-question scoring and evidence-based `negative_marking_loss`, `average_time_per_attempted_question_seconds`, `topic_mistakes`, and per-subject `attempted` / `accuracy_pct`.

## 3. Competitive CBT & Analytics Workspace
- Added multi-subject section jump buttons above the Question Palette and `Negative Marking Impact` / `Avg. Time / Attempted Question` cards in `ExamWorkspace.ts` (zero fabricated rank, percentile, admission probability, or scientific forgetting predictions).
