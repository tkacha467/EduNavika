# EduNavika — RC-01 Blocker Register

**Audit Date:** 2026-12-29

| ID | Blocker | Severity | Owner / Gate | Evidence |
| :--- | :--- | :---: | :--- | :--- |
| **B1** | `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` is a `1,028`-byte zero stub; Ollama `11434` offline | **P0** | Local AI Runtime | File header `b'GGUF\x00\x00...'`, `TcpTestSucceeded=False` |
| **B2** | `0` approved Std 11–12 PCMB MCQs in runtime DB (`146/146` are retired Grade 10 `DRAFT`) | **P0** | Academic Review | PR-05.4 SQLite audit |
| **B3** | `3` critically under-extracted Part-2 PDFs in `ce3b_staging.db` (`Physics P2` `1`/`1`, `Maths P2` `23`) | **P1** | Corpus Ingestion | PR-05.7 SQLite audit |
| **B4** | `JEE_ADV_2025_P1_EN` points to `2025_2_English.pdf` (Paper 2 PDF) | **P1** | PYQ Data Integrity | PR-05.7 PDF header proof |
| **B5** | `0` JEE Main PDFs / examinations in local corpus & runtime DB | **P1** | Acquisition | PR-05.6 inventory |
| **B6** | `7/12` NEET PDFs require OCR; `3/12` carry `aglasem.com` branding; `neet-2020.pdf` missing `3` pages | **P1** | Acquisition / OCR | PR-05.7 NEET audit |
| **B7** | Live PG 17 test env vars (`EDUNAVIKA_PG_TEST_URL`/`ADMIN_URL`) not supplied in session | **P1** | Infrastructure | `NOT_SET` probe (service running on `5432`) |
| **B8** | `0` rights-cleared PDFs / items | **P0 (Pub)** | Legal / Provenance | All raw PDFs `UNVERIFIED` |
| **B9** | `0` `learning_events`, `0` `research_approval_records`, `0` `research_pseudonyms` | **P0 (ML)** | Research Governance | PR-05.1 / PR-05.3 / PR-05.4 |
| **B10** | `18` backend tests depend on absent git-ignored `data/*` artifacts; `4` need optional `joblib` | **P2** | CI / Test Portability | `TEST_FAILURE_REGISTER.md` |
