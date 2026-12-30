"""
KI-08 Authenticated Revision API, Greedy Efficiency, Latency & Isolation Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time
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
from backend.app.models.adaptive_models import LearningEvent, TopicPerformance
from backend.app.models.core_models import StudentProfile, User, UserRole
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.authentication_service import AuthenticationService


NOW = datetime(2026, 3, 1, 9, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def api_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    u1 = User(
        id="usr_s1",
        email="s1@ki08.test",
        hashed_password=get_password_hash("Pass123!"),
        name="Student One",
        role=UserRole.STUDENT,
        is_active=True,
    )
    u2 = User(
        id="usr_s2",
        email="s2@ki08.test",
        hashed_password=get_password_hash("Pass123!"),
        name="Student Two",
        role=UserRole.STUDENT,
        is_active=True,
    )
    std = Standard(id="std_11", name="Standard 11", grade_number=11)
    subj = Subject(id="subj_phy", standard_id="std_11", name="Physics", code="PHY11")
    chap = Chapter(id="chap_1", subject_id="subj_phy", chapter_number=1, title="Mechanics")
    t1 = Topic(id="top_1", chapter_id="chap_1", topic_order=1, title="Kinematics", is_active=True)
    t2 = Topic(id="top_2", chapter_id="chap_1", topic_order=2, title="Vectors", is_active=True)
    t3 = Topic(id="top_3", chapter_id="chap_1", topic_order=3, title="Projectile", is_active=True)

    s1 = StudentProfile(id="stu_1", user_id="usr_s1", standard_id="std_11")
    s2 = StudentProfile(id="stu_2", user_id="usr_s2", standard_id="std_11")
    db.add_all([u1, u2, std, subj, chap, t1, t2, t3, s1, s2])

    # Seed mixed-duration topics for s1:
    # top_1: 20% -> URGENT (25 min)
    # top_2: 25% -> URGENT (25 min)
    # top_3: 60% -> MEDIUM (15 min)
    for tid, acc, mast in [
        ("top_1", 20.0, MasteryLevel.NOVICE),
        ("top_2", 25.0, MasteryLevel.NOVICE),
        ("top_3", 60.0, MasteryLevel.DEVELOPING),
    ]:
        ts = NOW - timedelta(days=5)
        correct_n = 1 if acc < 30 else 3
        db.add(
            TopicPerformance(
                student_id="stu_1",
                topic_id=tid,
                total_attempts=5,
                correct_attempts=correct_n,
                accuracy=acc,
                mastery_state=mast,
                last_activity_at=ts,
            )
        )
        for i in range(5):
            db.add(
                LearningEvent(
                    id=str(uuid.uuid4()),
                    student_id="stu_1",
                    topic_id=tid,
                    event_type=EventType.PRACTICE,
                    timestamp=ts - timedelta(minutes=i * 5),
                    correctness=(i < correct_n),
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
    sess1, _, _ = AuthenticationService(db).create_session(u1.id)
    sess2, _, _ = AuthenticationService(db).create_session(u2.id)
    db.commit()
    tok1 = create_access_token(u1.id, session_id=sess1.id, token_version=u1.token_version)
    tok2 = create_access_token(u2.id, session_id=sess2.id, token_version=u2.token_version)
    try:
        yield client, {"Authorization": f"Bearer {tok1}"}, {"Authorization": f"Bearer {tok2}"}
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_revision_api_capacity_efficiency_and_validation(api_client):
    client, h1, h2 = api_client

    # Mixed-duration efficiency: 45m budget fits top_1 (25m) + skips top_2 (25m) + fits top_3 (15m) = 40m!
    t0 = time.perf_counter()
    resp = client.get("/api/v1/adaptive/revision-plan/stu_1?daily_budget_minutes=45&horizon_days=1", headers=h1)
    latency_ms = (time.perf_counter() - t0) * 1000.0
    assert resp.status_code == 200
    data = resp.json()
    assert data["daily_budget_minutes"] == 45
    assert data["allocated_study_minutes"] == 40
    assert data["unallocated_study_minutes"] == 5
    assert data["deferred_count"] == 1
    assert data["plan_provenance"] == "HEURISTIC_ONLY"
    assert latency_ms < 2000.0

    by_id = {r["topic_id"]: r for r in data["revisions"]}
    assert by_id["top_1"]["scheduling_status"] == "SCHEDULED"
    assert by_id["top_2"]["scheduling_status"] == "DEFERRED"
    assert by_id["top_3"]["scheduling_status"] == "SCHEDULED"

    # Invalid negative / excessive budgets -> 422
    assert client.get("/api/v1/adaptive/revision-plan/stu_1?daily_budget_minutes=-5", headers=h1).status_code == 422
    assert client.get("/api/v1/adaptive/revision-plan/stu_1?daily_budget_minutes=1000", headers=h1).status_code == 422

    # Cross-student access -> 403
    assert client.get("/api/v1/adaptive/revision-plan/stu_1?daily_budget_minutes=45", headers=h2).status_code == 403


def test_revision_status_idempotency_and_learning_profile_forecast_gate(api_client):
    client, h1, _ = api_client
    assert client.get("/api/v1/adaptive/revision-plan/stu_1?daily_budget_minutes=45", headers=h1).status_code == 200

    # Idempotent completion
    r1 = client.post("/api/v1/adaptive/revision-plan/stu_1/status", json={"topic_id": "top_1", "completed": True}, headers=h1)
    r2 = client.post("/api/v1/adaptive/revision-plan/stu_1/status", json={"topic_id": "top_1", "completed": True}, headers=h1)
    assert r1.status_code == 200 and r1.json()["completion_state"] == "COMPLETED"
    assert r2.status_code == 200 and r2.json()["completion_state"] == "COMPLETED"

    # Learning profile keeps research forecast NOT_READY
    lp = client.get("/api/v1/students/me/learning-profile", headers=h1)
    assert lp.status_code == 200
    assert lp.json()["forgetting_forecast_global"]["status"] == "NOT_READY"
    assert lp.json()["forgetting_forecast_global"]["probability"] is None
