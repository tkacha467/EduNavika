"""
EI-5D Security Pre-Check Tests: Server-Side MCQ Scoring Guards in POST /api/v1/attempts.

Verifies that when mcq_id + selected_option are submitted:
- Unknown mcq_id -> 404 (NEVER trusts client-provided is_correct/score)
- Unpublished (DRAFT) or REJECTED mcq_id -> 403
- Out-of-standard (unauthorized curriculum) topic -> 403
- Topic mismatch -> 400
- Approved valid question -> server-side correctness overrides spoofed client is_correct/score
"""

from __future__ import annotations

import uuid

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import (
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    UserRole,
)
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic


def _seed_ei5d_security(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI5D {uuid.uuid4().hex[:4]}", is_active=True)
    std12 = Standard(grade_number=12, name=f"Std 12 EI5D {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add_all([std11, std12])
    db_session.flush()
    phy11 = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    phy12 = Subject(standard_id=std12.id, name="Physics XII", code="PHY12", is_active=True)
    db_session.add_all([phy11, phy12])
    db_session.flush()
    ch11 = Chapter(subject_id=phy11.id, chapter_number=2, title="Motion", is_active=True)
    ch12 = Chapter(subject_id=phy12.id, chapter_number=1, title="Charges", is_active=True)
    db_session.add_all([ch11, ch12])
    db_session.flush()
    t11 = Topic(chapter_id=ch11.id, topic_order=1, title="Kinematics", is_active=True)
    t11_b = Topic(chapter_id=ch11.id, topic_order=2, title="Free Fall", is_active=True)
    t12 = Topic(chapter_id=ch12.id, topic_order=1, title="Coulomb Law", is_active=True)
    db_session.add_all([t11, t11_b, t12])
    db_session.flush()

    q_approved = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t11.id, question_text="Approved Q?",
        option_a="A1", option_b="B1", option_c="C1", option_d="D1",
        correct_option=OptionKey.A, explanation="E", difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.APPROVED, language="en", formal_assessment_eligible=True,
    )
    q_draft = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t11.id, question_text="Draft Q?",
        option_a="A2", option_b="B2", option_c="C2", option_d="D2",
        correct_option=OptionKey.A, explanation="E", difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.DRAFT, language="en", formal_assessment_eligible=False,
    )
    q_std12 = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t12.id, question_text="Std12 Q?",
        option_a="A3", option_b="B3", option_c="C3", option_d="D3",
        correct_option=OptionKey.A, explanation="E", difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.APPROVED, language="en", formal_assessment_eligible=True,
    )
    user = User(
        id=str(uuid.uuid4()), email=f"ei5d_{uuid.uuid4().hex[:5]}@test.edu",
        name="Stu EI5D", hashed_password=get_password_hash("TestPass123!"),
        role=UserRole.STUDENT, is_active=True,
    )
    db_session.add_all([q_approved, q_draft, q_std12, user])
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=user.id, standard_id=std11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return t11, t11_b, t12, q_approved, q_draft, q_std12, user, stu


def test_ei5d_mcq_scoring_guards_never_trust_client(client, db_session):
    t11, t11_b, t12, q_ok, q_draft, q_std12, user, stu = _seed_ei5d_security(db_session)
    tok = client.post("/api/v1/auth/login", json={"email": user.email, "password": "TestPass123!"}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # 1. Unknown mcq_id -> 404 (spoofed is_correct=True rejected)
    r_unk = client.post(
        "/api/v1/attempts",
        json={"student_id": stu.id, "topic_id": t11.id, "mcq_id": "nonexistent-mcq-999", "selected_option": "A", "is_correct": True, "score": 100.0},
        headers=hdr,
    )
    assert r_unk.status_code == 404

    # 2. Unpublished DRAFT question -> 403
    r_draft = client.post(
        "/api/v1/attempts",
        json={"student_id": stu.id, "topic_id": t11.id, "mcq_id": q_draft.id, "selected_option": "A", "is_correct": True},
        headers=hdr,
    )
    assert r_draft.status_code == 403

    # 3. Unauthorized standard (Std 12 topic for Std 11 student) -> 403
    r_std = client.post(
        "/api/v1/attempts",
        json={"student_id": stu.id, "topic_id": t12.id, "mcq_id": q_std12.id, "selected_option": "A", "is_correct": True},
        headers=hdr,
    )
    assert r_std.status_code == 403

    # 4. Topic mismatch -> 400
    r_mis = client.post(
        "/api/v1/attempts",
        json={"student_id": stu.id, "topic_id": t11_b.id, "mcq_id": q_ok.id, "selected_option": "A"},
        headers=hdr,
    )
    assert r_mis.status_code == 400

    # 5. Approved valid question with WRONG option + spoofed is_correct=True/score=100 -> server scores FALSE/0.0!
    r_spoof = client.post(
        "/api/v1/attempts",
        json={"student_id": stu.id, "topic_id": t11.id, "mcq_id": q_ok.id, "selected_option": "B", "is_correct": True, "score": 100.0},
        headers=hdr,
    )
    assert r_spoof.status_code == 201
    assert r_spoof.json()["is_correct"] is False
    assert r_spoof.json()["score"] == 0.0
