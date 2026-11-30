def test_mcq_lifecycle_and_duplicate_prevention(client, db_session, seed_data):
    from backend.app.models import User, UserRole
    from backend.app.core.security import get_password_hash, create_access_token
    from backend.app.services.authentication_service import AuthenticationService

    topic = seed_data["topic"]
    teacher_user = seed_data["teacher_user"]
    admin = User(
        name="MCQ Admin",
        email="mcq_admin@edunavika.test",
        hashed_password=get_password_hash("AdminPass1234!"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(admin)
    db_session.flush()
    auth_svc = AuthenticationService(db_session)
    t_sess, _, _ = auth_svc.create_session(teacher_user.id)
    a_sess, _, _ = auth_svc.create_session(admin.id)
    db_session.commit()
    teacher_headers = {"Authorization": f"Bearer {create_access_token(teacher_user.id, session_id=t_sess.id, token_version=teacher_user.token_version)}"}
    admin_headers = {"Authorization": f"Bearer {create_access_token(admin.id, session_id=a_sess.id, token_version=admin.token_version)}"}

    mcq_payload = {
        "topic_id": topic.id,
        "question_text": "What type of reaction is 2Mg + O2 -> 2MgO?",
        "option_a": "Combination Reaction",
        "option_b": "Decomposition Reaction",
        "option_c": "Displacement Reaction",
        "option_d": "Double Displacement Reaction",
        "correct_option": "A",
        "explanation": "Two reactants combine to form a single product magnesium oxide.",
        "difficulty": "EASY",
        "generation_model": "test-generator-v1",
        "generation_version": "1.0.0",
        "status": "DRAFT",
    }

    # 0. Unauthenticated MCQ creation rejected
    assert client.post("/api/v1/mcqs", json=mcq_payload).status_code == 401

    # 1. Create MCQ as Teacher
    res = client.post("/api/v1/mcqs", json=mcq_payload, headers=teacher_headers)
    assert res.status_code == 201
    data = res.json()
    q_id = data["id"]
    assert data["question_text"] == mcq_payload["question_text"]
    assert data["status"] == "DRAFT"

    # 2. Check exact duplicate detection rejection (409 Conflict)
    dup_payload = dict(mcq_payload)
    dup_payload["question_text"] = "  what type of reaction is 2mg + o2 -> 2mgo?  "
    res_dup = client.post("/api/v1/mcqs", json=dup_payload, headers=teacher_headers)
    assert res_dup.status_code == 409
    assert res_dup.json()["success"] is False
    assert "duplicate" in res_dup.json()["error"]["message"].lower()

    # 3. Retrieve by ID
    res_get = client.get(f"/api/v1/mcqs/{q_id}")
    assert res_get.status_code == 200
    assert res_get.json()["id"] == q_id

    # 4. List topic MCQs
    res_list = client.get(f"/api/v1/topics/{topic.id}/mcqs")
    assert res_list.status_code == 200
    assert len(res_list.json()) == 1

    # 5. Patch status to APPROVED (Admin-only)
    assert client.patch(f"/api/v1/mcqs/{q_id}/status", json={"status": "APPROVED"}, headers=teacher_headers).status_code == 403
    res_patch = client.patch(f"/api/v1/mcqs/{q_id}/status", json={"status": "APPROVED"}, headers=admin_headers)
    assert res_patch.status_code == 200
    assert res_patch.json()["status"] == "APPROVED"
