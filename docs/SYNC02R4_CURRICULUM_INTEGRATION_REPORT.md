# EduNavika — SYNC-02R.4 Curriculum Integration Report

## 1. Integrated Curriculum Intelligence Modules (`backend/app/`)

All 9 untracked backend modules from Isha's verified backup had **zero overlap** with incoming commits and were integrated unchanged:

| Module | Purpose | Status |
|---|---|---|
| `backend/app/domain/question_eligibility.py` | Question eligibility rules for practice, exam, and formal assessment | Integrated unchanged |
| `backend/app/domain/syllabus_mapping.py` | Deterministic syllabus-to-curriculum topic mapping | Integrated unchanged |
| `backend/app/ingestion/exam_asset_registry.py` | Stage 1.7.20 content-based PDF validation, macOS metadata exclusion, stable asset IDs, category classification | Integrated unchanged |
| `backend/app/ingestion/glyph_recovery.py` | Stage 1.7.25 mathematical glyph recovery | Integrated unchanged |
| `backend/app/ingestion/provenance_backfill.py` | Provenance metadata backfill | Integrated unchanged |
| `backend/app/ingestion/pyq_reconstruction.py` | Stage 1.7.22 PYQ reconstruction | Integrated unchanged |
| `backend/app/ingestion/section_role_classifier.py` | Stage 1.7.6 textbook section-role classification (`VERIFIED` + `BODY` fail-closed gate) | Integrated unchanged |
| `backend/app/ingestion/textbook_corpus_migration.py` | Stage 1.7.12.8 unified textbook corpus migration | Integrated unchanged |
| `backend/app/models/syllabus_models.py` | Stage 1.7.21A persistent ORM models (`syllabus_versions`, `syllabus_units`, `syllabus_curriculum_mappings`) | Integrated unchanged (Alembic registration pending SYNC-03) |

## 2. Integrated Scripts & Tests

- **Scripts (3):** `backend/scripts/ensure_dev_env.py`, `backend/scripts/init_dev_db.py`, `backend/scripts/stage1718_integrate_gseb_curriculum.py`
- **Regression tests (16):** `test_p0_1_dev_entry_flow.py`, `test_p0_auth_audit_regression.py`, `test_p1_auth_security_hardening.py`, and `test_stage1_7_{6,7,8,9,12_4,12_8,20,21,21a,22,23,25,26}_*.py`
- **Preserved research & handoff artifacts (245):** `docs/` (`172`), `docs/handoff/` (`5`), `data/processed/` (`67` untracked + `1` tracked `ce2_pilot_std11_physics_p1_report.json`). Historical results were preserved verbatim without rewriting.

## 3. Dual Examination Asset Registry Analysis

Two distinct modules exist with non-overlapping paths and complementary responsibilities:

| Attribute | `backend/app/services/exam_asset_registry.py` (Incoming PR-05.9) | `backend/app/ingestion/exam_asset_registry.py` (Isha Stage 1.7.20) |
|---|---|---|
| Role | Manifest-level reconciliation across `ce4r_granular_manifest.json`, `ce4r_corpus_inventory.json`, and local JEE/NEET directories | File/content-level deterministic validation (`%PDF-` signature, non-empty size, macOS metadata exclusion) and asset classification |
| Output identifier | `record_id` | `stable_asset_id` (`asset_<16-hex>`) |
| SHA-256 casing | Lowercase hex | Uppercase hex |
| Rights / verification separation | Combines `official_answer_key_verified`, `rights_status`, `availability_status` | Strictly separates `SourceVerificationStatus`, extraction quality, and publication rights |
| Import collision | None | None |

**Recommended SYNC-03 action:** Normalize SHA-256 casing to lowercase (or case-insensitive helper) and have `services/exam_asset_registry.py` delegate PDF signature validation, macOS metadata filtering, and asset classification to `ingestion/exam_asset_registry.py` so there is a single source of truth for asset validation.

## 4. Retrieval Leakage & Section-Role Enforcement

The integrated `content_eligibility.py`, `bm25.py`, `dense.py`, `hybrid.py`, `retrieval/service.py`, and `textbook_rag_service.py` now enforce an optional, fail-closed `enforce_explanation_eligibility` / `enforce_section_role_eligibility` gate across BM25, Dense, Hybrid RRF fusion, `RetrievalService`, and `TextbookRAGService`. Dedicated helpers (`retrieve_textbook_explanations`, `retrieve_for_explanation`) always enforce `classification_status == VERIFIED` and `section_role == BODY` for textbook passages while preserving backward compatibility for existing callers.
