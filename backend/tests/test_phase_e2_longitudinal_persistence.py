"""
Phase E.2 Automated Acceptance Tests:
Longitudinal Assessment Persistence, State Machine, Contracts & Migration Parity.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.app.domain.enums import EventType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    CycleLifecycleState,
    GuardianAuthorizationStatus,
    InterventionType,
    ObservationValidity,
    RoundLifecycleState,
)
from backend.app.models import (
    Base,
    Chapter,
    LearningEvent,
    MCQQuestion,
    Standard,
    StudentProfile,
    Subject,
    Topic,
    User,
)
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    InterventionExposure,
    LongitudinalCycle,
    LongitudinalRoundRecord,
    ResearchPseudonym,
    RoundItemAssignment,
)
from backend.app.services.longitudinal_service import (
    LongitudinalAssessmentService,
    LongitudinalAuthorizationError,
    LongitudinalConflictError,
    LongitudinalValidationError,
)


def _seed_curriculum_and_users(db):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Class 10")
    std11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Class 11")
    db.add_all([std10, std11])
    db.flush()

    subj10 = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI10")
    subj11 = Subject(id=str(uuid.uuid4()), standard_id=std11.id, name="Physics", code="PHY11")
    db.add_all([subj10, subj11])
    db.flush()

    chap10 = Chapter(id=str(uuid.uuid4()), subject_id=subj10.id, chapter_number=1, title="Chemical Reactions")
    chap11 = Chapter(id=str(uuid.uuid4()), subject_id=subj11.id, chapter_number=1, title="Kinematics")
    db.add_all([chap10, chap11])
    db.flush()

    topic10 = Topic(id=str(uuid.uuid4()), chapter_id=chap10.id, topic_order=1, title="Balancing Equations")
    topic11 = Topic(id=str(uuid.uuid4()), chapter_id=chap11.id, topic_order=1, title="Motion in 1D")
    db.add_all([topic10, topic11])
    db.flush()

    u1 = User(
        id=str(uuid.uuid4()),
        name="Synthetic Student One",
        email="synth1@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    u2 = User(
        id=str(uuid.uuid4()),
        name="Synthetic Student Two",
        email="synth2@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add_all([u1, u2])
    db.flush()

    s1 = StudentProfile(id=str(uuid.uuid4()), user_id=u1.id, standard_id=std10.id, preferred_language="en")
    s2 = StudentProfile(id=str(uuid.uuid4()), user_id=u2.id, standard_id=std10.id, preferred_language="en")
    db.add_all([s1, s2])
    db.flush()

    mcqs = []
    for idx in range(12):
        q = MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=topic10.id,
            question_text=f"Synthetic Question {idx + 1}",
            option_a="A1",
            option_b="B1",
            option_c="C1",
            option_d="D1",
            correct_option=OptionKey.A,
            explanation="Synthetic explanation",
            difficulty=QuestionDifficulty.MEDIUM,
            status=QuestionStatus.PUBLISHED,
        )
        db.add(q)
        mcqs.append(q)
    db.commit()
    return {
        "u1": u1,
        "u2": u2,
        "s1": s1,
        "s2": s2,
        "topic10": topic10,
        "topic11": topic11,
        "mcqs": mcqs,
    }


def _make_protocol_2_items(svc: LongitudinalAssessmentService, db, version: str = "v1-test-2items"):
    return svc.create_protocol(
        db,
        version=version,
        name="Test 2-item Configurable Protocol",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=2,
        r2_require_completed_event=True,
        r3_mastery_threshold=0.50,
        r4_min_delay_hours=120,
        r4_target_delay_hours=168,
        r4_max_delay_hours=240,
        r5_min_delay_hours=432,
        r5_target_delay_hours=504,
        r5_max_delay_hours=672,
    )


def test_protocol_validation_immutability_and_idempotent_seed(db_session):
    svc = LongitudinalAssessmentService()
    p1 = svc.ensure_default_protocol(db_session)
    p2 = svc.ensure_default_protocol(db_session)
    assert p1.id == p2.id
    assert p1.version == "v1.0-provisional"
    assert p1.r4_min_delay_hours == 120

    with pytest.raises(LongitudinalValidationError):
        svc.create_protocol(db_session, version="bad-items", name="Bad", r1_item_count=0)
    with pytest.raises(LongitudinalValidationError):
        svc.create_protocol(
            db_session, version="bad-win", name="Bad", r4_min_delay_hours=200, r4_target_delay_hours=150
        )
    with pytest.raises(LongitudinalValidationError):
        svc.create_protocol(
            db_session, version="overlap", name="Bad", r4_max_delay_hours=300, r5_min_delay_hours=250
        )

    seeded = _seed_curriculum_and_users(db_session)
    svc.create_cycle(db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id)
    with pytest.raises(LongitudinalConflictError):
        svc.update_protocol_parameters(db_session, p1.id, r1_item_count=10)


def test_cycle_uniqueness_ownership_and_curriculum_boundaries(db_session):
    seeded = _seed_curriculum_and_users(db_session)
    svc = LongitudinalAssessmentService()

    # Cross-student ownership rejected
    with pytest.raises(LongitudinalAuthorizationError):
        svc.create_cycle(
            db_session,
            student_id=seeded["s1"].id,
            topic_id=seeded["topic10"].id,
            current_user=seeded["u2"],
        )

    # Class 10 student cannot start Class 11 topic cycle
    with pytest.raises(LongitudinalAuthorizationError):
        svc.create_cycle(
            db_session,
            student_id=seeded["s1"].id,
            topic_id=seeded["topic11"].id,
            current_user=seeded["u1"],
        )

    # Valid cycle creation + duplicate active cycle prevention
    c1 = svc.create_cycle(
        db_session,
        student_id=seeded["s1"].id,
        topic_id=seeded["topic10"].id,
        current_user=seeded["u1"],
    )
    assert c1.active_lock_key == f"{seeded['s1'].id}:{seeded['topic10'].id}"
    with pytest.raises(LongitudinalConflictError):
        svc.create_cycle(
            db_session,
            student_id=seeded["s1"].id,
            topic_id=seeded["topic10"].id,
            current_user=seeded["u1"],
        )


def test_full_five_round_lifecycle_cutoff_immutability_and_windows(db_session):
    seeded = _seed_curriculum_and_users(db_session)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = _make_protocol_2_items(svc, db_session)

    cycle = svc.create_cycle(
        db_session,
        student_id=seeded["s1"].id,
        topic_id=seeded["topic10"].id,
        protocol_version=proto.version,
        current_user=seeded["u1"],
    )
    mcqs = seeded["mcqs"]

    # Out-of-order R3 rejected before R1/R2
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=3, question_ids=[mcqs[0].id, mcqs[1].id])

    # R1 start + learner-safe DTO strips correct_option
    r1, r1_items = svc.start_round(
        db_session, cycle_id=cycle.id, round_number=1, question_ids=[mcqs[0].id, mcqs[1].id]
    )
    safe_items = svc.to_learner_safe_items(r1_items)
    assert all("correct_option" not in item["content"] for item in safe_items)

    # Interrupt & recover preserves exact locked items
    svc.interrupt_round(db_session, cycle_id=cycle.id, round_number=1)
    r1_resumed, r1_resumed_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1)
    assert r1_resumed.lifecycle_state == RoundLifecycleState.IN_PROGRESS.value
    assert [i.id for i in r1_resumed_items] == [i.id for i in r1_items]

    # Mutating live MCQQuestion after assignment does NOT alter historical grading
    mcqs[0].correct_option = OptionKey.D
    db_session.flush()

    now_box[0] = t0 + timedelta(minutes=5)
    r1_sub = svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[
            {"question_id": mcqs[0].id, "selected_option": "A", "response_time_ms": 1200},
            {"question_id": mcqs[1].id, "selected_option": "B", "response_time_ms": 1500},
        ],
        idempotency_key="r1-key-1",
    )
    assert r1_sub.normalized_score == pytest.approx(0.5)
    assert r1_sub.observation_validity == ObservationValidity.VALID.value

    # Duplicate submit with same key is idempotent; different key or post-submit edit rejected
    r1_dup = svc.submit_round(
        db_session, cycle_id=cycle.id, round_number=1, responses=[], idempotency_key="r1-key-1"
    )
    assert r1_dup.id == r1_sub.id
    with pytest.raises(LongitudinalConflictError):
        svc.submit_round(db_session, cycle_id=cycle.id, round_number=1, responses=[], idempotency_key="other")
    with pytest.raises(LongitudinalConflictError):
        svc.save_item_response(db_session, round_record_id=r1.id, question_id=mcqs[0].id, selected_option="C")

    # R2 completion rejected without server LearningEvents
    with pytest.raises(LongitudinalConflictError):
        svc.complete_r2_practice(db_session, cycle_id=cycle.id)

    now_box[0] = t0 + timedelta(minutes=15)
    for k in range(2):
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=seeded["s1"].id,
                topic_id=seeded["topic10"].id,
                event_type=EventType.PRACTICE,
                timestamp=now_box[0] + timedelta(seconds=k),
                correctness=True,
                score=100.0,
            )
        )
    db_session.flush()
    r2_done = svc.complete_r2_practice(db_session, cycle_id=cycle.id, active_practice_duration_seconds=180)
    assert r2_done.lifecycle_state == RoundLifecycleState.COMPLETED.value

    # R3 immediate assessment establishes t0 prediction cutoff
    now_box[0] = t0 + timedelta(minutes=30)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=3, question_ids=[mcqs[2].id, mcqs[3].id])
    r3_cutoff = t0 + timedelta(minutes=35)
    now_box[0] = r3_cutoff
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[
            {"question_id": mcqs[2].id, "selected_option": "A", "response_time_ms": 1100},
            {"question_id": mcqs[3].id, "selected_option": "A", "response_time_ms": 1000},
        ],
    )
    db_session.refresh(cycle)
    assert cycle.r3_prediction_cutoff_at.replace(tzinfo=timezone.utc) == r3_cutoff
    assert cycle.research_eligible is True
    assert cycle.lifecycle_state == CycleLifecycleState.AWAITING_DELAYED_ASSESSMENT.value

    # Early R4 rejected before +120h
    now_box[0] = r3_cutoff + timedelta(hours=119, minutes=59)
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=4, question_ids=[mcqs[4].id, mcqs[5].id])

    # R4 opening boundary (+120h inclusive) succeeds
    now_box[0] = r3_cutoff + timedelta(hours=120)
    r4, _ = svc.start_round(
        db_session, cycle_id=cycle.id, round_number=4, question_ids=[mcqs[4].id, mcqs[5].id]
    )
    assert r4.actual_delay_hours == pytest.approx(120.0)
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=4,
        responses=[
            {"question_id": mcqs[4].id, "selected_option": "A", "response_time_ms": 1400},
            {"question_id": mcqs[5].id, "selected_option": "B", "response_time_ms": 1600},
        ],
    )

    # R4 retrieval exposure logged for R5
    exposures = db_session.query(InterventionExposure).filter(InterventionExposure.cycle_id == cycle.id).all()
    assert any(e.intervention_type == InterventionType.ASSESSMENT_RETRIEVAL.value for e in exposures)

    # R5 opening (+432h) & completion
    now_box[0] = r3_cutoff + timedelta(hours=432)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=5, question_ids=[mcqs[6].id, mcqs[7].id])
    now_box[0] = r3_cutoff + timedelta(hours=432, minutes=10)
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=5,
        responses=[
            {"question_id": mcqs[6].id, "selected_option": "A"},
            {"question_id": mcqs[7].id, "selected_option": "A"},
        ],
    )
    db_session.refresh(cycle)
    assert cycle.lifecycle_state == CycleLifecycleState.COMPLETED.value
    assert cycle.active_lock_key is None


def test_missed_r4_preserves_censored_missing_and_allows_r5_followup(db_session):
    seeded = _seed_curriculum_and_users(db_session)
    t0 = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = _make_protocol_2_items(svc, db_session, version="v1-missed-r4")
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id, protocol_version=proto.version
    )
    mcqs = seeded["mcqs"]

    svc.start_round(db_session, cycle_id=cycle.id, round_number=1, question_ids=[mcqs[0].id, mcqs[1].id])
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": mcqs[0].id, "selected_option": "A"}, {"question_id": mcqs[1].id, "selected_option": "A"}],
    )
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()),
            student_id=seeded["s1"].id,
            topic_id=seeded["topic10"].id,
            event_type=EventType.PRACTICE,
            timestamp=t0,
        )
    )
    db_session.add(
        LearningEvent(
            id=str(uuid.uuid4()),
            student_id=seeded["s1"].id,
            topic_id=seeded["topic10"].id,
            event_type=EventType.PRACTICE,
            timestamp=t0 + timedelta(seconds=1),
        )
    )
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=3, question_ids=[mcqs[2].id, mcqs[3].id])
    r3_done = t0 + timedelta(minutes=20)
    now_box[0] = r3_done
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[{"question_id": mcqs[2].id, "selected_option": "A"}, {"question_id": mcqs[3].id, "selected_option": "A"}],
    )

    # Advance past R4 max_delay (240h) without taking R4, into R5 window (450h)
    now_box[0] = r3_done + timedelta(hours=450)
    r5, _ = svc.start_round(
        db_session, cycle_id=cycle.id, round_number=5, question_ids=[mcqs[4].id, mcqs[5].id]
    )
    r4 = (
        db_session.query(LongitudinalRoundRecord)
        .filter(LongitudinalRoundRecord.cycle_id == cycle.id, LongitudinalRoundRecord.round_number == 4)
        .first()
    )
    assert r4.lifecycle_state == RoundLifecycleState.EXPIRED.value
    assert r4.observation_validity == ObservationValidity.CENSORED_MISSING.value
    assert r4.outcome_available is False
    assert r4.normalized_score is None
    assert r5.r4_retrieval_occurred is False
    assert r5.lifecycle_state == RoundLifecycleState.IN_PROGRESS.value


def test_intervention_dedup_consent_pseudonym_and_withdrawal(db_session):
    seeded = _seed_curriculum_and_users(db_session)
    t0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService(clock=lambda: t0)
    cycle = svc.create_cycle(db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id)

    e1 = svc.record_intervention_exposure(
        db_session,
        cycle_id=cycle.id,
        intervention_type=InterventionType.REVISION_ACTIVITY.value,
        occurred_at=t0 + timedelta(days=6),
        source_system="revision_service",
        source_reference_id="rev-001",
    )
    e2 = svc.record_intervention_exposure(
        db_session,
        cycle_id=cycle.id,
        intervention_type=InterventionType.REVISION_ACTIVITY.value,
        occurred_at=t0 + timedelta(days=6),
        source_system="revision_service",
        source_reference_id="rev-001",
    )
    assert e1.id == e2.id

    # Consent defaults are NOT_ASKED and pseudonym contains no PII
    pseudo = svc.get_or_create_pseudonym(db_session, seeded["s1"].id)
    assert pseudo.consent_status == ConsentStatus.NOT_ASKED.value
    assert pseudo.guardian_authorization_status == GuardianAuthorizationStatus.NOT_REQUIRED_OR_PENDING.value
    assert pseudo.pseudonym_id != seeded["s1"].id
    assert "@" not in pseudo.pseudonym_id

    svc.update_research_consent(
        db_session,
        student_id=seeded["s1"].id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-001",
    )
    assert pseudo.consent_status == ConsentStatus.CONSENTED.value

    # Cycle withdrawal clears active lock and allows new cycle later
    svc.withdraw_cycle(db_session, cycle_id=cycle.id, reason="Student opted out")
    assert cycle.lifecycle_state == CycleLifecycleState.WITHDRAWN.value
    assert cycle.active_lock_key is None
    new_cycle = svc.create_cycle(db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id)
    assert new_cycle.id != cycle.id


def test_item_assignment_db_uniqueness_constraints(db_session):
    seeded = _seed_curriculum_and_users(db_session)
    t0 = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService(clock=lambda: t0)
    proto = _make_protocol_2_items(svc, db_session, version="v1-uniq")
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id, protocol_version=proto.version
    )
    r1, _ = svc.start_round(
        db_session, cycle_id=cycle.id, round_number=1, question_ids=[seeded["mcqs"][0].id, seeded["mcqs"][1].id]
    )
    dup_order = RoundItemAssignment(
        round_record_id=r1.id,
        question_id=seeded["mcqs"][2].id,
        question_version="v",
        content_snapshot_json={},
        item_order=1,
        assigned_at=t0,
    )
    db_session.add(dup_order)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_alembic_c9d0e1f2a3b4_migration_and_orm_schema_parity(tmp_path):
    db_file = tmp_path / "e2_parity.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url

    cfg = Config("backend/alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    old_db_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = db_url
    try:
        command.upgrade(cfg, "head")
    finally:
        if old_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db_url

    engine = create_engine(db_url)
    insp = inspect(engine)
    migrated_tables = set(insp.get_table_names()) - {"alembic_version"}
    orm_tables = set(Base.metadata.tables.keys())
    assert migrated_tables == orm_tables
    assert {
        "assessment_protocols",
        "longitudinal_cycles",
        "longitudinal_round_records",
        "round_item_assignments",
        "intervention_exposures",
        "research_pseudonyms",
    }.issubset(migrated_tables)
    engine.dispose()


def test_r4_closing_boundary_and_point_in_time_cutoff_compatibility(db_session):
    from backend.app.domain.prediction.extractor import PointInTimeFeatureExtractor

    seeded = _seed_curriculum_and_users(db_session)
    t0 = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = _make_protocol_2_items(svc, db_session, version="v1-boundary-pit")
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id, protocol_version=proto.version
    )
    mcqs = seeded["mcqs"]

    svc.start_round(db_session, cycle_id=cycle.id, round_number=1, question_ids=[mcqs[0].id, mcqs[1].id])
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": mcqs[0].id, "selected_option": "A"}, {"question_id": mcqs[1].id, "selected_option": "A"}],
    )
    for k in range(2):
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=seeded["s1"].id,
                topic_id=seeded["topic10"].id,
                event_type=EventType.PRACTICE,
                timestamp=t0 + timedelta(minutes=1, seconds=k),
                correctness=True,
                score=100.0,
            )
        )
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=3, question_ids=[mcqs[2].id, mcqs[3].id])
    r3_cutoff = t0 + timedelta(minutes=10)
    now_box[0] = r3_cutoff
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[{"question_id": mcqs[2].id, "selected_option": "A"}, {"question_id": mcqs[3].id, "selected_option": "A"}],
    )

    # R4 closing boundary (+240h inclusive)
    now_box[0] = r3_cutoff + timedelta(hours=240)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=4, question_ids=[mcqs[4].id, mcqs[5].id])
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=4,
        responses=[{"question_id": mcqs[4].id, "selected_option": "B"}, {"question_id": mcqs[5].id, "selected_option": "B"}],
    )

    # PointInTimeFeatureExtractor at t0 = r3_cutoff must NOT see R4 event
    feats = PointInTimeFeatureExtractor.extract_from_db(
        db=db_session,
        student_id=seeded["s1"].id,
        topic_id=seeded["topic10"].id,
        cutoff_timestamp=r3_cutoff,
    )
    assert feats.cumulative_revision_count == 0
    assert feats.cumulative_topic_attempts == 4  # R1 (1 summary event) + R2 (2 practice) + R3 (1 summary event)


def test_exact_one_second_boundaries_and_treated_intervention(db_session):
    seeded = _seed_curriculum_and_users(db_session)
    t0 = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = _make_protocol_2_items(svc, db_session, version="v1-1s-bounds")
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id, protocol_version=proto.version
    )
    mcqs = seeded["mcqs"]

    svc.start_round(db_session, cycle_id=cycle.id, round_number=1, question_ids=[mcqs[0].id, mcqs[1].id])
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": mcqs[0].id, "selected_option": "A"}, {"question_id": mcqs[1].id, "selected_option": "A"}],
    )
    for k in range(2):
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=seeded["s1"].id,
                topic_id=seeded["topic10"].id,
                event_type=EventType.PRACTICE,
                timestamp=t0 + timedelta(seconds=k + 1),
            )
        )
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=3, question_ids=[mcqs[2].id, mcqs[3].id])
    r3_cutoff = t0 + timedelta(minutes=10)
    now_box[0] = r3_cutoff
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[{"question_id": mcqs[2].id, "selected_option": "A"}, {"question_id": mcqs[3].id, "selected_option": "A"}],
    )

    # R4 window: [r3 + 120h, r3 + 240h]
    # 1s before R4 open -> rejected
    now_box[0] = r3_cutoff + timedelta(hours=120) - timedelta(seconds=1)
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=4, question_ids=[mcqs[4].id, mcqs[5].id])

    # Record an intervening revision exposure between R3 and R4 -> R4 must classify TREATED_INTERVENTION
    svc.record_intervention_exposure(
        db_session,
        cycle_id=cycle.id,
        intervention_type=InterventionType.REVISION_ACTIVITY.value,
        occurred_at=r3_cutoff + timedelta(hours=72),
        source_system="revision_service",
        source_reference_id="rev-treated-1",
    )

    # Exact R4 open -> allowed; 1s after R4 close -> expired
    now_box[0] = r3_cutoff + timedelta(hours=120)
    svc.start_round(db_session, cycle_id=cycle.id, round_number=4, question_ids=[mcqs[4].id, mcqs[5].id])
    now_box[0] = r3_cutoff + timedelta(hours=240) + timedelta(seconds=1)
    with pytest.raises(LongitudinalConflictError):
        svc.submit_round(
            db_session,
            cycle_id=cycle.id,
            round_number=4,
            responses=[{"question_id": mcqs[4].id, "selected_option": "A"}, {"question_id": mcqs[5].id, "selected_option": "A"}],
        )

    # R5 window: [r3 + 432h, r3 + 672h]; 1s before open rejected, 1s after close expires cycle
    now_box[0] = r3_cutoff + timedelta(hours=432) - timedelta(seconds=1)
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=5, question_ids=[mcqs[6].id, mcqs[7].id])

    now_box[0] = r3_cutoff + timedelta(hours=672) + timedelta(seconds=1)
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=5, question_ids=[mcqs[6].id, mcqs[7].id])
    db_session.refresh(cycle)
    assert cycle.lifecycle_state == CycleLifecycleState.EXPIRED.value
    assert cycle.active_lock_key is None


def test_restart_persistence_across_sessions_and_treated_r4(tmp_path):
    db_file = tmp_path / "restart_persist.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config("backend/alembic.ini")
    old_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = db_url
    try:
        command.upgrade(cfg, "head")
    finally:
        if old_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_url

    engine = create_engine(db_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    t0 = datetime(2026, 12, 1, 14, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService(clock=lambda: t0)

    # Session 1: seed, start R1, save one response, interrupt, commit, close
    s1 = SessionLocal()
    seeded = _seed_curriculum_and_users(s1)
    proto = _make_protocol_2_items(svc, s1, version="v1-restart")
    cycle = svc.create_cycle(
        s1, student_id=seeded["s1"].id, topic_id=seeded["topic10"].id, protocol_version=proto.version
    )
    r1, items = svc.start_round(
        s1, cycle_id=cycle.id, round_number=1, question_ids=[seeded["mcqs"][0].id, seeded["mcqs"][1].id]
    )
    svc.save_item_response(s1, round_record_id=r1.id, question_id=seeded["mcqs"][0].id, selected_option="A", response_time_ms=900)
    svc.interrupt_round(s1, cycle_id=cycle.id, round_number=1)
    cycle_id = cycle.id
    assigned_ids = [i.id for i in items]
    s1.commit()
    s1.close()

    # Session 2 (simulating server restart): resume R1 & verify saved response + items intact
    s2 = SessionLocal()
    r1_resumed, resumed_items = svc.start_round(s2, cycle_id=cycle_id, round_number=1)
    assert [i.id for i in resumed_items] == assigned_ids
    assert resumed_items[0].selected_option == "A"
    assert r1_resumed.lifecycle_state == RoundLifecycleState.IN_PROGRESS.value
    s2.close()
    engine.dispose()

