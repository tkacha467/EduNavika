"""
EI-6C Focused Verification Tests: Secure Adaptive Practice Lifecycle Integration.

Covers:
- Signed selection token binding (tampered signature -> 422, wrong student -> 403)
- Server-side scoring & verified metadata persisted via EventRecorderService
- Duplicate submission idempotency (returns duplicate_submission=True, ZERO extra LearningEvent)
- Stale question version content change -> 409 Conflict
- Active CompetitiveAssessmentSession (CBT / competitive) blocks selection & submission
- Exploration cap (<= 1 in 5 completed adaptive practice selections) enforced across history
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import (
    EventType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    UserRole,
)
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentSession
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic


def _seed_ei6c(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI6C {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    phy = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(phy)
    db_session.flush()
    ch = Chapter(subject_id=phy.id, chapter_number=2, title="Motion", is_active=True)
    db_session.add(ch)
    db_session.flush()
    t1 = Topic(chapter_id=ch.id, topic_order=1, title="Kinematics", is_active=True)
    db_session.add(t1)
    db_session.flush()

    q_easy = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t1.id, question_text="EASY Q?",
        option_a="A1", option_b="B1", option_c="C1", option_d="D1",
        correct_option=OptionKey.A, explanation="Easy explanation",
        difficulty=QuestionDifficulty.EASY, status=QuestionStatus.APPROVED,
        language="en", formal_assessment_eligible=True,
    )
    q_med = MCQQuestion(
        id=str(uuid.uuid4()), topic_id=t1.id, question_text="MEDIUM Q?",
        option_a="A2", option_b="B2", option_c="C2", option_d="D2",
        correct_option=OptionKey.B, explanation="Med explanation",
        difficulty=QuestionDifficulty.MEDIUM, status=QuestionStatus.APPROVED,
        language="en", formal_assessment_eligible=True,
    )
    pw_hash = get_password_hash("TestPass123!")
    u1 = User(id=str(uuid.uuid4()), email=f"s1_ei6c_{uuid.uuid4().hex[:5]}@test.edu", name="Stu 1", hashed_password=pw_hash, role=UserRole.STUDENT, is_active=True)
    u2 = User(id=str(uuid.uuid4()), email=f"s2_ei6c_{uuid.uuid4().hex[:5]}@test.edu", name="Stu 2", hashed_password=pw_hash, role=UserRole.STUDENT, is_active=True)
    db_session.add_all([q_easy, q_med, u1, u2])
    db_session.flush()
    s1 = StudentProfile(id=str(uuid.uuid4()), user_id=u1.id, standard_id=std11.id, preferred_language="en")
    s2 = StudentProfile(id=str(uuid.uuid4()), user_id=u2.id, standard_id=std11.id, preferred_language="en")
    db_session.add_all([s1, s2])
    db_session.commit()
    return phy, t1, q_easy, q_med, u1, u2, s1, s2


def test_ei6c_signed_token_submit_idempotency_tamper_and_stale_guard(client, db_session):
    phy, t1, q_easy, _, u1, u2, s1, _ = _seed_ei6c(db_session)
    t_u1 = client.post("/api/v1/auth/login", json={"email": u1.email, "password": "TestPass123!"}).json()["access_token"]
    t_u2 = client.post("/api/v1/auth/login", json={"email": u2.email, "password": "TestPass123!"}).json()["access_token"]
    h1 = {"Authorization": f"Bearer {t_u1}"}
    h2 = {"Authorization": f"Bearer {t_u2}"}

    # 1. Select next adaptive MCQ (cold-start -> EASY, returns signed selection_token)
    r_next = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1)
    assert r_next.status_code == 200
    tok = r_next.json()["selection_token"]
    assert tok and "." in tok
    assert "correct_option" not in r_next.json()["selected_question"]

    # 2. Tampered token rejected (422)
    tampered = tok[:-2] + ("AA" if tok[-2:] != "AA" else "BB")
    assert client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": tampered, "selected_option": "A"},
        headers=h1,
    ).status_code == 422

    # 3. Cross-student token reuse rejected (403)
    assert client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": tok, "selected_option": "A"},
        headers=h2,
    ).status_code == 403

    # 4. Legitimate submit -> server-scored, records verified metadata
    r_sub = client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": tok, "selected_option": "A", "response_time_ms": 3800, "hint_used": False},
        headers=h1,
    )
    assert r_sub.status_code == 200
    d_sub = r_sub.json()
    assert d_sub["is_correct"] is True
    assert d_sub["duplicate_submission"] is False
    assert d_sub["verified_difficulty"] == "EASY"
    assert d_sub["policy_version"] == "ei6b-adaptive-v1.0"

    # 5. Duplicate submission returns original outcome, ZERO extra LearningEvent rows
    r_dup = client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": tok, "selected_option": "B"},
        headers=h1,
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicate_submission"] is True
    assert r_dup.json()["is_correct"] is True
    assert db_session.query(LearningEvent).filter(LearningEvent.student_id == s1.id).count() == 1

    # 6. Stale question version content edit -> 409 Conflict
    r_next2 = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1)
    tok2 = r_next2.json()["selection_token"]
    picked_qid2 = r_next2.json()["selected_question"]["id"]
    picked_q2 = db_session.query(MCQQuestion).filter(MCQQuestion.id == picked_qid2).first()
    picked_q2.question_text = "EDITED STEM AFTER TOKEN ISSUED?"
    db_session.commit()
    assert client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": tok2, "selected_option": "A"},
        headers=h1,
    ).status_code == 409


def test_ei6c_active_cbt_exam_blocks_adaptive_selection_and_submit(client, db_session):
    _, t1, _, _, u1, _, s1, _ = _seed_ei6c(db_session)
    t_u1 = client.post("/api/v1/auth/login", json={"email": u1.email, "password": "TestPass123!"}).json()["access_token"]
    h1 = {"Authorization": f"Bearer {t_u1}"}

    r_next = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1)
    tok = r_next.json()["selection_token"]

    # Start an active IN_PROGRESS CompetitiveAssessmentSession
    now = datetime.now(timezone.utc)
    cbt = CompetitiveAssessmentSession(
        id=str(uuid.uuid4()),
        student_id=s1.id,
        exam_code="NEET",
        mode="CHAPTER",
        started_at=now,
        expires_at=now + timedelta(minutes=30),
        duration_seconds=1800,
        status="IN_PROGRESS",
        question_snapshot=[],
    )
    db_session.add(cbt)
    db_session.commit()

    # Selection & submit are BOTH blocked while CBT is active
    r_blk = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1)
    assert r_blk.status_code == 200
    assert r_blk.json()["selection_mode"] == "BLOCKED_ACTIVE_FORMAL_ASSESSMENT"
    assert r_blk.json()["selected_question"] is None

    r_sub_blk = client.post(
        "/api/v1/students/me/adaptive-mcq/submit",
        json={"selection_token": tok, "selected_option": "A"},
        headers=h1,
    )
    assert r_sub_blk.status_code == 403


def test_ei6c_exploration_cap_enforced_with_completed_history(client, db_session):
    _, t1, _, _, u1, _, s1, _ = _seed_ei6c(db_session)
    t_u1 = client.post("/api/v1/auth/login", json={"email": u1.email, "password": "TestPass123!"}).json()["access_token"]
    h1 = {"Authorization": f"Bearer {t_u1}"}
    now = datetime.now(timezone.utc)

    # Seed 9 completed EASY events with STABLE 60% accuracy (first_half 2/4=50%, second_half 3/5=60%, recent_acc 60%)
    # and NO exploration in last 4 -> len(eval_events) == 9, 9 % 5 == 4 -> eligible for 1-in-5 stretch!
    for i, corr in enumerate([True, False, True, False, False, True, True, True, False]):
        ts = now - timedelta(minutes=20 - i)
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()), student_id=s1.id, topic_id=t1.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                correctness=corr, response_time_ms=4000, hint_used=False,
                event_metadata={"difficulty": "EASY", "hint_telemetry_available": True, "is_exploration_stretch": False},
            )
        )
    db_session.commit()

    # Repeated requests at len==9 must return stable bounded exploration probe (never escalate further)
    r_a = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1).json()
    r_b = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t1.id}, headers=h1).json()
    assert r_a["is_exploration_stretch"] is True
    assert r_a["mapped_item_difficulty"] == "MEDIUM"
    assert r_a["selected_question"]["id"] == r_b["selected_question"]["id"]
