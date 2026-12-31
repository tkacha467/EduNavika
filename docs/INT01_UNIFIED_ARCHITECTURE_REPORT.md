# EduNavika — INT-01 Unified Architecture Report

The unified candidate in `D:\EduNavika_INT01` combines:
- **Frontend SPA (`FREEZE-01` + `SYNC-03`):** Route-level code splitting, login-intent shell prefetching, listener-leak fixes, responsive shell, global search, connectivity banner, per-account cache isolation, async deduped logout, and race-free `authEpoch` refresh guard.
- **Backend Security (`SEC-01` + `P1`):** HTTP security headers middleware + `Cache-Control: no-store` on `/api/v1/auth*`, trusted-proxy client IP resolution, hashed DB-backed auth rate limiting, 12-char password change/reset + `token_version` revocation.
- **Curriculum, Retrieval & Exam Intelligence:** GSEB textbook ingestion, `section_role_classifier.py`, `glyph_recovery.py`, `pyq_reconstruction.py`, shared `exam_asset_registry` contract, fail-closed `VERIFIED` + `BODY` retrieval gates, and persistent `syllabus_models` + Alembic `p1q2r3s4t5u6`.
- **Knowledge Intelligence & CBT:** `KI-01`–`KI-09` (active runtime `HEURISTIC_OR_COLD_START`), official JEE/NEET marking policies.
- **Remaining disconnected/deferred items:** Real-corpus manifest path (`canonical_curriculum_manifest_v2_proposed.json`), Stage `1.7.26A.3` dense/hybrid RRF evaluation, and PostgreSQL 17.12 live rehearsal.
