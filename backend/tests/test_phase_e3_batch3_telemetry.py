"""Phase E.3 Batch 3 Tests: Learning Telemetry, Intervention Exposure & Cutoff Integrity."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from backend.app.domain.enums import EventType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    GuardianAuthorizationStatus,
    InterventionType,
    ObservationValidity,
    RoundLifecycleState,
)
from backend.app.domain.prediction.extractor import PointInTimeFeatureExtractor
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
from backend.app.models.longitudinal_models import (
    InterventionExposure,
    LongitudinalRoundRecord,
    ResearchApprovalRecord,
    ResearchPseudonym,
)
from backend.app.services.event_recorder import EventRecorderService
from backend.app.services.longitudinal_service import LongitudinalAssessmentService


def _seed_telemetry_fixtures(db):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Class 10")
    db.add(std10)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI10")
    db.add(subj)
    db.flush()
    chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Electricity")
    db.add(chap)
    db.flush()
    topic = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="Ohm Law")
    db.add(topic)
    db.flush()

    u = User(
        id=str(uuid.uuid4()),
        name="Telemetry Student",
        email="tel@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    rev = User(
        id=str(uuid.uuid4()),
        name="Telemetry Reviewer",
        email="tel_rev@example.test",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db.add_all([u, rev])
    db.flush()
    s = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std10.id, preferred_language="en")
    db.add(s)
    db.flush()

    mcqs = []
    now_rev = datetime(2026, 11, 30, 0, 0, 0, tzinfo=timezone.utc)
    for i in range(10):
        q = MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=topic.id,
            question_text=f"Ohm Q{i + 1}",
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
        mcqs.append(q)
    db.commit()
    return {"s": s, "rev": rev, "topic": topic, "mcqs": mcqs}


def _grant_strict_auth(db, student_id: str, verifier_id: str, protocol_version: str, now: datetime) -> None:
    ref = f"IRB-E3T-{protocol_version}"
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


def test_r2_post_r3_interventions_dedup_and_point_in_time_isolation(db_session):
    seeded = _seed_telemetry_fixtures(db_session)
    t0 = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = svc.create_protocol(
        db_session,
        version="v-tel-2",
        name="Telemetry 2",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=2,
        question_selection_policy="STRICT_RESEARCH",
    )
    _grant_strict_auth(db_session, seeded["s"].id, seeded["rev"].id, proto.version, t0)
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s"].id, topic_id=seeded["topic"].id, protocol_version=proto.version
    )
    _, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1)
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r1_items],
    )

    # R2 practice + explanation recorded via EventRecorderService (including idempotent retry)
    now_box[0] = t0 + timedelta(minutes=10)
    ev1 = EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=now_box[0],
        correctness=True,
        score=100.0,
        hint_used=True,
        idempotency_key="r2-p1",
    )
    ev1_retry = EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=now_box[0],
        correctness=True,
        score=100.0,
        hint_used=True,
        idempotency_key="r2-p1",
    )
    assert ev1.id == ev1_retry.id

    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=now_box[0] + timedelta(seconds=30),
        correctness=True,
        score=100.0,
        idempotency_key="r2-p2",
    )
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.LEARN,
        timestamp=now_box[0] + timedelta(seconds=45),
        idempotency_key="r2-learn",
    )
    db_session.flush()

    r2_exposures = db_session.query(InterventionExposure).filter(InterventionExposure.cycle_id == cycle.id).all()
    assert len(r2_exposures) == 3  # no duplicate from r2-p1 retry!

    svc.complete_r2_practice(db_session, cycle_id=cycle.id)
    _, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3)
    r3_cutoff = t0 + timedelta(minutes=30)
    now_box[0] = r3_cutoff
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r3_items],
    )

    # Intervening practice & revision between R3 and R4 via EventRecorderService
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=r3_cutoff + timedelta(hours=48),
        correctness=True,
        score=100.0,
        idempotency_key="post-r3-prac",
    )
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.REVISION,
        timestamp=r3_cutoff + timedelta(hours=72),
        correctness=True,
        score=100.0,
        idempotency_key="post-r3-rev",
    )
    db_session.flush()

    # R4 at +125h observes intervening exposures -> TREATED_INTERVENTION
    now_box[0] = r3_cutoff + timedelta(hours=125)
    _, r4_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=4)
    r4_sub = svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=4,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r4_items],
    )
    assert r4_sub.observation_validity == ObservationValidity.TREATED_INTERVENTION.value
    assert r4_sub.intervening_practice_count == 1
    assert r4_sub.intervening_revision_count == 1

    # Post-R4 feedback event
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.REVIEW,
        timestamp=now_box[0] + timedelta(minutes=2),
        idempotency_key="r4-feedback",
    )
    db_session.flush()
    all_exps = db_session.query(InterventionExposure).filter(InterventionExposure.cycle_id == cycle.id).all()
    assert any(e.intervention_type == InterventionType.ASSESSMENT_FEEDBACK.value for e in all_exps)

    # PointInTimeFeatureExtractor at r3_cutoff excludes post-R3 practice/revision/R4
    feats = PointInTimeFeatureExtractor.extract_from_db(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        cutoff_timestamp=r3_cutoff,
    )
    assert feats.cumulative_revision_count == 0
    assert feats.cumulative_practice_count == 2


def test_interrupted_r4_expiry_records_partial_retrieval_and_rollback_safety(db_session):
    seeded = _seed_telemetry_fixtures(db_session)
    t0 = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = svc.create_protocol(
        db_session,
        version="v-partial-r4",
        name="Partial R4",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=1,
        question_selection_policy="STRICT_RESEARCH",
    )
    _grant_strict_auth(db_session, seeded["s"].id, seeded["rev"].id, proto.version, t0)
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s"].id, topic_id=seeded["topic"].id, protocol_version=proto.version
    )
    _, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1)
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r1_items],
    )
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=t0 + timedelta(seconds=10),
    )
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id)
    _, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3)
    r3_cutoff = t0 + timedelta(minutes=10)
    now_box[0] = r3_cutoff
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r3_items],
    )

    # Student opens R4 at +130h, answers 1 item, gets interrupted, then R4 expires at +250h
    now_box[0] = r3_cutoff + timedelta(hours=130)
    r4, r4_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=4)
    svc.save_item_response(db_session, round_record_id=r4.id, question_id=r4_items[0].question_id, selected_option="A")
    svc.interrupt_round(db_session, cycle_id=cycle.id, round_number=4)
    db_session.commit()

    now_box[0] = r3_cutoff + timedelta(hours=250)
    svc.refresh_cycle_expirations(db_session, cycle.id)
    db_session.commit()

    r4_ref = (
        db_session.query(LongitudinalRoundRecord)
        .filter(LongitudinalRoundRecord.cycle_id == cycle.id, LongitudinalRoundRecord.round_number == 4)
        .first()
    )
    r5_ref = (
        db_session.query(LongitudinalRoundRecord)
        .filter(LongitudinalRoundRecord.cycle_id == cycle.id, LongitudinalRoundRecord.round_number == 5)
        .first()
    )
    assert r4_ref.lifecycle_state == RoundLifecycleState.EXPIRED.value
    assert r4_ref.observation_validity == ObservationValidity.CENSORED_MISSING.value
    assert r4_ref.eligibility_reason_code == "R4_EXPIRED_AFTER_PARTIAL_EXPOSURE"
    assert r5_ref.r4_retrieval_occurred is True

    # Rollback consistency check
    pre_ev_count = db_session.query(LearningEvent).count()
    pre_exp_count = db_session.query(InterventionExposure).count()
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=now_box[0],
        idempotency_key="rollback-me",
        auto_commit=False,
    )
    db_session.rollback()
    assert db_session.query(LearningEvent).count() == pre_ev_count
    assert db_session.query(InterventionExposure).count() == pre_exp_count


def test_never_started_r4_with_preassigned_items_does_not_mark_retrieval(db_session):
    from backend.app.models.longitudinal_models import RoundItemAssignment

    seeded = _seed_telemetry_fixtures(db_session)
    t0 = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    now_box = [t0]
    svc = LongitudinalAssessmentService(clock=lambda: now_box[0])
    proto = svc.create_protocol(
        db_session,
        version="v-never-started-r4",
        name="Never Started R4",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r2_min_practice_attempts=1,
        question_selection_policy="STRICT_RESEARCH",
    )
    _grant_strict_auth(db_session, seeded["s"].id, seeded["rev"].id, proto.version, t0)
    cycle = svc.create_cycle(
        db_session, student_id=seeded["s"].id, topic_id=seeded["topic"].id, protocol_version=proto.version
    )
    _, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1)
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=1,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r1_items],
    )
    EventRecorderService.record_event(
        db=db_session,
        student_id=seeded["s"].id,
        topic_id=seeded["topic"].id,
        event_type=EventType.PRACTICE,
        timestamp=t0 + timedelta(seconds=10),
    )
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id)
    _, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3)
    r3_cutoff = t0 + timedelta(minutes=10)
    now_box[0] = r3_cutoff
    svc.submit_round(
        db_session,
        cycle_id=cycle.id,
        round_number=3,
        responses=[{"question_id": i.question_id, "selected_option": "A"} for i in r3_items],
    )

    # Simulate pre-reserved/unviewed item assignment without starting R4
    r4 = (
        db_session.query(LongitudinalRoundRecord)
        .filter(LongitudinalRoundRecord.cycle_id == cycle.id, LongitudinalRoundRecord.round_number == 4)
        .first()
    )
    db_session.add(
        RoundItemAssignment(
            round_record_id=r4.id,
            question_id=seeded["mcqs"][8].id,
            question_version="v-pre",
            content_snapshot_json={},
            item_order=1,
            assigned_at=r3_cutoff,
        )
    )
    db_session.commit()

    now_box[0] = r3_cutoff + timedelta(hours=250)
    svc.refresh_cycle_expirations(db_session, cycle.id)
    db_session.flush()

    r5 = (
        db_session.query(LongitudinalRoundRecord)
        .filter(LongitudinalRoundRecord.cycle_id == cycle.id, LongitudinalRoundRecord.round_number == 5)
        .first()
    )
    assert r4.lifecycle_state == RoundLifecycleState.EXPIRED.value
    assert r4.eligibility_reason_code == "R4_WINDOW_EXPIRED_MISSED"
    assert r5.r4_retrieval_occurred is False
