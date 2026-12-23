"""
EI-3 Focused Backend Tests:
- /api/v1/curriculum/catalog ordered chapters/topics, CurriculumMappingRegistry alias metadata,
  and 7 honest capability availability flags.
- /api/v1/curriculum/chapters/{chapter_id}/workspace TextbookRAGService integration,
  HUMAN_APPROVED enforcement, and explicit INSUFFICIENT_EVIDENCE handling.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token
from backend.app.domain.enums import ContentType, UserRole
from backend.app.main import app
from backend.app.models.auth_models import AuthSession
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic


def _auth_headers(db_session, user: User) -> dict[str, str]:
    sid = str(uuid.uuid4())
    db_session.add(
        AuthSession(
            id=sid,
            user_id=user.id,
            token_digest=f"dig-{sid}",
            family_id=sid,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
    )
    db_session.flush()
    tok = create_access_token(user.id, session_id=sid, token_version=user.token_version)
    return {"Authorization": f"Bearer {tok}"}


def test_ei3_catalog_ordering_aliases_capabilities_and_workspace_guards(db_session):
    std = Standard(grade_number=11, name=f"Std 11 EI3 {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    phy = Subject(standard_id=std.id, name="Physics", code=f"PHY11-{uuid.uuid4().hex[:3]}", is_active=True)
    db_session.add(phy)
    db_session.flush()

    ch2 = Chapter(subject_id=phy.id, chapter_number=2, title="Motion in a Straight Line", is_active=True)
    ch1 = Chapter(subject_id=phy.id, chapter_number=1, title="Units and Measurements", is_active=True)
    db_session.add_all([ch2, ch1])
    db_session.flush()

    t2 = Topic(chapter_id=ch2.id, topic_order=2, title="Kinematic Equations", is_active=True)
    t1 = Topic(chapter_id=ch2.id, topic_order=1, title="Position and Displacement", is_active=True)
    t_u1 = Topic(chapter_id=ch1.id, topic_order=1, title="SI Units", is_active=True)
    db_session.add_all([t2, t1, t_u1])
    db_session.flush()

    # Ch 2 has HUMAN_APPROVED student passage; Ch 1 has ONLY unapproved draft passage
    db_session.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=t2.id,
            content_type=ContentType.TEXT,
            title="Kinematic Equation",
            content_text="For uniform acceleration a, velocity follows v = u + a*t.",
            content_metadata={
                "academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}},
                "textbook_title": "Std 11 Physics (Part 1)",
                "edition": "GSEB/NCERT (2025)",
                "pdf_page_number": 30,
                "language": "en",
            },
        )
    )
    db_session.add(
        LearningContent(
            id=str(uuid.uuid4()),
            topic_id=t_u1.id,
            content_type=ContentType.TEXT,
            title="Unapproved Draft Units",
            content_text="Draft text about SI units not yet approved.",
            content_metadata={"verification_status": "EXTRACTED_NO_CORRUPTION_DETECTED", "language": "en"},
        )
    )

    u = User(
        id=str(uuid.uuid4()),
        name="Stu EI3",
        email=f"ei3_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    db_session.add(StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std.id))
    headers = _auth_headers(db_session, u)
    db_session.commit()

    client = TestClient(app)
    cat_res = client.get("/api/v1/curriculum/catalog?include_topics=true", headers=headers)
    assert cat_res.status_code == 200
    stds = cat_res.json()["standards"]
    assert len(stds) == 1
    subj_out = stds[0]["subjects"][0]
    assert subj_out["canonical_subject_id"] == phy.id
    assert subj_out["is_alias_subject"] is False
    chs = subj_out["chapters"]
    assert [c["chapter_number"] for c in chs] == [1, 2]
    assert [t["topic_order"] for t in chs[1]["topics"]] == [1, 2]

    # Verify all 7 honest availability flags
    av1 = chs[0]["availability"]
    av2 = chs[1]["availability"]
    for key in (
        "textbook_learning",
        "topic_mcq_practice",
        "chapter_assessment",
        "previous_year_questions",
        "concept_lab_simulations",
        "ai_learning_copilot",
        "revision_and_mastery",
    ):
        assert key in av1 and key in av2
    assert av1["textbook_learning"] is False
    assert av2["textbook_learning"] is True
    assert av2["concept_lab_simulations"] is True
    assert av2["topic_mcq_practice"] is False

    # Workspace: Ch 2 returns approved RAG evidence; Ch 1 returns INSUFFICIENT_EVIDENCE
    ws_ok = client.get(f"/api/v1/curriculum/chapters/{ch2.id}/workspace?topic_id={t2.id}&query=velocity", headers=headers)
    assert ws_ok.status_code == 200
    assert ws_ok.json()["rag_context"]["status"] == "EVIDENCE_FOUND"

    ws_empty = client.get(f"/api/v1/curriculum/chapters/{ch1.id}/workspace?topic_id={t_u1.id}&query=units", headers=headers)
    assert ws_empty.status_code == 200
    assert ws_empty.json()["rag_context"]["status"] == "INSUFFICIENT_EVIDENCE"
    assert ws_empty.json()["mastery_evidence_status"] == "INSUFFICIENT_EVIDENCE"
