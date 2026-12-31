# EduNavika — SYNC-02R.4 Unified Architecture Report

## 1. End-to-End Integration Trace

| Pipeline Stage | Incoming Component(s) | Integrated Isha Component(s) | Alignment Status |
|---|---|---|---|
| Curriculum & textbook ingestion | `textbook_models.py`, `batch_staging_service.py`, `curriculum_migration.py` | `textbook_corpus_migration.py`, `glyph_recovery.py`, `section_role_classifier.py`, `provenance_backfill.py` | Complementary; no collision |
| Verified learning content | `content_eligibility.py`, `CurriculumPromotionService` | `is_textbook_explanation_eligible`, `is_candidate_explanation_eligible` | Integrated in `content_eligibility.py` |
| Syllabus & exam scope | `ProductScopePolicy`, `exam_topics` | `syllabus_mapping.py`, `syllabus_models.py` (`syllabus_versions`, `syllabus_units`, `syllabus_curriculum_mappings`) | **Disconnected at Alembic/metadata layer** (`syllabus_models` not imported in `backend/app/models/__init__.py`) |
| PYQ & question eligibility | `services/exam_asset_registry.py`, `PYQProcessingEngine`, `marking_policies.py` | `ingestion/exam_asset_registry.py`, `pyq_reconstruction.py`, `question_eligibility.py` | **Dual registry contract divergence** (SHA-256 casing, `record_id` vs `stable_asset_id`) |
| Retrieval & AI tutor | `RetrievalService`, `TextbookRAGService`, `LearningCopilotService` | `enforce_explanation_eligibility` across BM25/Dense/Hybrid + `retrieve_textbook_explanations` + `retrieve_for_explanation` | Integrated and backward-compatible |
| Knowledge intelligence & revision | KI-01–KI-09 (`AdaptiveRevisionDecisionEngine`, `ResearchInferenceService`, capacity-constrained revision planner) | Compatible; operates on `learning_events`, `topic_performances`, `revision_plans` | Preserved intact |
| Practice & Competitive CBT | `ChapterExamService`, `AdaptivePractice`, 6 CBT modes | Compatible | Preserved intact |
| Frontend SPA (Student/Teacher/Admin) | UI-01–UI-12, `AppShell`, `GlobalSearch`, `connectivityService`, `router.ts` | Async deduped `authService.logout()`, role-preserving login, precise `api.ts` 401/403 refresh contract | Integrated (frontend toolchain blocked by missing `node_modules`) |
| Auth, security & runtime isolation | `auth_models.py`, `db_guard.py`, `PureWindowsPath` guard, CORS fail-closed | `resolve_client_ip()`, `TRUSTED_PROXIES`, `AUTH_RATE_LIMIT_*`, 12-char password + `token_version` revocation, `run_edunavika.bat` guards | Integrated |

## 2. Identified Architectural Blockers & Debt for SYNC-03

1. **Syllabus ORM Registration (Blocker for DB persistence):** `backend/app/models/syllabus_models.py` is not imported in `backend/app/models/__init__.py`, so Alembic `target_metadata` exposes `52` tables instead of `55`.
2. **Dual `exam_asset_registry.py` Contract Alignment:** Unify PDF signature validation, macOS metadata exclusion, and canonical SHA-256 casing between `services/exam_asset_registry.py` and `ingestion/exam_asset_registry.py`.
3. **Hardcoded Original DB Path in Test:** `backend/tests/test_p0_1_dev_entry_flow.py::test_real_demo_db_clone_login_and_onboarding_ready` hardcodes `Path("D:/EduNavika/data/demo/edunavika_final_rc.db")` and asserts exactly `4` active users (actual owner DB has `5`). Should be refactored to use an isolated fixture/temp DB or optional env var.
4. **Frontend Dependency Installation:** `D:\EduNavika_Integration\frontend\node_modules` is not installed yet (`tsc`, `vitest`, `vite build` deferred to next stage when dependency installation is approved).
5. **No `backend/app/api/v1/api.py`:** Router wiring lives directly in `backend/app/main.py` / v1 router modules (minor documentation drift only).
