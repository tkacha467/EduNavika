"""
KI-09 Revision Security, HTTP Persistence Semantics & Multi-Day Budget Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.core.security import create_access_token, get_password_hash
from backend.app.domain.enums import EventType, MasteryLevel
from backend.app.main import app
from backend.app.models.adaptive_models import LearningEvent, RevisionPlan, TopicPerformance
from backend.app.models.core_models import StudentProfile, TeacherProfile, User, UserRole
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.authentication_service import AuthenticationService


NOW = datetime(2026, 3, 1, 9, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def ki09_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    u_stu = User(
        id="usr_ki09_s",
        email="s@ki09.test",
        hashed_password=get_password_hash("Pass123!"),
        name="KI09 Student",
        role=UserRole.STUDENT,
        is_active=True,
    )
    u_tea = User(
        id="usr_ki09_t",
        email="t@ki09.test",
        hashed_password=get_password_hash("Pass123!"),
        name="KI09 Teacher",
        role=UserRole.TEACHER,
        is_active=True,
    )
    std = Standard(id="std_11", name="Standard 11", grade_number=11)
    subj = Subject(id="subj_phy", standard_id="std_11", name="Physics", code="PHY11")
    chap = Chapter(id="chap_1", subject_id="subj_phy", chapter_number=1, title="Mechanics")
    topics = [
        Topic(id=f"top_{i}", chapter_id="chap_1", topic_order=i, title=f"Topic {i}", is_active=True)
        for i in (1, 2, 3)
    ]
    stu = StudentProfile(id="stu_ki09", user_id="usr_ki09_s", standard_id="std_11")
    tea = TeacherProfile(id="tea_ki09", user_id="usr_ki09_t")
    db.add_all([u_stu, u_tea, std, subj, chap, *topics, stu, tea])

    for t in topics:
        ts = NOW - timedelta(days=5)
        db.add(
            TopicPerformance(
                student_id="stu_ki09",
                topic_id=t.id,
                total_attempts=5,
                correct_attempts=1,
                accuracy=20.0,
                mastery_state=MasteryLevel.NOVICE,
                last_activity_at=ts,
            )
        )
        for k in range(5):
            db.add(
                LearningEvent(
                    id=str(uuid.uuid4()),
                    student_id="stu_ki09",
                    topic_id=t.id,
                    event_type=EventType.PRACTICE,
                    timestamp=ts - timedelta(minutes=k),
                    correctness=(k == 0),
                )
            )
    db.commit()

    def _override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)

    s_sess, _, _ = AuthenticationService(db).create_session(u_stu.id)
    t_sess, _, _ = AuthenticationService(db).create_session(u_tea.id)
    db.commit()

    h_stu = {"Authorization": f"Bearer {create_access_token(u_stu.id, session_id=s_sess.id, token_version=u_stu.token_version)}"}
    h_tea = {"Authorization": f"Bearer {create_access_token(u_tea.id, session_id=t_sess.id, token_version=u_tea.token_version)}"}
    try:
        yield client, db, h_stu, h_tea
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_teacher_cannot_mutate_or_access_student_revision_endpoints(ki09_client):
    client, _, h_stu, h_tea = ki09_client
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09", headers=h_tea).status_code == 403
    assert (
        client.post(
            "/api/v1/adaptive/revision-plan/stu_ki09/status",
            json={"topic_id": "top_1", "completed": True},
            headers=h_tea,
        ).status_code
        == 403
    )
    # Unauthenticated -> 401
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09").status_code == 401
    # Student succeeds
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09", headers=h_stu).status_code == 200


def test_multiday_budget_allocation_boundaries_and_idempotency(ki09_client):
    client, db, h_stu, _ = ki09_client

    # Invalid horizon_days and daily_budget_minutes
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09?horizon_days=0", headers=h_stu).status_code == 422
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09?horizon_days=31", headers=h_stu).status_code == 422
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09?daily_budget_minutes=721", headers=h_stu).status_code == 422
    assert client.get("/api/v1/adaptive/revision-plan/stu_ki09?daily_budget_minutes=720", headers=h_stu).status_code == 200

    # Multi-day allocation: 3 URGENT 25-min topics, 25m/day across 3 days -> 1 per day, 0 deferred!
    r_multi = client.get(
        "/api/v1/adaptive/revision-plan/stu_ki09?daily_budget_minutes=25&horizon_days=3",
        headers=h_stu,
    )
    assert r_multi.status_code == 200
    data = r_multi.json()
    assert data["allocated_study_minutes"] == 75
    assert data["deferred_count"] == 0
    days = sorted({item["days_until_due"] for item in data["revisions"]})
    assert days == [0, 1, 2]

    # Repeated GETs with different budgets must NOT duplicate RevisionPlan rows
    client.get("/api/v1/adaptive/revision-plan/stu_ki09?daily_budget_minutes=0", headers=h_stu)
    client.get("/api/v1/adaptive/revision-plan/stu_ki09?daily_budget_minutes=60", headers=h_stu)
    assert db.query(RevisionPlan).filter(RevisionPlan.student_id == "stu_ki09").count() == 3

    # Nonexistent topic status update -> 404
    assert (
        client.post(
            "/api/v1/adaptive/revision-plan/stu_ki09/status",
            json={"topic_id": "nonexistent_topic", "completed": True},
            headers=h_stu,
        ).status_code
        == 404
    )
