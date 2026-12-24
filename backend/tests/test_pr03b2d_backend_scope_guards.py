"""PR-03B.2D Focused Verification: Backend Standard 10 Legacy-Access Guards.

Covers:
- Direct-ID requests for Standard 10 hierarchy return 404 across curriculum, content, and competitive APIs
- Equivalent Standard 11-12 requests continue to succeed (200)
- Unsupported (Std 10) or inactive topics cannot enter forgetting signals, learning events, or teacher interventions
- topic_resolver.resolve_topic() removes hardcoded Std 10 UUID fallbacks and fails safely (None)
- Historical Standard 10 records remain unchanged
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import EventType, UserRole
from backend.app.main import app
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.teacher_intervention_service import TeacherInterventionService
from backend.app.services.topic_resolver import resolve_topic


def _seed_scope_guard_fixture(db_session):
    s10 = Standard(grade_number=10, name="Standard 10", is_active=True)
    s11 = Standard(grade_number=11, name="Standard 11", is_active=True)
    db_session.add_all([s10, s11])
    db_session.flush()
    su10 = Subject(standard_id=s10.id, name="Science & Technology", code="SCI-10", is_active=True)
    su11 = Subject(standard_id=s11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add_all([su10, su11])
    db_session.flush()
    ch10 = Chapter(subject_id=su10.id, chapter_number=1, title="Legacy Reactions", is_active=True)
    ch11 = Chapter(subject_id=su11.id, chapter_number=6, title="Rotational Motion", is_active=True)
    db_session.add_all([ch10, ch11])
    db_session.flush()
    t10 = Topic(chapter_id=ch10.id, topic_order=1, title="Chemical Equations Legacy", is_active=True)
    t11 = Topic(chapter_id=ch11.id, topic_order=1, title="Torque and Angular Momentum", is_active=True)
    t11_inactive = Topic(chapter_id=ch11.id, topic_order=2, title="Inactive Topic", is_active=False)
    db_session.add_all([t10, t11, t11_inactive])
    db_session.flush()
    lc10 = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=t10.id,
        title="Historical Std 10 Passage",
        content_text="Preserved historical record.",
        source_document="std10.pdf",
        source_page=1,
    )
    db_session.add(lc10)
    u = User(
        id=str(uuid.uuid4()),
        email=f"pr03b2d_{uuid.uuid4().hex[:5]}@test.edu",
        name="Stu 11",
        hashed_password=get_password_hash("StrongPassword123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=s11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return s10, s11, su10, su11, ch10, ch11, t10, t11, t11_inactive, lc10, u, stu


def test_pr03b2d_direct_id_endpoints_block_std10_and_allow_std11(db_session):
    s10, s11, su10, su11, ch10, ch11, t10, t11, _t11_inact, lc10, u, stu = _seed_scope_guard_fixture(db_session)
    client = TestClient(app)

    # Direct-ID Standard 10 requests -> 404
    assert client.get(f"/api/v1/standards/{s10.id}/subjects").status_code == 404
    assert client.get(f"/api/v1/subjects/{su10.id}/chapters").status_code == 404
    assert client.get(f"/api/v1/chapters/{ch10.id}/topics").status_code == 404
    assert client.get(f"/api/v1/topics/{t10.id}").status_code == 404
    assert client.get(f"/api/v1/topics/{t10.id}/content").status_code == 404
    assert client.get(f"/api/v1/competitive/chapters/{ch10.id}/questions").status_code == 404
    assert client.get("/api/v1/curriculum/hierarchy?grade=10").status_code == 404
    assert [s["grade_number"] for s in client.get("/api/v1/standards").json()] == [11]

    # Equivalent Standard 11 requests -> 200
    assert client.get(f"/api/v1/standards/{s11.id}/subjects").status_code == 200
    assert client.get(f"/api/v1/subjects/{su11.id}/chapters").status_code == 200
    assert client.get(f"/api/v1/chapters/{ch11.id}/topics").status_code == 200
    assert client.get(f"/api/v1/topics/{t11.id}").status_code == 200
    assert client.get(f"/api/v1/topics/{t11.id}/content").status_code == 200
    assert client.get(f"/api/v1/competitive/chapters/{ch11.id}/questions").status_code == 200
    assert client.get("/api/v1/curriculum/hierarchy?grade=11").status_code == 200

    # Authenticated writes to Std 10 topic rejected
    tok = client.post("/api/v1/auth/login", json={"email": u.email, "password": "StrongPassword123!"}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}
    now_iso = datetime.now(timezone.utc).isoformat()
    assert client.post(
        "/api/v1/learning-events",
        json={"student_id": stu.id, "topic_id": t10.id, "event_type": EventType.PRACTICE.value, "timestamp": now_iso},
        headers=hdr,
    ).status_code == 404
    assert client.post(
        "/api/v1/forgetting-signals",
        json={"student_id": stu.id, "topic_id": t10.id, "evidence_type": "DECAY"},
        headers=hdr,
    ).status_code == 404
    assert client.get(
        f"/api/v1/curriculum/chapters/{ch10.id}/workspace",
        headers=hdr,
    ).status_code == 404
    assert client.get(
        f"/api/v1/exams/navigator?topic_id={t10.id}",
        headers=hdr,
    ).status_code == 404

    # Historical Std 10 row remains untouched
    assert db_session.query(LearningContent).filter(LearningContent.id == lc10.id).count() == 1


def test_pr03b2d_topic_resolver_and_teacher_intervention_fail_closed(db_session):
    _s10, _s11, _su10, su11, ch10, _ch11, t10, t11, t11_inact, _lc10, _u, _stu = _seed_scope_guard_fixture(db_session)

    # Hardcoded legacy Std 10 UUIDs & Std 10 IDs fail safely (None)
    assert resolve_topic(db_session, "e84e1b11-f928-4b38-93ad-738af5c0b1e5") is None
    assert resolve_topic(db_session, "c1") is None
    assert resolve_topic(db_session, t10.id) is None
    assert resolve_topic(db_session, "Chemical Equations Legacy") is None

    # Active Std 11 topic resolves cleanly
    assert resolve_topic(db_session, t11.id).id == t11.id
    assert resolve_topic(db_session, "Torque and Angular Momentum").id == t11.id

    # Inactive topic resolves to None
    assert resolve_topic(db_session, t11_inact.id) is None

    # Teacher intervention rejects Std 10 & inactive topics/chapters
    ti_svc = TeacherInterventionService(db_session)
    with pytest.raises(HTTPException) as exc10:
        ti_svc._validate_target_content(
            intervention_kind="TARGETED_PRACTICE",
            subject_id=su11.id,
            topic_id=t10.id,
            chapter_id=ch10.id,
        )
    assert exc10.value.status_code == 404

    with pytest.raises(HTTPException) as exc_inact:
        ti_svc._validate_target_content(
            intervention_kind="TARGETED_PRACTICE",
            subject_id=su11.id,
            topic_id=t11_inactive_id(t11_inact),
            chapter_id=None,
        )
    assert exc_inact.value.status_code == 404


def t11_inactive_id(topic: Topic) -> str:
    return topic.id
