# NL-04A.2 — Controlled Environment Repair, Manifest Restoration & Textbook Recovery Validation Report

- **Generated:** 2026-12-24T11:26:18.768459+00:00
- **Repository:** `D:\EduNavika` (`feat/longitudinal-assessment-engine` @ `6d7915d`)
- **Primary Python:** `D:\EduNavika\.venv\Scripts\python.exe` (`3.11.9`)

## 1. Approved Dataset Manifest Restoration
- Restored `GSEB-Dataset/dataset_inventory.csv` (`20,111` bytes, `SHA-256: b0eccd71084b8f77e2c480cf5438dc42d04979f347b5520178b85f4f90270b2c`, `86` rows) and `GSEB-Dataset/dataset_manifest.json` (`80,144` bytes, `SHA-256: f0751a00f391b9a91a3eeb83bdfa64fd027ea9bfb22cf6646b60606d359ca27c`, `86` entries) from `data/recovery/validated/nl04a1_git_recovery/GSEB-Dataset/`.
- CSV/JSON path overlap: `86/86`. Git index unchanged.
- Restoring manifest metadata does **not** restore the 13 missing Standard 11–12 Science textbook PDFs.

## 2. Primary Environment OCR Dependency Repair
- Pre-repair `pip freeze` (`106` packages) and `pip check` (`No broken requirements found.`) recorded.
- Installed `tokenizers==0.23.3` (from `1.0.0`) and `chardet==5.2.0` (from `7.8.0`) in `D:\EduNavika\.venv`; `requests 2.34.2` and `rapid-latex-ocr 0.0.9` preserved.
- Post-repair `pip check`: `No broken requirements found.`
- Smoke test in `.venv`: `Tokenizer.decode` present (`true`), `chardet 5.2.0` pure-Python loaded without Smart App Control block, `fitz 1.27.2`, `RapidOCR()`, and `LaTeXOCR()` all initialized cleanly.
- Updated `requirements.txt` minimally with `tokenizers>=0.13.2,<1.0.0`, `chardet>=4.0.0,<6.0.0`, and `requests`.

## 3. Formula Recognition Benchmark (14 Samples)
- Execution successes: `14/14`
- Exact string matches: `3/14`
- Whitespace/bracing-normalized matches: `6/14`
- SymPy-equivalent matches: `9/14`
- Failure categories observed: `whitespace_or_formatting` (extra spaces or `{...}` around `\frac`), `symbol_or_token_mismatch` (e.g., italic `v` read as `\nu`, `log` misread).

## 4. Textbook Source Recovery & Regression Verification
- `D:\EduNavika\data\recovery\incoming\textbooks\` does not exist (`0/13` core Standard 11–12 PDFs available). Representative textbook benchmark is **BLOCKED** until source PDFs are provided.
- `backend/tests/test_ingestion_scanner.py`: **1 passed, 3 skipped** (`test_scanner_manifest_reconciliation` passed).
- `pr03_scope`: **9 passed**.
- `ingestion`: **20 passed, 3 skipped, 1 failed** (`test_production_ingestion_gate.py::test_1_valid_reviewed_text_only_question`, baseline `ValueError: No eligible verified questions available for assessment in 'NEET_UG'`).
- `math_ocr`: **135 passed, 4 skipped, 2 failed** (`test_ocr_and_structure_auditors.py::test_structure_auditor_representative_books` and `test_ocr_auditor_scan` — missing physical textbook PDFs).
- `llm_and_recovery`: **24 passed, 1 skipped, 1 failed** (`test_asset_linking_and_review.py::test_assessment_session_diagram_serialization`, baseline `ValueError`).

## 5. Protected Database Verification
- `edunavika.db` SHA-256: `aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` (unchanged).
- `data/edunavika_runtime.db`: `integrity_check=ok`, `foreign_key_check=[]`, Alembic `n0c1d2e3f4a5`, `106` chapters, `624` topics, `0` MCQs, `0` `learning_contents`.

## 6. Final Verdicts
- **BASELINE_PROTECTION:** `PASSED`
- **DATASET_MANIFEST_RESTORATION:** `PASSED`
- **MANIFEST_RECONCILIATION_TEST:** `PASSED`
- **VENV_ROLLBACK_PREP:** `PASSED`
- **PRIMARY_OCR_DEPENDENCY_REPAIR:** `PASSED`
- **REQUIREMENTS_CONSTRAINT_UPDATE:** `PASSED`
- **RAPID_LATEX_OCR_PRIMARY_EXECUTION:** `PASSED`
- **FORMULA_RECOGNITION_ACCURACY:** `PARTIAL (14/14 executed, 3/14 exact, 6/14 normalized, 9/14 SymPy-equivalent)`
- **GENERAL_PDF_TEXT_EXTRACTION:** `PASSED (PyMuPDF 1.27.2 + RapidOCR verified)`
- **TEXTBOOK_SOURCE_RECOVERY:** `BLOCKED (0/13 core Std 11-12 PDFs; incoming/textbooks/ absent)`
- **REPRESENTATIVE_TEXTBOOK_BENCHMARK:** `BLOCKED (dependent on missing Std 11-12 textbook PDFs)`
- **FAISS_COMPATIBILITY:** `BLOCKED (Windows Application Control blocks _swigfaiss.pyd)`
- **BM25_RETRIEVAL:** `PASSED`
- **LOCAL_GGUF_INFERENCE:** `PASSED (preserved operational; app & settings verified)`
- **PR03_PRODUCT_SCOPE_ISOLATION:** `PASSED (9/9 passed)`
- **FULL_CORPUS_RECONSTRUCTION_READY:** `BLOCKED (awaiting 13 core Std 11-12 textbook PDFs)`
- **RUNTIME_DB_UNCHANGED:** `PASSED (106 chapters, 624 topics, 0 MCQs, 0 learning_contents, integrity ok)`
- **HISTORICAL_DB_UNCHANGED:** `PASSED (SHA-256 aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb)`
