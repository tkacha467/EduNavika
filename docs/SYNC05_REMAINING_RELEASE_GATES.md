# EduNavika — SYNC-05 Remaining Production Release Gates

Synchronization closure completes **development integration** only. The following items remain **explicitly open** before any production release or scientific ML claim:

| Gate | Status | Notes |
|---|---|---|
| Live PostgreSQL 17.12 migration rehearsal (`p1q2r3s4t5u6`) | **OPEN / BLOCKED** | `postgresql-x64-17` running on `127.0.0.1:5432`; awaiting owner-supplied `EDUNAVIKA_PG_TEST_URL` |
| Real-corpus artifact mapping & restoration | **OPEN** | `canonical_curriculum_manifest_v2.json` & `edunavika_release_candidate.db` absent (`canonical_curriculum_manifest_v2_proposed.json` tracked in Git) |
| Development `npm` advisories (`6`: `3` moderate, `3` critical) | **OPEN** | `0` production vulns; dev advisories require separate `vitest` 2→5 major upgrade PR |
| Optional AI / OCR / Research dependencies | **DEFERRED** | `rapidocr-onnxruntime`, `rapid_latex_ocr`, `pymupdf`, `faiss-cpu`, `requirements-research.txt` |
| Prospective ML / knowledge-decay validation | **NOT_READY** | Active runtime uses `HEURISTIC_OR_COLD_START` deterministic mode |
| Real-data CBT & student E2E acceptance | **OPEN** | Synthetic workflow & marking-policy checks pass; real PYQ corpus acceptance pending |
