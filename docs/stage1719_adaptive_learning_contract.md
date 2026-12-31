# EduNavika — Stage 1.7.19: Adaptive Learning Contract & Compatibility

**Date:** 2026-12-30 | **Production Mode:** `HEURISTIC_ONLY` (ML training remains blocked)

- **Existing services verified present:** `event_recorder.py`, `knowledge_model.py`, `progress_service.py`, `adaptive_practice.py`, `recommendation_engine.py`, `revision_planner.py`, `longitudinal_service.py`, `question_generation_service.py`, `duplicate_detection.py`.
- **Current interaction data:** `learning_events = 0`, `attempts = 0`, `topic_performances = 0`, `revision_plans = 0` across all 3 DBs.
- **Required learning-event contract:** `student_id`, `question_id`, `concept_id`, `exam_code`, `difficulty`, `timestamp`, `is_correct`, `response_time_ms`, `hint_used`, `attempt_number`, `score_delta`, `question_version`, `difficulty_method`.
- **Strict statistical separation:** keep *exam-pattern frequency*, *student knowledge mastery*, *question difficulty*, *forgetting probability*, and *revision urgency* as distinct metrics. Never present heuristic scores as calibrated ML predictions.
