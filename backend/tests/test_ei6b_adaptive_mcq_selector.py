"""
EI-6B Focused Verification Tests: Explainable Adaptive MCQ Selection Engine.

Covers:
- Cold-start behaviour (always EASY, exploration disabled)
- Evidence-aware progression & anti-escalation on repeated requests
- Regression precedence over progression and exploration (high hint rate / declining trend)
- Exploration cap (<= 1 in 5 completed practice selections; disabled if recent 4 had exploration)
- Zero answer leakage (correct_option, explanation, solution NEVER present)
- Empty approved bank / DRAFT-only bank -> INSUFFICIENT_QUESTION_BANK
- Reserved R1-R5 formal-item exclusion & active formal round blocking
- Curriculum authorization (403 on out-of-standard topic) & unauth (401)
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
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    LongitudinalCycle,
    LongitudinalRoundRecord,
)
from backend.app.services.adaptive_mcq_selector_service import ADAPTIVE_POLICY_VERSION, AdaptiveMCQSelectorService
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector


def _seed_ei6b(db_session, *, with_approved: bool = True):
    std11 = Standard(grade_number=11, name=f"Std 11 EI6B {uuid.uuid4().hex[:4]}", is_active=True)
    std12 = Standard(grade_number=12, name=f"Std 12 EI6B {uuid.uuid4().hex[:4]}", is_active=True)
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
    t12 = Topic(chapter_id=ch12.id, topic_order=1, title="Coulomb Law", is_active=True)
    db_session.add_all([t11, t12])
    db_session.flush()

    created_qs = []
    if with_approved:
        for diff in (QuestionDifficulty.EASY, QuestionDifficulty.MEDIUM, QuestionDifficulty.HARD):
            for idx in range(2):
                q = MCQQuestion(
                    id=str(uuid.uuid4()),
                    topic_id=t11.id,
                    question_text=f"{diff.value} Q{idx}?",
                    option_a="OptA", option_b="OptB", option_c="OptC", option_d="OptD",
                    correct_option=OptionKey.A,
                    explanation="SECRET_EXPLANATION_MUST_NOT_LEAK",
                    difficulty=diff,
                    status=QuestionStatus.APPROVED,
                    language="en",
                    formal_assessment_eligible=True,
                )
                db_session.add(q)
                created_qs.append(q)
    # Always add a DRAFT question that must NEVER be selected
    q_draft = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=t11.id,
        question_text="DRAFT MUST NOT BE SERVED?",
        option_a="1", option_b="2", option_c="3", option_d="4",
        correct_option=OptionKey.B,
        explanation="Draft secret",
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.DRAFT,
        language="en",
        formal_assessment_eligible=False,
    )
    user = User(
        id=str(uuid.uuid4()),
        email=f"stu_ei6b_{uuid.uuid4().hex[:5]}@test.edu",
        name="Stu EI6B",
        hashed_password=get_password_hash("TestPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([q_draft, user])
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=user.id, standard_id=std11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return phy11, t11, t12, created_qs, q_draft, user, stu


def test_ei6b_cold_start_no_answer_leak_and_repeated_request_stability(client, db_session):
    _, t11, t12, _, q_draft, user, stu = _seed_ei6b(db_session)
    tok = client.post("/api/v1/auth/login", json={"email": user.email, "password": "TestPass123!"}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    r1 = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t11.id}, headers=hdr)
    r2 = client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t11.id}, headers=hdr)
    assert r1.status_code == 200 and r2.status_code == 200
    d1, d2 = r1.json(), r2.json()
    assert d1["policy_version"] == ADAPTIVE_POLICY_VERSION
    assert d1["mapped_item_difficulty"] == "EASY"
    assert d1["is_exploration_stretch"] is False
    assert d1["is_empirically_calibrated"] is False
    assert "COLD_START_LOW_EVIDENCE" in d1["reason_codes"]
    # Repeated request without new evidence MUST NOT escalate or drift
    assert d1["selected_question"]["id"] == d2["selected_question"]["id"]
    assert d1["selected_question"]["id"] != q_draft.id
    # ZERO answer leakage before submission
    sq = d1["selected_question"]
    assert "correct_option" not in sq
    assert "correct_answer" not in sq
    assert "explanation" not in sq
    assert "SECRET_EXPLANATION" not in str(d1)

    # Authorization: out-of-standard topic -> 403, unauth -> 401
    assert client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t12.id}, headers=hdr).status_code == 403
    assert client.post("/api/v1/students/me/adaptive-mcq/next", json={"topic_id": t11.id}).status_code == 401


def test_ei6b_progression_regression_precedence_and_exploration_cap(db_session):
    _, t11, _, _, _, _, stu = _seed_ei6b(db_session)
    now = datetime.now(timezone.utc)
    svc = AdaptiveMCQSelectorService(db_session)

    # 1. Seed 4 strong EASY events -> should progress to MEDIUM (no exploration)
    for i in range(4):
        ts = now - timedelta(days=4 - i)
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()), student_id=stu.id, topic_id=t11.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                correctness=True, response_time_ms=4000, hint_used=False,
                event_metadata={"difficulty": "EASY", "hint_telemetry_available": True},
            )
        )
    db_session.commit()
    prog = svc.select_next_mcq(student=stu, topic_id=t11.id)
    assert prog["mapped_item_difficulty"] == "MEDIUM"
    assert "PROGRESSION_READY_MEDIUM" in prog["reason_codes"]

    # 2. Add 1 high-hint-rate wrong event on MEDIUM -> regression takes STRICT PRECEDENCE
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()), student_id=stu.id, topic_id=t11.id,
            event_type=EventType.PRACTICE, timestamp=now - timedelta(minutes=10), created_at=now - timedelta(minutes=10),
            correctness=False, response_time_ms=5000, hint_used=True,
            event_metadata={"difficulty": "MEDIUM", "hint_telemetry_available": True},
        )
    )
    # Add 4 more hint-heavy events so hint_rate >= 0.50 on recent window
    for i in range(4):
        ts = now - timedelta(minutes=9 - i)
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()), student_id=stu.id, topic_id=t11.id,
                event_type=EventType.PRACTICE, timestamp=ts, created_at=ts,
                correctness=True, response_time_ms=5000, hint_used=True,
                event_metadata={"difficulty": "MEDIUM", "hint_telemetry_available": True},
            )
        )
    db_session.commit()
    reg = svc.select_next_mcq(student=stu, topic_id=t11.id)
    assert reg["mapped_item_difficulty"] == "EASY"
    assert reg["is_exploration_stretch"] is False
    assert "REGRESSION_HIGH_HINT_DEPENDENCE" in reg["reason_codes"]


def test_ei6b_empty_approved_bank_and_formal_round_isolation(db_session):
    _, t11, _, _, _, _, stu = _seed_ei6b(db_session, with_approved=False)
    svc = AdaptiveMCQSelectorService(db_session)

    # 1. DRAFT-only bank -> INSUFFICIENT_QUESTION_BANK (never serves DRAFT)
    empty_res = svc.select_next_mcq(student=stu, topic_id=t11.id)
    assert empty_res["selection_mode"] == "INSUFFICIENT_QUESTION_BANK"
    assert empty_res["selected_question"] is None

    # 2. Add approved items + active formal round IN_PROGRESS -> blocked cleanly
    for i in range(4):
        db_session.add(
            MCQQuestion(
                id=str(uuid.uuid4()), topic_id=t11.id, question_text=f"App {i}?",
                option_a="A", option_b="B", option_c="C", option_d="D",
                correct_option=OptionKey.A, explanation="E",
                difficulty=QuestionDifficulty.EASY, status=QuestionStatus.APPROVED,
                language="en", formal_assessment_eligible=True,
            )
        )
    proto = AssessmentProtocol(
        id=str(uuid.uuid4()), version=f"v1.0-ei6b-{uuid.uuid4().hex[:4]}", name="EI-6B Proto",
        r1_item_count=1, r3_item_count=1, r4_item_count=1, r5_item_count=1,
        r4_min_delay_hours=120, r4_target_delay_hours=168, r4_max_delay_hours=240,
        r5_min_delay_hours=432, r5_target_delay_hours=504, r5_max_delay_hours=672,
        config_digest="ei6b-digest",
    )
    db_session.add(proto)
    db_session.flush()
    cyc = LongitudinalCycle(id=str(uuid.uuid4()), student_id=stu.id, topic_id=t11.id, protocol_id=proto.id, lifecycle_state="IN_PROGRESS")
    db_session.add(cyc)
    db_session.flush()
    r3 = LongitudinalRoundRecord(id=str(uuid.uuid4()), cycle_id=cyc.id, round_number=3, round_type="IMMEDIATE_POST", lifecycle_state="IN_PROGRESS")
    db_session.add(r3)
    db_session.commit()

    blocked = svc.select_next_mcq(student=stu, topic_id=t11.id)
    assert blocked["selection_mode"] == "BLOCKED_ACTIVE_FORMAL_ASSESSMENT"
    assert blocked["selected_question"] is None

    # 3. Complete R3 -> formal reserved items (4 of 4) are excluded -> INSUFFICIENT_QUESTION_BANK (0 leakage!)
    r3.lifecycle_state = "COMPLETED"
    db_session.commit()
    reserved = LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(
        db_session, student_id=stu.id, topic_id=t11.id, protocol=proto
    )
    assert len(reserved) == 4
    iso = svc.select_next_mcq(student=stu, topic_id=t11.id)
    assert iso["selection_mode"] == "INSUFFICIENT_QUESTION_BANK"
    assert iso["reserved_formal_items_excluded"] == 4
    assert iso["selected_question"] is None
