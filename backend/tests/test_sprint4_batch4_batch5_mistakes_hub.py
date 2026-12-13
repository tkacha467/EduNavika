"""
Focused tests for Sprint 4 Batches 4 & 5 — Mistake Notebook & Deterministic Action Engine.
"""

from __future__ import annotations

from backend.tests.test_sprint1_batch2_batch5_exams import _auth_headers, _seed_exam_world


def test_mistake_notebook_classification_resolution_and_recommendations(client, db_session):
    w = _seed_exam_world(db_session)
    h1 = _auth_headers(db_session, w["u1"])
    h2 = _auth_headers(db_session, w["u2"])

    # 1. Student 1 starts exam and answers Q1 incorrectly (B instead of A)
    s1 = client.post(
        "/api/v1/exams/start",
        json={"exam_code": "NCERT_CHAPTER", "mode": "SINGLE_CHAPTER", "chapter_ids": [w["ch1"].id], "question_count": 1, "duration_minutes": 10},
        headers=h1,
    ).json()
    q1_id = s1["questions"][0]["question_id"]
    client.post(f"/api/v1/exams/{s1['session_id']}/save", json={"question_id": q1_id, "selected_options": ["B"], "status": "ANSWERED"}, headers=h1)
    client.post(f"/api/v1/exams/{s1['session_id']}/submit", headers=h1)

    nb1 = client.get("/api/v1/exams/mistake-notebook", headers=h1).json()
    assert nb1["summary"]["total_entries"] == 1
    assert nb1["entries"][0]["classification"] == "OBSERVED_INCORRECT"
    assert nb1["entries"][0]["resolved"] is False

    # Student 2 must NOT see Student 1's mistakes
    nb2 = client.get("/api/v1/exams/mistake-notebook", headers=h2).json()
    assert nb2["summary"]["total_entries"] == 0

    # Recommendations prioritize unresolved mistake
    rec = client.get("/api/v1/exams/recommended-actions", headers=h1).json()
    assert rec["primary_action"]["action_type"] == "REVIEW_MISTAKE"
    assert rec["primary_action"]["route"] == "student/mistakes"

    # 2. Repeat incorrect attempt on the SAME q1_id (question_count=4 forces repeat inclusion) -> REPEATED_INCORRECT
    s2 = client.post(
        "/api/v1/exams/start",
        json={"exam_code": "NCERT_CHAPTER", "mode": "SINGLE_CHAPTER", "chapter_ids": [w["ch1"].id], "question_count": 4, "duration_minutes": 10, "allow_repeat": True},
        headers=h1,
    ).json()
    client.post(f"/api/v1/exams/{s2['session_id']}/save", json={"question_id": q1_id, "selected_options": ["C"], "status": "ANSWERED"}, headers=h1)
    client.post(f"/api/v1/exams/{s2['session_id']}/submit", headers=h1)

    nb1_rep = client.get("/api/v1/exams/mistake-notebook", headers=h1).json()
    q1_rep = next(e for e in nb1_rep["entries"] if e["question_id"] == q1_id)
    assert q1_rep["classification"] == "REPEATED_INCORRECT"
    assert q1_rep["incorrect_count"] == 2
    assert q1_rep["resolved"] is False

    # 3. Subsequent correct attempt on q1_id -> resolved=True
    s3 = client.post(
        "/api/v1/exams/start",
        json={"exam_code": "NCERT_CHAPTER", "mode": "SINGLE_CHAPTER", "chapter_ids": [w["ch1"].id], "question_count": 4, "duration_minutes": 10, "allow_repeat": True},
        headers=h1,
    ).json()
    client.post(f"/api/v1/exams/{s3['session_id']}/save", json={"question_id": q1_id, "selected_options": ["A"], "status": "ANSWERED"}, headers=h1)
    client.post(f"/api/v1/exams/{s3['session_id']}/submit", headers=h1)

    nb1_res = client.get("/api/v1/exams/mistake-notebook", headers=h1).json()
    q1_res = next(e for e in nb1_res["entries"] if e["question_id"] == q1_id)
    assert q1_res["resolved"] is True
    assert nb1_res["summary"]["resolved_count"] >= 1
