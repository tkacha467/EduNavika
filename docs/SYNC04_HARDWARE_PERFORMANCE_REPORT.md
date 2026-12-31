# EduNavika — SYNC-04 Hardware & Runtime Performance Report

Measured on owner's Windows laptop during isolated sequential SYNC-04 E2E validation (no heavy AI workloads executed):

| Metric | Measured Value |
|---|---:|
| Alembic `upgrade head` (25 revisions, SQLite) | `2623.9 ms` |
| Backend cold startup (`uvicorn`, `156` routes) | `3395.3 ms` |
| Backend restart startup | `3487.4 ms` |
| Frontend Vite dev server startup | `2054.0 ms` |
| `GET /api/v1/openapi.json` | `11.15 ms` |
| `POST /api/v1/auth/login` (bcrypt) | `272.61 ms` |
| `GET /api/v1/auth/me` | `2.65 ms` |
| `GET /api/v1/curriculum/hierarchy` | `8.12 ms` |
| `GET /api/v1/adaptive/progress/{id}` | `14.01 ms` |
| `GET /api/v1/adaptive/revision-plan/{id}` | `5.16 ms` |
| `GET /api/v1/teacher/my-cohorts` | `11.47 ms` |
