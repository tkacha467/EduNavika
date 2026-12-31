# EduNavika — SYNC-04 Blocker Register

| ID | Severity | Area | Description | Required Action |
|---|---|---|---|---|
| S4-BLK-01 | Medium (Release Gate) | PostgreSQL 17.12 | `postgresql-x64-17` service is `Running` on `127.0.0.1:5432`, but `EDUNAVIKA_PG_TEST_URL` is unset | Owner supplies disposable non-production `EDUNAVIKA_PG_TEST_URL` to run `p1q2r3s4t5u6` PG rehearsal |
| S4-BLK-02 | Medium (Real Corpus) | Corpus / DB Assets | `canonical_curriculum_manifest_v2.json` and `edunavika_release_candidate.db` are absent in both workspaces (`GSEB-Dataset` PDFs exist in `D:\EduNavika` only: `52` JEE, `12` NEET) | Restore or re-generate canonical manifest & RC DB when approving real-corpus acceptance |
| S4-BLK-03 | Low (Dev Dependencies) | `npm audit` | `0` production vulnerabilities; `6` dev-only advisories (`3` moderate, `3` critical) tied to `vitest` 2.x tree requiring major upgrade to `vitest@5.1.2` | Plan dedicated `chore(deps): upgrade vitest` PR; keep dev servers bound to `127.0.0.1` |
| S4-BLK-04 | Low (Test Hygiene) | `test_database_isolation.py` | Creates a `0`-byte `edunavika.db` in clean worktrees when run without a pre-existing `edunavika.db` | Guard fixture read-only open with existence check in a follow-up test-hygiene PR |
| S4-BLK-05 | Deferred | Optional Packages | `rapidocr-onnxruntime`, `rapid_latex_ocr`, `pymupdf`, `faiss-cpu`, `requirements-research.txt` deferred | Install only in dedicated OCR/research environments |
