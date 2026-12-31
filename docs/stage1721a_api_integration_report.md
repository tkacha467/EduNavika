# EduNavika — Stage 1.7.21A: API Integration Report

- Level 3 isolated FastAPI `TestClient` verified:
  - `GET /api/v1/curriculum/hierarchy?grade=11` → `200 OK`, `total_subjects=1` (fixture).
  - `GET /api/v1/curriculum/hierarchy?grade=11&exam_code=JEE_MAIN` → `200 OK`, `total_subjects=0` (verifies zero silent fallback when `exam_topics` is empty).
