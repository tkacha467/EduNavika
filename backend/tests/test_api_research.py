from datetime import date, datetime, timedelta, timezone
import uuid

from backend.app.models.institutional_models import (
    AcademicYear,
    ClassSection,
    Institution,
    InstitutionMembership,
    StudentEnrollment,
    TeacherAssignment,
)


def test_research_endpoints_and_evidence_contracts(client, db_session, seed_data, student_auth_headers, teacher_auth_headers):
    teacher_user = seed_data["teacher_user"]
    teacher = seed_data["teacher_profile"]
    student = seed_data["student_profile"]
    standard = seed_data["standard"]
    subject = seed_data["subject"]
    topic = seed_data["topic"]

    # 1. Post LearningEvent directly
    ev_res = client.post("/api/v1/learning-events", json={
        "student_id": student.id,
        "topic_id": topic.id,
        "event_type": "PRACTICE",
        "score": 8.0,
        "correctness": True,
        "response_time_ms": 14200,
        "hint_used": False,
        "attempt_number": 1,
        "event_metadata": {"source": "self_practice_mode"}
    }, headers=student_auth_headers)
    assert ev_res.status_code == 201
    assert ev_res.json()["event_type"] == "PRACTICE"

    # 2. Query longitudinal learning events with pagination
    query_res = client.get(
        f"/api/v1/students/{student.id}/learning-events?topic_id={topic.id}&page=1&page_size=10",
        headers=student_auth_headers,
    )
    assert query_res.status_code == 200
    paged = query_res.json()
    assert paged["metadata"]["total_count"] >= 1
    assert len(paged["items"]) >= 1

    # 3. Query Topic Performance evidence
    perf_res = client.get(f"/api/v1/students/{student.id}/topics/{topic.id}/performance", headers=student_auth_headers)
    assert perf_res.status_code == 200
    perf_data = perf_res.json()
    assert perf_data["student_id"] == student.id
    assert perf_data["topic_id"] == topic.id
    assert perf_data["practice_count"] >= 1

    # 4. Create and retrieve Revision Plan
    rev_time = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    rev_create = client.post("/api/v1/revision-plans", json={
        "student_id": student.id,
        "topic_id": topic.id,
        "recommended_revision_at": rev_time,
        "priority": "HIGH",
        "reason": "Scheduled spaced repetition review",
    }, headers=student_auth_headers)
    assert rev_create.status_code == 201

    rev_list = client.get(f"/api/v1/students/{student.id}/revision-plan", headers=student_auth_headers)
    assert rev_list.status_code == 200
    assert len(rev_list.json()) >= 1

    # 5. Create and retrieve empirical Forgetting Signal
    signal_res = client.post("/api/v1/forgetting-signals", json={
        "student_id": student.id,
        "topic_id": topic.id,
        "evidence_type": "ACCURACY_DROP_AFTER_INTERVAL",
        "prior_performance_ref": {"accuracy": 100.0, "sample_size": 5},
        "later_performance_ref": {"accuracy": 20.0, "sample_size": 5},
        "status": "UNRESOLVED",
        "confidence_metadata": {"elapsed_days": 14, "attempt_gap": 10}
    }, headers=student_auth_headers)
    assert signal_res.status_code == 201
    assert signal_res.json()["evidence_type"] == "ACCURACY_DROP_AFTER_INTERVAL"

    signals_list = client.get(f"/api/v1/students/{student.id}/forgetting-signals", headers=student_auth_headers)
    assert signals_list.status_code == 200
    assert len(signals_list.json()) >= 1

    # 6. Unassigned teacher is explicitly rejected (Sprint 7B tenant/cohort guard)
    unassigned_act = client.post("/api/v1/teacher-actions", json={
        "teacher_id": teacher.id,
        "student_id": student.id,
        "topic_id": topic.id,
        "action_type": "RECOMMEND_REVISION",
        "note": "Should be rejected without institutional assignment",
    }, headers=teacher_auth_headers)
    assert unassigned_act.status_code == 403

    # Establish legitimate institutional membership, assignment, and active student enrollment
    inst = Institution(code=f"RES-{uuid.uuid4().hex[:5]}", name="Research Test Academy", board="NCERT", is_active=True)
    db_session.add(inst)
    db_session.flush()
    ay = AcademicYear(
        institution_id=inst.id,
        label="2026-27",
        starts_on=date(2026, 1, 1),
        ends_on=date(2027, 12, 31),
        is_current=True,
        is_active=True,
    )
    db_session.add(ay)
    db_session.flush()
    sec = ClassSection(
        institution_id=inst.id,
        academic_year_id=ay.id,
        standard_id=standard.id,
        name="10-A",
        is_active=True,
    )
    db_session.add(sec)
    db_session.flush()
    db_session.add_all([
        InstitutionMembership(institution_id=inst.id, user_id=teacher_user.id, institutional_role="TEACHER", is_active=True),
        TeacherAssignment(institution_id=inst.id, teacher_id=teacher.id, section_id=sec.id, subject_id=subject.id, assignment_role="PRIMARY", is_active=True),
        StudentEnrollment(institution_id=inst.id, academic_year_id=ay.id, section_id=sec.id, student_id=student.id, roll_number="01", status="ACTIVE"),
    ])
    db_session.commit()

    # Create and retrieve Teacher Action with legitimate cohort authorization
    act_res = client.post("/api/v1/teacher-actions", json={
        "teacher_id": teacher.id,
        "student_id": student.id,
        "topic_id": topic.id,
        "action_type": "RECOMMEND_REVISION",
        "note": "Advised student to review balancing equations",
    }, headers=teacher_auth_headers)
    assert act_res.status_code == 201
    assert act_res.json()["action_type"] == "RECOMMEND_REVISION"

    teacher_acts = client.get(f"/api/v1/teachers/{teacher.id}/actions", headers=teacher_auth_headers)
    assert teacher_acts.status_code == 200
    assert len(teacher_acts.json()) >= 1
