# EduNavika — SYNC-03 Examination Asset Contract Report

## 1. Shared Utilities Introduced

Added `normalize_sha256(digest: Optional[str]) -> Optional[str]` in `backend/app/ingestion/exam_asset_registry.py` (canonical lowercase hex).

Updated `backend/app/services/exam_asset_registry.py` to reuse shared helpers from `backend/app/ingestion/exam_asset_registry.py`:
- `normalize_sha256()` for all `checksum_sha256` fields (granular manifest records and acquired 2026 PDFs).
- `is_macos_metadata_artifact()` to exclude `__MACOSX`, `._*`, and `.DS_Store` entries during reconciliation.
- `validate_pdf_signature()` to surface `pdf_signature_valid` when disk PDFs are present.

## 2. Backward Compatibility Preserved

- `services/exam_asset_registry.py` retains `record_id`, `pr05_9-v1.0` schema, and family-level counts.
- `ingestion/exam_asset_registry.py` retains `asset_id` (`stable_asset_id`), `stage1720-v1.0` schema, `AssetCategory`, `SourceVerificationStatus`, and duplicate-group detection.
- Hash comparisons are now canonicalized to lowercase without breaking historical manifests.

## 3. Regression Test Coverage

Added `backend/tests/test_sync03_exam_asset_contract.py` covering:
- Uppercase, lowercase, whitespace-padded, empty, and `None` SHA-256 normalization.
- macOS metadata artifact exclusion (`__MACOSX`, `._*`, `.DS_Store`).
- Missing, empty, invalid (`<html>`), and valid `%PDF-` signature checks.
- Duplicate detection for identical content with different filenames.
- Manifest compatibility and lowercase hash normalization in `build_versioned_exam_asset_registry()`.
