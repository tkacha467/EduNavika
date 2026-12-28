"""Phase E.3 Batch 1 Tests: Longitudinal Assessment APIs, Auth, Ownership & State Contracts."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.api.v1.endpoints.longitudinal import get_longitudinal_service
from backend.app.domain.enums import EventType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.main import app
from backend.app.models import (
    Chapter,
    LearningEvent,
    MCQQuestion,
    Standard,
    StudentProfile,
    Subject,
    Topic,
    User,
)
from backend.app.services.longitudinal_service import LongitudinalAssessmentService


def _seed_api_fixtures(db):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Class 10", is_active=False)
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Class 11", is_active=True)
    db.add_all([std10, std11])
    db.flush()

    subj10 = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI10", is_active=False)
    subj11 = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db.add_all([subj10, subj11])
    db.flush()

    chap10 = Chapter(id=str(uuid.uuid4()), subject_id=subj10.id, chapter_number=1, title="Acids and Bases")
    chap11 = Chapter(id=str(uuid.uuid4()), subject_id=subj11.id, chapter_number=1, title="Laws of Motion")
    db.add_all([chap10, chap11])
    db.flush()

    topic10 = Topic(id=str(uuid.uuid4()), chapter_id=chap10.id, topic_order=1, title="pH Scale")
    topic11 = Topic(id=str(uuid.uuid4()), chapter_id=chap11.id, topic_order=1, title="Newton Second Law")
    db.add_all([topic10, topic11])
    db.flush()

    u1 = User(
        id=str(uuid.uuid4()),
        name="API Student 1",
        email="api_s1@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    u2 = User(
        id=str(uuid.uuid4()),
        name="API Student 2",
        email="api_s2@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add_all([u1, u2])
    db.flush()

    s1 = StudentProfile(id=str(uuid.uuid4()), user_id=u1.id, standard_id=std11.id, preferred_language="en")
    s2 = StudentProfile(id=str(uuid.uuid4()), user_id=u2.id, standard_id=std11.id, preferred_language="en")
    db.add_all([s1, s2])
    db.flush()

    mcqs = []
    for idx in range(10):
        q = MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=topic11.id,
            question_text=f"API Synthetic Question {idx + 1}",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option=OptionKey.A,
            explanation="Explanation",
            difficulty=QuestionDifficulty.MEDIUM,
            status=QuestionStatus.PUBLISHED,
        )
        db.add(q)
        mcqs.append(q)
    db.commit()
    return {"u1": u1, "u2": u2, "s1": s1, "s2": s2, "topic10": topic10, "topic11": topic11, "mcqs": mcqs}


def test_longitudinal_api_auth_ownership_and_curriculum_guards(client, db_session, auth_headers_for):
    seeded = _seed_api_fixtures(db_session)
    h1 = auth_headers_for(db_session, seeded["u1"])
    h2 = auth_headers_for(db_session, seeded["u2"])

    # Anonymous rejected with 401
    assert client.post("/api/v1/longitudinal/cycles", json={"topic_id": seeded["topic10"].id}).status_code == 401
    assert client.get("/api/v1/longitudinal/schedule").status_code == 401

    # Active Grade 11 student cannot enroll in retired Grade 10 topic
    r_curr = client.post(
        "/api/v1/longitudinal/cycles",
        json={"topic_id": seeded["topic10"].id},
        headers=h1,
    )
    assert r_curr.status_code == 403

    # Valid cycle creation for s1 (active Grade 11)
    r_create = client.post(
        "/api/v1/longitudinal/cycles",
        json={"topic_id": seeded["topic11"].id},
        headers=h1,
    )
    assert r_create.status_code == 200
    cid = r_create.json()["cycle_id"]

    # Resume vs strict duplicate rejection
    r_resume = client.post(
        "/api/v1/longitudinal/cycles",
        json={"topic_id": seeded["topic11"].id, "resume_if_exists": True},
        headers=h1,
    )
    assert r_resume.status_code == 200 and r_resume.json()["cycle_id"] == cid

    r_dup = client.post(
        "/api/v1/longitudinal/cycles",
        json={"topic_id": seeded["topic11"].id, "resume_if_exists": False},
        headers=h1,
    )
    assert r_dup.status_code == 409

    # Cross-student ownership rejected across all endpoints
    assert client.get(f"/api/v1/longitudinal/cycles/{cid}", headers=h2).status_code == 403
    assert client.get(f"/api/v1/longitudinal/cycles/{cid}/readiness", headers=h2).status_code == 403
    assert client.post(f"/api/v1/longitudinal/cycles/{cid}/rounds/1/start", headers=h2).status_code == 403
    assert client.get(f"/api/v1/longitudinal/schedule?student_id={seeded['s1'].id}", headers=h2).status_code == 403
    assert client.get(f"/api/v1/longitudinal/cycles?student_id={seeded['s1'].id}", headers=h2).status_code == 403
    assert client.get(f"/api/v1/longitudinal/topics?student_id={seeded['s1'].id}", headers=h2).status_code == 403
    assert client.post(f"/api/v1/longitudinal/cycles/{cid}/withdraw", headers=h2).status_code == 403

    # List cycles & eligible topics for s1 (Class 11 topic excluded for Class 10 student)
    cycles_list = client.get("/api/v1/longitudinal/cycles", headers=h1)
    assert cycles_list.status_code == 200 and len(cycles_list.json()["cycles"]) == 1
    topics_list = client.get("/api/v1/longitudinal/topics", headers=h1)
    assert topics_list.status_code == 200
    t_ids = {t["topic_id"] for t in topics_list.json()["topics"]}
    assert seeded["topic11"].id in t_ids and seeded["topic10"].id not in t_ids


def test_longitudinal_api_full_workflow_idempotency_and_timing(client, db_session, auth_headers_for):
    seeded = _seed_api_fixtures(db_session)
    t0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    svc.create_protocol(
        db_session,
        version="v1-api-2items",
        name="API 2-item Protocol",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=2,
    )
    db_session.commit()

    app.dependency_overrides[get_longitudinal_service] = lambda: svc
    try:
        h1 = auth_headers_for(db_session, seeded["u1"])
        mcqs = seeded["mcqs"]

        c_resp = client.post(
            "/api/v1/longitudinal/cycles",
            json={"topic_id": seeded["topic11"].id, "protocol_version": "v1-api-2items"},
            headers=h1,
        )
        assert c_resp.status_code == 200
        cid = c_resp.json()["cycle_id"]
        assert "pseudonym_id" not in c_resp.json()

        # Invalid out-of-order start
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/3/start",
                json={"question_ids": [mcqs[0].id, mcqs[1].id]},
                headers=h1,
            ).status_code
            == 409
        )

        # Start R1 & verify no correct_option exposed
        r1_start = client.post(
            f"/api/v1/longitudinal/cycles/{cid}/rounds/1/start",
            json={"question_ids": [mcqs[0].id, mcqs[1].id]},
            headers=h1,
        )
        assert r1_start.status_code == 200
        items_1 = r1_start.json()["items"]
        assert len(items_1) == 2
        assert all("correct_option" not in item["content"] for item in items_1)

        # Duplicate start returns same items
        r1_start_dup = client.post(
            f"/api/v1/longitudinal/cycles/{cid}/rounds/1/start",
            json={"question_ids": [mcqs[8].id, mcqs[9].id]},
            headers=h1,
        )
        assert r1_start_dup.status_code == 200
        assert [i["question_id"] for i in r1_start_dup.json()["items"]] == [mcqs[0].id, mcqs[1].id]

        # Save & Submit R1 with idempotency_key
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/1/save",
                json={"question_id": mcqs[0].id, "selected_option": "A", "response_time_ms": 950},
                headers=h1,
            ).status_code
            == 200
        )
        r1_sub = client.post(
            f"/api/v1/longitudinal/cycles/{cid}/rounds/1/submit",
            json={
                "responses": [
                    {"question_id": mcqs[0].id, "selected_option": "A", "response_time_ms": 950},
                    {"question_id": mcqs[1].id, "selected_option": "B", "response_time_ms": 1200},
                ],
                "idempotency_key": "api-r1-sub",
            },
            headers=h1,
        )
        assert r1_sub.status_code == 200 and r1_sub.json()["normalized_score"] == 0.5

        # Idempotent retry succeeds; conflicting retry returns 409
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/1/submit",
                json={"responses": [], "idempotency_key": "api-r1-sub"},
                headers=h1,
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/1/submit",
                json={"responses": [], "idempotency_key": "api-r1-sub-diff"},
                headers=h1,
            ).status_code
            == 409
        )

        # R2 completion requires server LearningEvents
        assert client.post(f"/api/v1/longitudinal/cycles/{cid}/rounds/2/complete-practice", headers=h1).status_code == 409
        for k in range(2):
            db_session.add(
                LearningEvent(
                    id=str(uuid.uuid4()),
                    student_id=seeded["s1"].id,
                    topic_id=seeded["topic11"].id,
                    event_type=EventType.PRACTICE,
                    timestamp=t0 + timedelta(minutes=1, seconds=k),
                )
            )
        db_session.commit()
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/2/complete-practice",
                json={"active_practice_duration_seconds": 120},
                headers=h1,
            ).status_code
            == 200
        )

        # R3 start & submit
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/3/start",
                json={"question_ids": [mcqs[2].id, mcqs[3].id]},
                headers=h1,
            ).status_code
            == 200
        )
        r3_cutoff = t0 + timedelta(minutes=10)
        now_box[0] = r3_cutoff
        r3_sub = client.post(
            f"/api/v1/longitudinal/cycles/{cid}/rounds/3/submit",
            json={
                "responses": [
                    {"question_id": mcqs[2].id, "selected_option": "A"},
                    {"question_id": mcqs[3].id, "selected_option": "A"},
                ]
            },
            headers=h1,
        )
        assert r3_sub.status_code == 200 and r3_sub.json()["normalized_score"] == 1.0

        # Early R4 rejected; readiness reports next_round_number=4
        readiness = client.get(f"/api/v1/longitudinal/cycles/{cid}/readiness", headers=h1)
        assert readiness.status_code == 200
        assert readiness.json()["next_round_number"] == 4
        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/4/start",
                json={"question_ids": [mcqs[4].id, mcqs[5].id]},
                headers=h1,
            ).status_code
            == 409
        )

        # Schedule endpoint lists upcoming R4/R5
        sched = client.get("/api/v1/longitudinal/schedule", headers=h1)
        assert sched.status_code == 200
        assert len(sched.json()["upcoming_rounds"]) >= 1

        # Advance past R4 expiry (241h) -> R4 expires (CENSORED_MISSING), R5 still eligible at 432h
        now_box[0] = r3_cutoff + timedelta(hours=432)
        c_status = client.get(f"/api/v1/longitudinal/cycles/{cid}", headers=h1)
        assert c_status.status_code == 200
        r4_row = [r for r in c_status.json()["rounds"] if r["round_number"] == 4][0]
        assert r4_row["lifecycle_state"] == "EXPIRED"
        assert r4_row["observation_validity"] == "CENSORED_MISSING"

        assert (
            client.post(
                f"/api/v1/longitudinal/cycles/{cid}/rounds/5/start",
                json={"question_ids": [mcqs[6].id, mcqs[7].id]},
                headers=h1,
            ).status_code
            == 200
        )

        # Withdraw cycle
        w_resp = client.post(
            f"/api/v1/longitudinal/cycles/{cid}/withdraw",
            json={"reason": "Testing withdrawal"},
            headers=h1,
        )
        assert w_resp.status_code == 200 and w_resp.json()["lifecycle_state"] == "WITHDRAWN"
    finally:
        app.dependency_overrides.pop(get_longitudinal_service, None)
