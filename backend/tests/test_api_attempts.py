def test_assessment_and_student_attempt_flow(client, seed_data, db_session, auth_headers_for, teacher_auth_headers, student_auth_headers):
    import uuid
    from backend.app.models import User, UserRole

    teacher = seed_data["teacher_profile"]
    student = seed_data["student_profile"]
    topic = seed_data["topic"]

    admin_user = User(
        id=str(uuid.uuid4()),
        name="Admin Test",
        email="admin.attempts@edunavika.org",
        hashed_password="hashed_pw_test",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(admin_user)
    db_session.commit()
    admin_headers = auth_headers_for(db_session, admin_user)

    # 1. Create a question (Admin-only per Phase 1.1S)
    mcq_res = client.post("/api/v1/mcqs", json={
        "topic_id": topic.id,
        "question_text": "What is formed when hydrogen burns in oxygen?",
        "option_a": "Water",
        "option_b": "Hydrogen peroxide",
        "option_c": "Ozone",
        "option_d": "Hydroxide",
        "correct_option": "A",
        "difficulty": "EASY",
        "status": "APPROVED",
    }, headers=admin_headers)
    assert mcq_res.status_code == 201
    q_id = mcq_res.json()["id"]

    # 2. Teacher creates assessment
    assessment_res = client.post("/api/v1/assessments", json={
        "teacher_id": teacher.id,
        "title": "Topic 1 Chemical Reactions Quiz",
        "topic_id": topic.id,
        "questions": [
            {"question_id": q_id, "question_order": 1, "points": 5.0}
        ]
    }, headers=teacher_auth_headers)
    assert assessment_res.status_code == 201
    assessment_id = assessment_res.json()["id"]

    # 3. Publish assessment
    pub_res = client.post(f"/api/v1/assessments/{assessment_id}/publish", headers=teacher_auth_headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "PUBLISHED"

    # 4. Student starts attempt
    att_res = client.post("/api/v1/attempts", json={
        "student_id": student.id,
        "assessment_id": assessment_id,
    }, headers=student_auth_headers)
    assert att_res.status_code == 201
    attempt_id = att_res.json()["id"]
    assert att_res.json()["status"] == "STARTED"

    # 5. Student submits answer (correct option A)
    ans_res = client.post(f"/api/v1/attempts/{attempt_id}/answers", json={
        "question_id": q_id,
        "selected_option": "A",
        "response_time_ms": 15400,
        "hint_used": False,
    }, headers=student_auth_headers)
    assert ans_res.status_code == 201
    assert ans_res.json()["is_correct"] is True
    assert ans_res.json()["response_time_ms"] == 15400

    # 6. Finalize attempt
    submit_res = client.post(f"/api/v1/attempts/{attempt_id}/submit", headers=student_auth_headers)
    assert submit_res.status_code == 200
    submit_data = submit_res.json()
    assert submit_data["status"] == "SUBMITTED"
    assert submit_data["total_score"] == 5.0
    assert submit_data["percentage"] == 100.0
    assert submit_data["submitted_at"] is not None


def test_formative_practice_telemetry_flow(client, seed_data, db_session, student_auth_headers):
    from backend.app.models.assessment_models import MCQQuestion
    from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus

    student = seed_data["student_profile"]
    topic = seed_data["topic"]
    for qid in ("mcq-real-numbers-1", "mcq-real-numbers-2"):
        if not db_session.query(MCQQuestion).filter(MCQQuestion.id == qid).first():
            db_session.add(MCQQuestion(
                id=qid,
                topic_id=topic.id,
                question_text=f"Sample Physics formative question {qid}",
                option_a="Opt A",
                option_b="Opt B",
                option_c="Opt C",
                option_d="Opt D",
                correct_option=OptionKey.B,
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.APPROVED,
            ))
    db_session.commit()

    # Practice question telemetry without assessment_id (as sent from frontend QuizRunner)
    payload = {
        "student_id": student.id,
        "mcq_id": "mcq-real-numbers-1",
        "topic_id": topic.id,
        "selected_option": "A",
        "is_correct": False,
        "score": 0,
        "response_time_ms": 1600,
        "hint_requested": False,
    }

    res = client.post("/api/v1/attempts", json=payload, headers=student_auth_headers)
    assert res.status_code == 201
    data = res.json()
    assert data["student_id"] == student.id
    assert data["selected_option"] == "A"
    assert data["is_correct"] is False
    assert data["score"] == 0.0
    assert data["status"] == "SUBMITTED"
    assert data["id"] is not None

    # Verify auto-provisioning when user_id is passed instead of student_profile_id
    user = seed_data["student_user"]
    payload_with_user_id = {
        "student_id": user.id,
        "mcq_id": "mcq-real-numbers-2",
        "topic_id": topic.id,
        "selected_option": "B",
        "is_correct": True,
        "score": 100,
        "response_time_ms": 2100,
        "hint_requested": False,
    }
    res2 = client.post("/api/v1/attempts", json=payload_with_user_id, headers=student_auth_headers)
    assert res2.status_code == 201
    data2 = res2.json()
    assert data2["is_correct"] is True
    assert data2["score"] == 100.0

