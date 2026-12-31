# EduNavika — SYNC-04 Auth & Account Isolation Report

| Check | Endpoint / Method | Expected | Actual | Status |
|---|---|---:|---:|---|
| Invalid password login | `POST /api/v1/auth/login` | `401` | `401` | PASS |
| Weak password (<12 chars) | `POST /api/v1/auth/register` | `400` | `400` | PASS |
| Out-of-scope Grade 10 register | `POST /api/v1/auth/register` | `422` | `422` | PASS |
| Register Student A (Std 11) & B (Std 12) | `POST /api/v1/auth/register` | `201, 201` | `201, 201` | PASS |
| Role fidelity (`student`, `teacher`, `admin`) | `POST /api/v1/auth/login` | exact | `["student", "teacher", "admin"]` | PASS |
| Missing CSRF on refresh | `POST /api/v1/auth/refresh` | `403` | `403` | PASS |
| Cross-student IDOR (progress) | `GET /api/v1/adaptive/progress/{id_b}` as A | `403` | `403` | PASS |
| Cross-student IDOR (revision plan) | `GET /api/v1/adaptive/revision-plan/{id_b}` as A | `403` | `403` | PASS |
| Student → Teacher cohorts RBAC | `GET /api/v1/teacher/my-cohorts` as A | `403` | `403` | PASS |
| Authenticated `GET /api/v1/auth/me` | `GET /api/v1/auth/me` as A | `200` | `200` | PASS |
| Persistence across backend restart | `POST /api/v1/auth/login` as A | `200`, same ID | `200`, `student_a_id_preserved: true` | PASS |

No tokens, passwords, or session secrets were persisted in any report or result artifact.
