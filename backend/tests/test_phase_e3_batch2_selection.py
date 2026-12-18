"""Phase E.3 Batch 2 Tests: Longitudinal Question Selection, Policies & Immutable Scoring."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.domain.enums import EventType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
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
from backend.app.domain.longitudinal.state_machine import ConsentStatus, GuardianAuthorizationStatus
from backend.app.models.competitive_models import ExamPaper, Examination, Question
from backend.app.models.longitudinal_models import ResearchApprovalRecord, ResearchPseudonym, RoundItemAssignment
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector
from backend.app.services.longitudinal_service import (
    LongitudinalAssessmentService,
    LongitudinalValidationError,
)


def _seed_bank(db, approved_count: int = 8, draft_count: int = 2):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Class 10")
    db.add(std10)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI10")
    db.add(subj)
    db.flush()
    chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Light")
    db.add(chap)
    db.flush()
    topic = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="Reflection")
    other_topic = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=2, title="Refraction")
    db.add_all([topic, other_topic])
    db.flush()

    u = User(
        id=str(uuid.uuid4()),
        name="Sel Student",
        email="sel@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    rev = User(
        id=str(uuid.uuid4()),
        name="Sel Reviewer",
        email="sel_rev@example.test",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db.add_all([u, rev])
    db.flush()
    s = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std10.id, preferred_language="en")
    db.add(s)
    db.flush()

    approved = []
    now_rev = datetime(2026, 11, 30, 0, 0, 0, tzinfo=timezone.utc)
    for i in range(approved_count):
        q = MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=topic.id,
            question_text=f"Approved Reflection Q{i + 1}",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option=OptionKey.A,
            difficulty=QuestionDifficulty.MEDIUM,
            status=QuestionStatus.PUBLISHED,
            language="en",
            formal_assessment_eligible=True,
            reviewer_id=rev.id,
            reviewed_at=now_rev,
        )
        db.add(q)
        approved.append(q)

    for i in range(draft_count):
        db.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=topic.id,
                question_text=f"Draft Reflection Q{i + 1}",
                option_a="A",
                option_b="B",
                option_c="C",
                option_d="D",
                correct_option=OptionKey.A,
                difficulty=QuestionDifficulty.HARD,
                status=QuestionStatus.DRAFT,
            )
        )

    # Other topic & competitive questions must NEVER leak into topic selection
    db.add(
        MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=other_topic.id,
            question_text="Other topic Q",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option=OptionKey.A,
            difficulty=QuestionDifficulty.EASY,
            status=QuestionStatus.PUBLISHED,
        )
    )
    exam = Examination(code="JEE_MAIN", name="JEE Main", conducting_body="NTA")
    db.add(exam)
    db.flush()
    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier=f"MOCK-{uuid.uuid4()}",
        exam_code="JEE_MAIN",
        exam_year=2024,
        session_or_shift="Shift 1",
        total_questions=1,
    )
    db.add(paper)
    db.flush()
    db.add(
        Question(
            id=str(uuid.uuid4()),
            exam_paper_id=paper.id,
            paper_question_number=1,
            topic_id=topic.id,
            question_type="SCQ",
            question_text="Competitive Q",
            correct_answer_raw="A",
            content_hash=f"comp_{uuid.uuid4()}",
        )
    )
    db.commit()
    return {"s": s, "rev": rev, "topic": topic, "approved": approved}


def _grant_strict_auth(db, student_id: str, verifier_id: str, protocol_version: str, now: datetime) -> None:
    ref = f"IRB-E3-{protocol_version}"
    db.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref=ref,
            protocol_version=protocol_version,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=365),
            verification_status="VERIFIED",
            verified_by_user_id=verifier_id,
            verified_at=now,
        )
    )
    pseudo = db.query(ResearchPseudonym).filter(ResearchPseudonym.student_id == student_id).first()
    if not pseudo:
        pseudo = ResearchPseudonym(
            id=str(uuid.uuid4()),
            student_id=student_id,
            pseudonym_id=str(uuid.uuid4()),
        )
        db.add(pseudo)
    pseudo.consent_status = ConsentStatus.CONSENTED.value
    pseudo.consent_version = "v1.0"
    pseudo.consented_at = now - timedelta(days=1)
    pseudo.guardian_authorization_status = GuardianAuthorizationStatus.VERIFIED.value
    pseudo.minor_assent_status = "VERIFIED"
    pseudo.institutional_approval_ref = ref
    pseudo.authorized_protocol_version = protocol_version
    pseudo.consent_expires_at = now + timedelta(days=365)
    pseudo.approval_expires_at = now + timedelta(days=365)
    db.flush()


def test_strict_research_disjoint_selection_and_insufficient_rejection(db_session):
    seeded = _seed_bank(db_session, approved_count=8, draft_count=2)
    t0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])

    # Require 4 rounds x 3 items = 12 items -> insufficient (only 8 approved)
    proto_too_big = svc.create_protocol(
        db_session,
        version="v-strict-3",
        name="Strict 3",
        r1_item_count=3,
        r3_item_count=3,
        r4_item_count=3,
        r5_item_count=3,
        question_selection_policy="STRICT_RESEARCH",
    )
    _grant_strict_auth(db_session, seeded["s"].id, seeded["rev"].id, proto_too_big.version, t0)
    with pytest.raises(LongitudinalValidationError, match="Insufficient unseen approved items"):
        svc.create_cycle(
            db_session,
            student_id=seeded["s"].id,
            topic_id=seeded["topic"].id,
            protocol_version=proto_too_big.version,
        )

    # Prior student exposure reduces available unseen pool below 8
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()),
            student_id=seeded["s"].id,
            topic_id=seeded["topic"].id,
            event_type=EventType.PRACTICE,
            timestamp=t0 - timedelta(days=1),
            event_metadata={"question_id": seeded["approved"][0].id},
        )
    )
    db_session.flush()

    proto_2 = svc.create_protocol(
        db_session,
        version="v-strict-2",
        name="Strict 2",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=1,
        question_selection_policy="STRICT_RESEARCH",
    )
    _grant_strict_auth(db_session, seeded["s"].id, seeded["rev"].id, proto_2.version, t0)
    # Only 7 unseen left (8 - 1 exposed), need 8 -> rejected!
    with pytest.raises(LongitudinalValidationError):
        svc.create_cycle(
            db_session,
            student_id=seeded["s"].id,
            topic_id=seeded["topic"].id,
            protocol_version=proto_2.version,
        )


def test_strict_research_reserved_protection_determinism_and_scoring(db_session):
    seeded = _seed_bank(db_session, approved_count=10, draft_count=2)
    t0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = svc.create_protocol(
        db_session,
        version="v-strict-2-ok",
        name="Strict 2 OK",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=1,
        question_selection_policy="STRICT_RESEARCH",
    )
    _grant_strict_auth(db_session, seeded["s"].id, seeded["rev"].id, proto.version, t0)

    reserved = LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(
        db_session, student_id=seeded["s"].id, topic_id=seeded["topic"].id, protocol=proto
    )
    assert len(reserved) == 8
    # Reserved set is deterministic on repeated calls
    assert reserved == LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(
        db_session, student_id=seeded["s"].id, topic_id=seeded["topic"].id, protocol=proto
    )

    cycle = svc.create_cycle(
        db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        protocol_version=proto.version,
    )
    _, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1)
    assert len(r1_items) == 2
    assert all("correct_option" not in item["content"] for item in svc.to_learner_safe_items(r1_items))
    assert all(
        i.exposure_metadata_json["language_provenance"] == "en"
        for i in r1_items
    )

    # Immutable scoring after live MCQ edit
    live_q = db_session.query(MCQQuestion).filter(MCQQuestion.id == r1_items[0].question_id).first()
    live_q.correct_option = OptionKey.D
    db_session.flush()
    r1_sub = svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[
            {"question_id": r1_items[0].question_id, "selected_option": "A"},
            {"question_id": r1_items[1].question_id, "selected_option": "A"},
        ],
    )
    assert r1_sub.normalized_score == 1.0


def test_learning_practice_fallback_and_duplicate_assignment_guard(db_session):
    seeded = _seed_bank(db_session, approved_count=3, draft_count=0)
    t0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = svc.create_protocol(
        db_session,
        version="v-learn-2",
        name="Learning Practice 2",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=1,
        question_selection_policy="LEARNING_PRACTICE",
    )
    cycle = svc.create_cycle(
        db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        protocol_version=proto.version,
    )
    r1, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1)
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r1_items],
    )
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()),
            student_id=seeded["s"].id,
            topic_id=seeded["topic"].id,
            event_type=EventType.PRACTICE,
            timestamp=t0 + timedelta(seconds=10),
        )
    )
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id)

    # R3 needs 2 items, only 1 unseen left -> controlled fallback reuses 1 R1 item & marks non-research-eligible
    r3, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3)
    assert len(r3_items) == 2
    assert any(i.prior_exposure_count > 0 for i in r3_items)
    assert any(
        (i.exposure_metadata_json or {}).get("fallback_reason") == "UNSEEN_BANK_EXHAUSTED_REPEATED_FALLBACK"
        for i in r3_items
    )
    assert r3.eligibility_reason_code == "LEARNING_PRACTICE_REPEATED_FALLBACK"
    db_session.refresh(cycle)
    assert cycle.research_eligible is False

    # Duplicate assignment DB guard
    with pytest.raises(IntegrityError):
        db_session.add(
            RoundItemAssignment(
                round_record_id=r1.id,
                question_id=r1_items[0].question_id,
                question_version="v",
                content_snapshot_json={},
                item_order=99,
                assigned_at=t0,
            )
        )
        db_session.flush()
    db_session.rollback()
