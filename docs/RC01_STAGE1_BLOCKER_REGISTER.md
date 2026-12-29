# EduNavika — RC-01 Stage 1 Blocker Register

**Date:** 2026-12-29

| ID | Finding | Status | Severity | Involved Asset / Module | Acceptance Criteria |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **S1-01** | `JEE_ADV_2025_P1_EN` has `144` rows (`3x` declared `48`), duplicates, and mixes P1 & P2 while linking `2025_2_English.pdf` | Confirmed | **CRITICAL** | `edunavika_runtime.db` (`exam_papers`, `questions`) | Separate clean `P1` & `P2` rows in disposable DB matching exact PDF headers & question counts |
| **S1-02** | `Std-11 Physics P2` (`1`p), `Std-12 Physics P2` (`1`p), `Std-12 Maths P2` (`23`p) truncated to trailing pages | Confirmed | **CRITICAL** | `ce3b_staging.db` (`learning_contents`), `batch_staging_service.py` | Full page-range coverage across all chapters in disposable staging copy |
| **S1-03** | `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` is a `1,028`-byte zero stub; Ollama `11434` offline | Confirmed | **P0** | `models/`, `on_device_llm` | Real verified weights or live Ollama responding with grounded citations |
| **S1-04** | `0` approved Std 11–12 PCMB MCQs in runtime DB (`146/146` are retired Grade 10 `DRAFT`) | Confirmed | **P0** | `edunavika_runtime.db` (`mcq_questions`) | Human-reviewed, `APPROVED`, provenance-linked Std 11–12 bank |
| **S1-05** | Live PostgreSQL 17 DDL/DML unverified (`EDUNAVIKA_PG_TEST_URL` / `ADMIN_URL` unset) | Confirmed | **P1** | `postgresql-x64-17`, `test_sprint10b2_postgresql_integration.py` | `5/5` PG 17 tests x2 consecutive runs pass |
| **S1-06** | `0` JEE Main PDFs; `7/12` NEET PDFs scanned/OCR, `3/12` `aglasem.com`, `neet-2020.pdf` missing `3`p | Confirmed | **P1** | `GSEB-Dataset/` | Official clean replacements + rights documentation |
| **S1-07** | `0` `learning_events`, `0` `research_approval_records`, `0` `research_pseudonyms`; `0` rights-cleared PDFs | Confirmed | **P0 (ML/Pub)** | Governance & Research tables | Real approvals, consent, and consented R1–R5 data |
