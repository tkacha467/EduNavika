# PR-03B.2D — Backend Standard 10 Legacy-Access Guard Remediation

**Date:** 2026-12-24  
**Scope:** Standard 11–12 Science only (Standard 10 permanently retired from active workflows; historical records preserved untouched)  
**Machine-readable report:** [pr03b2d_backend_scope_guards.json](file:///D:/EduNavika/data/processed/reports/pr03b2d_backend_scope_guards.json)

## 1. Summary of Changes

All eight files identified in PR-03B.2C were audited, remediated using centralized `product_scope.py` helpers, and re-scanned for remaining curriculum queries.

| File | Remediation Applied |
| :--- | :--- |
| [product_scope.py](file:///D:/EduNavika/backend/app/domain/product_scope.py) | Added `get_active_supported_standard`, `get_active_supported_subject`, `get_active_supported_chapter`, and `get_active_supported_topic` enforcing `is_active == True` across the full hierarchy and `Standard.grade_number in (11, 12)`. |
| [curriculum.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/curriculum.py) | Guarded `get_standards`, `get_subjects_by_standard`, `get_chapters_by_subject`, `get_topics_by_chapter`, `get_topic`, `get_curriculum_hierarchy` (default `10 -> 11`, rejects unsupported grades with `404`), `get_curriculum_diagnostic` (subject queries joined to active Std 11–12), and `get_chapter_workspace`. |
| [content.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/content.py) | Guarded `get_topic_content`, `create_content`, and `record_topic_study` with `get_active_supported_topic`. |
| [exams.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/exams.py) | Guarded `ask_learning_copilot`, `start_chapter_exam`, `get_concept_lab_topic`, `_resolve_allowed_grades` (removed `[10]` fallback and filtered to `SUPPORTED_GRADES`), and `get_learning_navigator` (`topic_id`/`chapter_id`). Removed unused `Topic` imports. |
| [competitive.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/competitive.py) | Guarded `get_chapter_questions` with `get_active_supported_chapter` and applied `sqlalchemy_publication_eligible_filters(Question)`. |
| [forgetting_signals.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/forgetting_signals.py) | Guarded `create_forgetting_signal` with `get_active_supported_topic`. Removed unused `Topic` import. |
| [learning_events.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/learning_events.py) | Guarded `log_learning_event` with `get_active_supported_topic`. Removed unused `Topic` import. |
| [topic_resolver.py](file:///D:/EduNavika/backend/app/services/topic_resolver.py) | Removed all hardcoded Standard 10 UUIDs and legacy mappings; scoped all lookups to active Standard 11–12 (returns `None` on miss); replaced `Standard.grade_number == 10` fallback in student provisioning with active `SUPPORTED_GRADES` ordered ascending. |
| [teacher_intervention_service.py](file:///D:/EduNavika/backend/app/services/teacher_intervention_service.py) | Updated `_validate_target_content` to use `get_active_supported_topic` and `get_active_supported_chapter`. |
| [test_pr03b2d_backend_scope_guards.py](file:///D:/EduNavika/backend/tests/test_pr03b2d_backend_scope_guards.py) | Added focused tests for direct-ID `404` blocking of Std 10 vs `200` for Std 11 (`standards`, `subjects`, `chapters`, `topics`, `content`, `competitive/questions`, `hierarchy`, `workspace`, `navigator`), write rejections (`learning-events`, `forgetting-signals`, `TeacherInterventionService`), `resolve_topic` safe `None` returns, and historical row preservation. |

## 2. Verification Results

- **Pytest (focused regression):**
  ```text
  .venv\Scripts\python.exe -m pytest backend/tests/test_pr03b2d_backend_scope_guards.py backend/tests/test_pr03b2a_legacy_scope_isolation.py backend/tests/test_pr03a_product_scope_and_auth.py --tb=short -v
  8 passed, 9 warnings in 23.03s (exit code 0)
  ```
- **Ruff:** `0` errors introduced by PR-03B.2D (`exams.py` clean). Pre-existing `F401`/`B904` findings remain untouched in `competitive.py` (13), `learning_events.py:2` (`List`), and `topic_resolver.py:7` (`List`).
- **Database Integrity (No Live Writes):** All SHA-256 checksums match baseline exactly:
  - `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
  - `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
  - `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`

## 3. Remaining Unguarded Queries (Re-Scan & Justification)

1. `curriculum.py:53, 90, 115, 151` — Admin-only `POST` creation endpoints (`get_current_admin`) checking uniqueness/parent existence by ID or grade number.
2. `curriculum.py:180–207, 364–368, 386–387, 408–412, 506–556, 664–672` — Child/parent traversals executed only after the parent entity passed active Standard 11–12 scope validation.
3. `exams.py:194, 363, 436–437` — Parent lookups post-`get_active_supported_*` validation, plus `get_concept_performance_map` iterating active standards through `verify_curriculum_standard_access`.
4. `competitive.py:211` — Queries active child topics only after `chapter_id` passed `get_active_supported_chapter`.
5. `teacher_intervention_service.py:416–417, 429–430, 440–441, 529–530, 642–643, 655–656` — Read-only display enrichment on already-authorized historical `TeacherAction` rows.

## 4. Unresolved Risks

- Pre-existing Ruff warnings (`F401`/`B904`) in `competitive.py`, `learning_events.py`, and `topic_resolver.py` were intentionally left untouched to minimize diff scope.
- `data/edunavika_runtime.db` remains unarchived (WAL mode); when executing archival in a future approved batch, always back up using `sqlite3.Connection.backup()`.
