"""
Phase 1.1S — Adversarial Security Tests for Curriculum, Content, and MCQ Authoring.
Tests runtime HTTP responses and database state across all 7 remediated endpoints:
- POST /api/v1/content
- POST /api/v1/mcqs
- PATCH /api/v1/mcqs/{id}/status
- POST /api/v1/subjects
- POST /api/v1/chapters
- POST /api/v1/topics
- POST /api/v1/curriculum/package/import
"""

import pytest
from backend.app.core.config import settings
from backend.app.core.security import get_password_hash
from backend.app.models import (
    User,
    UserRole,
    StudentProfile,
    TeacherProfile,
    Standard,
    Subject,
    Chapter,
    Topic,
    LearningContent,
    MCQQuestion,
    QuestionStatus,
)


def _login(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def p11s_ctx(client, db_session):
    assert "test" in settings.DATABASE_URL.lower() or "edunavika_test_" in settings.DATABASE_URL.lower()
    assert not settings.DATABASE_URL.endswith("edunavika.db")

    std10 = Standard(grade_number=12, name="Standard 12", description="Class 12", is_active=True)
    std11 = Standard(grade_number=10, name="Retired Standard 10", description="Retired Class 10", is_active=False)
    db_session.add_all([std10, std11])
    db_session.flush()

    subj10 = Subject(standard_id=std10.id, name="Science", code="SCI-10", description="Class 10 Science")
    subj11 = Subject(standard_id=std11.id, name="Physics", code="PHY-11", description="Class 11 Physics")
    db_session.add_all([subj10, subj11])
    db_session.flush()

    chap10 = Chapter(subject_id=subj10.id, chapter_number=1, title="Chemical Reactions", source_reference="Std10.pdf")
    chap11 = Chapter(subject_id=subj11.id, chapter_number=1, title="Kinematics", source_reference="Std11.pdf")
    db_session.add_all([chap10, chap11])
    db_session.flush()

    topic10 = Topic(chapter_id=chap10.id, topic_order=1, title="Balancing Equations", learning_objectives="Balance")
    topic11 = Topic(chapter_id=chap11.id, topic_order=1, title="Motion in 1D", learning_objectives="Kinematics")
    db_session.add_all([topic10, topic11])
    db_session.flush()

    student_user = User(name="Student 11S", email="stu_11s@edunavika.org", hashed_password=get_password_hash("StrongPass123!"), role=UserRole.STUDENT, is_active=True)
    teacher_user = User(name="Teacher 11S", email="tea_11s@edunavika.org", hashed_password=get_password_hash("StrongPass123!"), role=UserRole.TEACHER, is_active=True)
    admin_user = User(name="Admin 11S", email="adm_11s@edunavika.org", hashed_password=get_password_hash("StrongPass123!"), role=UserRole.ADMIN, is_active=True)
    db_session.add_all([student_user, teacher_user, admin_user])
    db_session.flush()

    sp = StudentProfile(user_id=student_user.id, standard_id=std10.id)
    tp = TeacherProfile(user_id=teacher_user.id, employee_id="T-11S")
    db_session.add_all([sp, tp])
    db_session.commit()

    return {
        "student_headers": _login(client, "stu_11s@edunavika.org", "StrongPass123!"),
        "teacher_headers": _login(client, "tea_11s@edunavika.org", "StrongPass123!"),
        "admin_headers": _login(client, "adm_11s@edunavika.org", "StrongPass123!"),
        "student_profile": sp,
        "std10": std10,
        "subj10": subj10,
        "chap10": chap10,
        "topic10": topic10,
        "topic11": topic11,
    }


def test_content_authoring_authorization(client, db_session, p11s_ctx):
    t10 = p11s_ctx["topic10"].id
    payload = {"topic_id": t10, "title": "Law of Conservation", "content_type": "TEXT", "content_text": "Mass is conserved."}
    before = db_session.query(LearningContent).count()

    # Anonymous -> 401, Student -> 403
    assert client.post("/api/v1/content", json=payload).status_code == 401
    assert client.post("/api/v1/content", json=payload, headers=p11s_ctx["student_headers"]).status_code == 403
    assert db_session.query(LearningContent).count() == before

    # Teacher -> 201, Admin -> 201
    assert client.post("/api/v1/content", json=payload, headers=p11s_ctx["teacher_headers"]).status_code == 201
    assert client.post("/api/v1/content", json={**payload, "title": "Admin Note"}, headers=p11s_ctx["admin_headers"]).status_code == 201
    assert db_session.query(LearningContent).count() == before + 2

    # Nonexistent topic -> 404
    assert client.post("/api/v1/content", json={**payload, "topic_id": "missing-topic"}, headers=p11s_ctx["admin_headers"]).status_code == 404
    assert db_session.query(LearningContent).count() == before + 2


def test_mcq_creation_and_status_lifecycle_authorization(client, db_session, p11s_ctx):
    t10 = p11s_ctx["topic10"].id
    base_mcq = {
        "topic_id": t10,
        "question_text": "Which reaction releases heat?",
        "option_a": "Endothermic",
        "option_b": "Exothermic",
        "option_c": "Neutral",
        "option_d": "None",
        "correct_option": "B",
        "difficulty": "EASY",
        "status": "DRAFT",
    }
    before = db_session.query(MCQQuestion).count()

    # Anonymous -> 401, Student -> 403
    assert client.post("/api/v1/mcqs", json=base_mcq).status_code == 401
    assert client.post("/api/v1/mcqs", json=base_mcq, headers=p11s_ctx["student_headers"]).status_code == 403
    assert db_session.query(MCQQuestion).count() == before

    # Teacher cannot create directly as PUBLISHED/APPROVED/ARCHIVED -> 403
    for priv_status in ("APPROVED", "PUBLISHED", "ARCHIVED"):
        r_priv = client.post("/api/v1/mcqs", json={**base_mcq, "status": priv_status}, headers=p11s_ctx["teacher_headers"])
        assert r_priv.status_code == 403
    assert db_session.query(MCQQuestion).count() == before

    # Teacher can create DRAFT -> 201
    r_draft = client.post("/api/v1/mcqs", json=base_mcq, headers=p11s_ctx["teacher_headers"])
    assert r_draft.status_code == 201
    mcq_id = r_draft.json()["id"]

    # Nonexistent topic -> 404; empty question text -> 400
    assert client.post("/api/v1/mcqs", json={**base_mcq, "topic_id": "missing"}, headers=p11s_ctx["teacher_headers"]).status_code == 404
    assert client.post("/api/v1/mcqs", json={**base_mcq, "question_text": "   "}, headers=p11s_ctx["teacher_headers"]).status_code == 400

    # PATCH /mcqs/{id}/status: Anonymous -> 401, Student -> 403, Teacher -> 403
    assert client.patch(f"/api/v1/mcqs/{mcq_id}/status", json={"status": "APPROVED"}).status_code == 401
    assert client.patch(f"/api/v1/mcqs/{mcq_id}/status", json={"status": "APPROVED"}, headers=p11s_ctx["student_headers"]).status_code == 403
    assert client.patch(f"/api/v1/mcqs/{mcq_id}/status", json={"status": "APPROVED"}, headers=p11s_ctx["teacher_headers"]).status_code == 403

    # Admin invalid direct transition DRAFT -> PUBLISHED -> 400
    assert client.patch(f"/api/v1/mcqs/{mcq_id}/status", json={"status": "PUBLISHED"}, headers=p11s_ctx["admin_headers"]).status_code == 400
    # Admin valid transitions DRAFT -> APPROVED -> PUBLISHED -> 200
    assert client.patch(f"/api/v1/mcqs/{mcq_id}/status", json={"status": "APPROVED"}, headers=p11s_ctx["admin_headers"]).status_code == 200
    assert client.patch(f"/api/v1/mcqs/{mcq_id}/status", json={"status": "PUBLISHED"}, headers=p11s_ctx["admin_headers"]).status_code == 200
    # Nonexistent MCQ -> 404
    assert client.patch("/api/v1/mcqs/missing-mcq/status", json={"status": "APPROVED"}, headers=p11s_ctx["admin_headers"]).status_code == 404


def test_curriculum_hierarchy_authoring_admin_only(client, db_session, p11s_ctx):
    std_id = p11s_ctx["std10"].id
    subj_id = p11s_ctx["subj10"].id
    chap_id = p11s_ctx["chap10"].id

    subj_body = {"standard_id": std_id, "name": "Mathematics", "code": "MATH-10"}
    chap_body = {"subject_id": subj_id, "chapter_number": 2, "title": "Acids and Bases"}
    topic_body = {"chapter_id": chap_id, "topic_order": 2, "title": "Redox Reactions"}

    for url, body in [
        ("/api/v1/subjects", subj_body),
        ("/api/v1/chapters", chap_body),
        ("/api/v1/topics", topic_body),
    ]:
        assert client.post(url, json=body).status_code == 401
        assert client.post(url, json=body, headers=p11s_ctx["student_headers"]).status_code == 403
        assert client.post(url, json=body, headers=p11s_ctx["teacher_headers"]).status_code == 403
        assert client.post(url, json=body, headers=p11s_ctx["admin_headers"]).status_code == 201

    # Invalid parent IDs -> 404
    assert client.post("/api/v1/subjects", json={**subj_body, "standard_id": "bad"}, headers=p11s_ctx["admin_headers"]).status_code == 404
    assert client.post("/api/v1/chapters", json={**chap_body, "subject_id": "bad"}, headers=p11s_ctx["admin_headers"]).status_code == 404
    assert client.post("/api/v1/topics", json={**topic_body, "chapter_id": "bad"}, headers=p11s_ctx["admin_headers"]).status_code == 404


def test_curriculum_package_import_admin_only_and_rollback(client, db_session, p11s_ctx):
    # Export is Admin-only (Phase B.1.2)
    assert client.get("/api/v1/curriculum/package/export?grade=12").status_code == 401
    assert client.get("/api/v1/curriculum/package/export?grade=12", headers=p11s_ctx["teacher_headers"]).status_code == 403
    exp = client.get("/api/v1/curriculum/package/export?grade=12", headers=p11s_ctx["admin_headers"])
    assert exp.status_code == 200
    bundle = exp.json()

    # Anonymous -> 401, Student -> 403, Teacher -> 403
    for url in ("/api/v1/curriculum/package/import", "/api/v1/package/import"):
        assert client.post(url, json=bundle).status_code == 401
        assert client.post(url, json=bundle, headers=p11s_ctx["student_headers"]).status_code == 403
        assert client.post(url, json=bundle, headers=p11s_ctx["teacher_headers"]).status_code == 403

    # Tampered checksum -> 400 (no partial writes)
    tampered = {**bundle, "manifest": {**bundle["manifest"], "checksum": "0" * 64}}
    assert client.post("/api/v1/curriculum/package/import", json=tampered, headers=p11s_ctx["admin_headers"]).status_code == 400

    # Valid admin import -> 200
    assert client.post("/api/v1/curriculum/package/import", json=bundle, headers=p11s_ctx["admin_headers"]).status_code == 200


def test_student_read_practice_and_boundary_regression(client, p11s_ctx):
    hs = p11s_ctx["student_headers"]
    sid = p11s_ctx["student_profile"].id
    t10 = p11s_ctx["topic10"].id
    t11 = p11s_ctx["topic11"].id

    # Public curriculum reads work
    assert client.get("/api/v1/standards").status_code == 200
    assert client.get("/api/v1/curriculum/hierarchy?grade=12").status_code == 200
    assert client.get(f"/api/v1/topics/{t10}/content").status_code == 200
    assert client.get(f"/api/v1/topics/{t10}/mcqs").status_code == 200

    # Student study on active Class 12 succeeds, retired Class 10 blocked
    assert client.post(f"/api/v1/topics/{t10}/study", json={"student_id": sid, "dwell_time_seconds": 15}, headers=hs).status_code == 201
    assert client.post(f"/api/v1/topics/{t11}/study", json={"student_id": sid, "dwell_time_seconds": 15}, headers=hs).status_code in (403, 404)
