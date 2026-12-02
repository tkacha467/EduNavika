# EduNavika Security Posture & Controls

## 1. Implemented Security Controls
- **Authentication & Session Binding (`auth.py`, `authentication_service.py`, `security.py`):**
  - `15`-minute `HS256` JWT access tokens signed & verified with **`PyJWT>=2.10.1`** (`python-jose` and transitive `ecdsa` removed to eliminate `PYSEC-2026-4298` and `PYSEC-2026-1325`).
  - Explicit algorithm allowlist (`ALLOWED_JWT_ALGORITHMS = ("HS256",)`), mandatory signature & `exp` validation, and required claims (`sub`, `sid`, `v`, plus `iat` emitted on all issued tokens), bound to `AuthSession` (`sid`) and `User.token_version` (`v`).
  - Existing `HS256` access tokens signed under the same `SECRET_KEY` remain cryptographically compatible across the `python-jose -> PyJWT` transition (rotating `SECRET_KEY` forces clean re-login as intended).
  - `HttpOnly` refresh cookies (`edunavika_refresh`, `path="/api/v1/auth"`) with atomic single-use rotation and family revocation on replay.
  - Double-submit session-bound CSRF (`edunavika_csrf` cookie with `path="/"` for SPA readability + `X-CSRF-Token` header) on `/auth/refresh` and `/auth/logout`.
- **Authorization & Isolation (`security.py`):**
  - Horizontal student IDOR protection (`verify_student_ownership`, `resolve_authorized_student_id`, `get_authorized_attempt`).
  - Teacher default-deny scope on student analytics (until verified teacher-cohort assignments exist).
  - Standard 10 vs. Class 11–12 curriculum & competitive exam boundary (`verify_curriculum_standard_access`).
  - Phase 1.1S authoring RBAC (`POST /content`, `POST /mcqs`, `PATCH /mcqs/{id}/status`, `POST /standards`, `/subjects`, `/chapters`, `/topics`, `/curriculum/package/import`).
  - Phase B.1 curriculum package export guard (`GET /curriculum/package/export` and `/package/export` alias gated by `get_current_admin`: `401` anonymous, `403` non-admin).
  - Phase B.1 teacher action ownership (`POST /teacher-actions` and `GET /teachers/{id}/actions` enforced via `verify_teacher_ownership`: `403` cross-teacher impersonation, `200`/`201` owner teacher or admin oversight).
  - Public utility input bounds: `POST /mcqs/check-duplicate` (`question_text` `min_length=5, max_length=2000`) and `POST /retrieval/search` (`query` `min_length=2, max_length=500`, `top_k` `1..20`).
- **Configuration Fail-Closed (`config.py:54-61`):** Production (`ENV=production|prod`) rejects missing/short/insecure `SECRET_KEY` (`< 32` chars) and rejects `sqlite:///`.

## 2. Authoritative Endpoint Authorization Matrix
| Surface | Auth / Guard | Notes |
|---|---|---|
| `POST /auth/register`, `POST /auth/login`, `GET /health` | Public (`register`/`login` issue session + cookies) | `login` returns `JSONResponse` + `HttpOnly` refresh + CSRF cookies |
| `POST /auth/refresh`, `POST /auth/logout` | Refresh cookie + `X-CSRF-Token` double-submit | Single-use rotation + family reuse revocation |
| `GET /standards`, `/subjects`, `/chapters`, `/topics`, `/curriculum/diagnostic/*`, `POST /retrieval/search`, `POST /mcqs/check-duplicate` | Public read / bounded search | Curriculum taxonomy & bounded read-only utilities |
| `POST /standards`, `/subjects`, `/chapters`, `/topics`, `/curriculum/package/import`, `GET /curriculum/package/export`, `GET /package/export` | `get_current_admin` | Admin-only curriculum structure & package distribution |
| `POST /content`, `POST /mcqs`, `PATCH /mcqs/{id}/status` | `get_current_teacher` / `get_current_admin` + `verify_curriculum_standard_access` | Non-admins cannot create `APPROVED`/`PUBLISHED`/`ARCHIVED` MCQs directly |
| `POST /teacher-actions`, `GET /teachers/{id}/actions` | `get_current_teacher` + `verify_teacher_ownership` | Owner teacher or Admin oversight only |
| `POST /assessments`, `POST /assessments/{id}/publish`, `GET /competitive/review/*`, `POST /competitive/questions/{id}/review` | `get_current_teacher` / `get_current_reviewer` | Students rejected with `403` |
| Student `/adaptive/*`, `/attempts/*`, `/learning-events`, `/revision-plans`, `/forgetting-signals`, `/students/{id}/*`, `/competitive/*` | `get_current_student` + `verify_student_ownership` / `resolve_authorized_student_id` / `get_authorized_attempt` | Horizontal IDOR blocked (`403`) |

## 3. Credential Hygiene & Operational Notes
- Historical default credentials previously present in `Login.ts` (`36956ab`, `f1e74c5` on `origin/master`) were removed from `HEAD` (`topic_resolver.py` also no longer queries any personal email).
- **Separate Historical Cleanup & Push Gate:** Because commits `36956ab` and `f1e74c5` remain in `origin/master` history with `@gmail.com` / `@marwadiuniversity.ac.in` credentials, remote publication remains **`BLOCKED`** until the repository owners explicitly confirm those credentials have been rotated, invalidated, or proven inactive. A separate coordinated Git history purge (`git filter-repo` / BFG + force-push window) is recommended after owner credential rotation.
- **Zero Open Application-Code Phase B–D Security Blockers.**
