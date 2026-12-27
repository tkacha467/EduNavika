# EduNavika — NL-04A.1: Source Corpus Recovery, Mathematical OCR Repair & Reconstruction Readiness Report

**Date:** 2026-12-24  
**Repository:** `D:\EduNavika` (`feat/longitudinal-assessment-engine` @ `6d7915d`)  
**Primary `.venv`:** Unmodified (`Python 3.11.9`)  
**Live Runtime DB:** `D:\EduNavika\data\edunavika_runtime.db` (`106` ch, `624` top, `0` MCQs, `0` `learning_contents` — **Unmodified**)  
**Protected Historical DB:** `D:\EduNavika\edunavika.db` (`SHA-256: aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb` — **Untouched**)

---

## 1. Required Final Verdicts

| Verdict | Status | Evidence |
|---|---|---|
| `GIT_DELETION_DIAGNOSIS` | **PASS** | `git ls-files --deleted` shows 2 unstaged deletions (`GSEB-Dataset/dataset_inventory.csv`, `GSEB-Dataset/dataset_manifest.json`); `0` staged deletions. All PDFs under `GSEB-Dataset/` were never tracked (`.gitignore:55 *.pdf`). |
| `GIT_SOURCE_RECOVERY` | **PASS** | Extracted both deleted manifest files via `git cat-file blob` into `data/recovery/validated/nl04a1_git_recovery/GSEB-Dataset/` with verified SHA-256s. |
| `TEXTBOOK_SOURCE_RECOVERY` | **BLOCKED** | All `13` core Std 11–12 Science textbook PDFs are absent on disk and were never tracked in Git (`.gitignore:55 *.pdf`); requires original-laptop copy or re-acquisition. |
| `SOURCE_MANIFEST_RECOVERY` | **PASS** | `dataset_manifest.json` (`86` docs, `13` Science volumes) and `dataset_inventory.csv` recovered to `data/recovery/validated/nl04a1_git_recovery/GSEB-Dataset/`. |
| `WORKING_TREE_RESTORATION_READINESS` | **PASS** | Exact restoration plan prepared for `dataset_inventory.csv` and `dataset_manifest.json` (awaiting approval before touching working tree). |
| `TOKENIZER_ROOT_CAUSE_DIAGNOSIS` | **PASS** | `rapid_latex_ocr 0.0.9` requires `tokenizers >=0.13.2` (unbounded); `pip` installed `tokenizers 1.0.0`, where `Tokenizer.decode()` is absent (`TOK_METHODS: ['decoder']`), causing `AttributeError` at `rapid_latex_ocr/utils.py:122`. |
| `ISOLATED_DEPENDENCY_COMPATIBILITY` | **PASS** | Tested in isolated `%TEMP%\nl04a1_ocr_venv`: `rapid-latex-ocr==0.0.9` + `tokenizers==0.23.3` (`<1.0.0`) + `chardet==5.2.0` (`<6.0.0`) + `requests` + `numpy<2.0.0` resolved both the `Tokenizer.decode` crash and `chardet` unsigned `.pyd` AppControl block. |
| `MATHEMATICAL_OCR_INFERENCE` | **PASS** | Isolated `LaTeXOCR()` executed `7/7` formula inferences (`0.147s–0.459s` each, including repeated inference) with `0` exceptions. |
| `FORMULA_EXTRACTION_QUALITY` | **PARTIAL** | `6/6` synthetic `arial.ttf` formula renders returned valid LaTeX strings without crashing, but `0/6` exact-match due to plain-font rendering (vs typeset math glyphs); confirms human/SymPy validation & quarantine remain mandatory. |
| `APPLICATION_CONTROL_DIAGNOSIS` | **PASS** | `Microsoft-Windows-CodeIntegrity/Operational` Event `3077`/`3033`/`3118` (`24-12-2026 15:54:08`) confirms Smart App Control (`{0283ac0f-fff1-49ae-ada1-8a933130cad6}`) blocked unsigned `chardet\pipeline\ascii.cp311-win_amd64.pyd`. |
| `REPRESENTATIVE_TEXTBOOK_BENCHMARK` | **BLOCKED** | Blocked because all `13` Std 11–12 Science textbook PDFs are missing on disk (`STD11_EXISTS: False`, `STD12_EXISTS: False`). |
| `MANIFEST_REGRESSION_STATUS` | **PASS** | `DocumentScanner` parsed the recovered `dataset_manifest.json` cleanly (`86` docs), proving `test_scanner_manifest_reconciliation` failed exclusively due to the missing working-tree file. |
| `PRIMARY_ENVIRONMENT_PROTECTION` | **PASS** | `D:\EduNavika\.venv` was not modified. |
| `LIVE_DATABASE_PROTECTION` | **PASS** | `data/edunavika_runtime.db` unchanged (`(106, 624, 0, 0)`). |
| `HISTORICAL_DATABASE_PROTECTION` | **PASS** | `edunavika.db` `SHA-256` unchanged (`aa32cc3f9ca793cb616a368821abf470e5f7ab7e25db20e23ab44abb53e9bdfb`). |
| `NL03R_RECONSTRUCTION_READINESS` | **BLOCKED** | Blocked until the `13` core Std 11–12 Science textbook PDFs are restored (or `data/ce3b_staging.db` is transferred) and approved dependency constraints (`tokenizers<1.0.0`, `chardet<6.0.0`) are applied to `.venv`. |
| **`NL04A1_ACCEPTANCE_STATUS`** | **`PASS`** | Git forensics, manifest recovery, AppControl log proof, isolated `LaTeXOCR` repair & benchmark, and exact missing-textbook inventory are complete. |

---

## 2. Proposed Changes Awaiting Explicit Approval
1. **Working-Tree Manifest Restoration:** Copy `data/recovery/validated/nl04a1_git_recovery/GSEB-Dataset/{dataset_inventory.csv,dataset_manifest.json}` back to `GSEB-Dataset/` (restoring `test_scanner_manifest_reconciliation`).
2. **Primary `.venv` Dependency Pinning:** Pin `tokenizers>=0.13.2,<1.0.0` and `chardet>=4.0.0,<6.0.0` in `.venv` (and `requirements.txt` if approved) so `rapid_latex_ocr 0.0.9` works without `AttributeError` or `chardet` AppControl blocks.
3. **Source Textbook Acquisition:** Copy the `13` core Std 11–12 Science PDFs listed in `nl04a1_textbook_recovery_inventory.json` (or `data/ce3b_staging.db`) from the original laptop.
