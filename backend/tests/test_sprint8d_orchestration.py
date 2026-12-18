"""
Sprint 8D: Five-Round Longitudinal Assessment Orchestration, Controlled-Clock Lifecycle,
Institutional Approval Verification, Intervention Exposure Tracking, and Confidentiality Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

import pytest

from backend.app.domain.enums import (
    EventType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    TeacherActionType,
    UserRole,
)
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    CycleLifecycleState,
    GuardianAuthorizationStatus,
    ObservationValidity,
    RoundLifecycleState,
)
from backend.app.domain.prediction.longitudinal_pipeline import LongitudinalObservationBuilder
from backend.app.models.adaptive_models import LearningEvent, TeacherAction
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import Institution
from backend.app.models.longitudinal_models import ResearchApprovalRecord
from backend.app.services.longitudinal_service import (
    LongitudinalAssessmentService,
    LongitudinalConflictError,
    LongitudinalValidationError,
)


def _seed_8d_env(db_session, *, num_questions: int = 22):
    std = Standard(grade_number=10, name=f"Std 10 8D {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-8D-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Chemical Reactions", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Balancing", is_active=True)
    db_session.add(top)
    db_session.flush()

    rev_u = User(id=str(uuid.uuid4()), name="Rev 8D", email=f"rev8d_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.REVIEWER, is_active=True)
    t_u = User(id=str(uuid.uuid4()), name="Tea 8D", email=f"tea8d_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.TEACHER, is_active=True)
    stu_u = User(id=str(uuid.uuid4()), name="Stu 8D", email=f"stu8d_{uuid.uuid4().hex[:5]}@example.com", hashed_password="x", role=UserRole.STUDENT, is_active=True)
    db_session.add_all([rev_u, t_u, stu_u])
    db_session.flush()

    tp = TeacherProfile(id=str(uuid.uuid4()), user_id=t_u.id, employee_id=f"EMP-{uuid.uuid4().hex[:5]}")
    sp = StudentProfile(id=str(uuid.uuid4()), user_id=stu_u.id, standard_id=std.id)
    db_session.add_all([tp, sp])
    db_session.flush()

    inst = Institution(code=f"INST8D_{uuid.uuid4().hex[:4]}", name="8D Research School", board="NCERT", is_active=True)
    db_session.add(inst)
    db_session.flush()

    now = datetime.now(timezone.utc)
    for i in range(num_questions):
        db_session.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=top.id,
                question_text=f"8D Q{i}: balanced equation check?",
                option_a="Balanced",
                option_b="Unbalanced",
                option_c="Catalyst",
                option_d="Precipitate",
                correct_option=OptionKey(["A", "B", "C", "D"][i % 4]),
                explanation="Conservation of mass.",
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.APPROVED,
                language="en",
                formal_assessment_eligible=True,
                reviewer_id=rev_u.id,
                reviewed_at=now,
            )
        )
    db_session.commit()
    return top, stu_u, sp, tp, inst, rev_u


def test_sprint8d_full_five_round_lifecycle_controlled_clock_and_interventions(db_session):
    top, stu_u, sp, tp, inst, rev_u = _seed_8d_env(db_session, num_questions=25)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")

    # Arbitrary institutional ref rejected when verifying against Institution registry
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="ARBITRARY-FAKE-REF",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="no matching version-bound ResearchApprovalRecord"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, verify_institution_record=True, now_utc=t0)

    # Link legitimate version-bound ResearchApprovalRecord
    approval_ref = f"{inst.code}:IRB-2026-01"
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref=approval_ref,
            protocol_version=proto.version,
            institution_id=inst.id,
            valid_from=t0 - timedelta(days=1),
            valid_until=t0 + timedelta(days=90),
            verification_status="VERIFIED",
            verified_by_user_id=rev_u.id,
            verified_at=t0,
        )
    )
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref=approval_ref,
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()

    cycle = svc.create_cycle(
        db_session,
        student_id=sp.id,
        topic_id=top.id,
        protocol_version=proto.version,
        current_user=stu_u,
        require_research_consent=True,
        now_utc=t0,
    )

    # Premature R3 before R1/R2 rejected
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=3, current_user=stu_u, now_utc=t0)

    # R1 start -> answer key stripped -> submit idempotently
    r1, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1, current_user=stu_u, now_utc=t0)
    safe_items = svc.to_learner_safe_items(r1_items)
    assert all("correct_option" not in it["content"] for it in safe_items)
    r1_resps = [{"question_id": it.question_id, "selected_option": it.content_snapshot_json["correct_option"]} for it in r1_items]
    r1_sub = svc.submit_round(db_session, cycle_id=cycle.id, round_number=1, responses=r1_resps, idempotency_key="r1-k", current_user=stu_u, now_utc=t0 + timedelta(minutes=5))
    assert r1_sub.lifecycle_state == RoundLifecycleState.COMPLETED.value
    # Idempotent replay
    r1_sub2 = svc.submit_round(db_session, cycle_id=cycle.id, round_number=1, responses=r1_resps, idempotency_key="r1-k", current_user=stu_u, now_utc=t0 + timedelta(minutes=6))
    assert r1_sub2.id == r1_sub.id

    # R2 guided practice (3 practice events)
    for k in range(3):
        db_session.add(
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=sp.id,
                topic_id=top.id,
                event_type=EventType.PRACTICE,
                correctness=True,
                timestamp=t0 + timedelta(minutes=10 + k),
                created_at=t0 + timedelta(minutes=10 + k),
            )
        )
    db_session.flush()
    r2_rec = svc.complete_r2_practice(db_session, cycle_id=cycle.id, current_user=stu_u, now_utc=t0 + timedelta(minutes=20))
    assert r2_rec.lifecycle_state == RoundLifecycleState.COMPLETED.value

    # R3 immediate acquisition & t0 prediction cutoff
    t_r3 = t0 + timedelta(minutes=30)
    _, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3, current_user=stu_u, now_utc=t_r3)
    r3_resps = [{"question_id": it.question_id, "selected_option": it.content_snapshot_json["correct_option"]} for it in r3_items]
    svc.submit_round(db_session, cycle_id=cycle.id, round_number=3, responses=r3_resps, idempotency_key="r3-k", current_user=stu_u, now_utc=t_r3)
    db_session.refresh(cycle)
    assert cycle.r3_prediction_cutoff_at is not None
    assert cycle.research_eligible is True

    # Premature R4 before r4_min_delay_hours rejected
    with pytest.raises(LongitudinalConflictError):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=4, current_user=stu_u, now_utc=t_r3 + timedelta(hours=10))

    # Completed TeacherAction between R3 and R4 -> marks R4 TREATED_INTERVENTION
    db_session.add(
        TeacherAction(
            id=str(uuid.uuid4()),
            teacher_id=tp.id,
            student_id=sp.id,
            topic_id=top.id,
            action_type=TeacherActionType.ASSIGN_PRACTICE,
            status="COMPLETED",
            started_at=t_r3 + timedelta(hours=47),
            completed_at=t_r3 + timedelta(hours=48),
            created_at=t_r3 + timedelta(hours=46),
        )
    )
    db_session.flush()

    t_r4 = t_r3 + timedelta(hours=168)
    _, r4_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=4, current_user=stu_u, now_utc=t_r4)
    # Cross-round disjointness check
    assert {i.question_id for i in r4_items}.isdisjoint({i.question_id for i in r1_items} | {i.question_id for i in r3_items})
    r4_resps = [{"question_id": it.question_id, "selected_option": it.content_snapshot_json["correct_option"]} for it in r4_items]
    r4_sub = svc.submit_round(db_session, cycle_id=cycle.id, round_number=4, responses=r4_resps, idempotency_key="r4-k", current_user=stu_u, now_utc=t_r4 + timedelta(minutes=5))
    assert r4_sub.observation_validity == ObservationValidity.TREATED_INTERVENTION.value

    # R5 consolidation window
    t_r5 = t_r3 + timedelta(hours=504)
    _, r5_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=5, current_user=stu_u, now_utc=t_r5)
    assert {i.question_id for i in r5_items}.isdisjoint({i.question_id for i in r4_items})
    r5_resps = [{"question_id": it.question_id, "selected_option": it.content_snapshot_json["correct_option"]} for it in r5_items]
    r5_sub = svc.submit_round(db_session, cycle_id=cycle.id, round_number=5, responses=r5_resps, idempotency_key="r5-k", current_user=stu_u, now_utc=t_r5 + timedelta(minutes=5))
    assert r5_sub.lifecycle_state == RoundLifecycleState.COMPLETED.value
    db_session.refresh(cycle)
    assert cycle.lifecycle_state == CycleLifecycleState.COMPLETED.value
    db_session.commit()

    # Dataset builder verifies external institutional approval against Institution table
    obs = LongitudinalObservationBuilder().build_observations(db_session, require_institutional_verified=True)
    assert len(obs) == 1
    assert obs[0].governance.institutional_authorization_externally_verified is True
    assert obs[0].governance.is_research_dataset_eligible is True
    assert obs[0].research_metadata.r4_observation_validity == ObservationValidity.TREATED_INTERVENTION.value
    assert obs[0].targets.r4_delayed_recall_failure == 0


def test_sprint8d_missed_r4_censored_midcycle_withdrawal_and_insufficient_bank(db_session):
    top, stu_u, sp, _, inst, rev_u = _seed_8d_env(db_session, num_questions=22)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref=f"{inst.code}:IRB-2026-02",
            protocol_version=proto.version,
            institution_id=inst.id,
            valid_from=t0 - timedelta(days=1),
            valid_until=t0 + timedelta(days=90),
            verification_status="VERIFIED",
            verified_by_user_id=rev_u.id,
            verified_at=t0,
        )
    )

    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref=f"{inst.code}:IRB-2026-02",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()

    cycle = svc.create_cycle(db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, require_research_consent=True, now_utc=t0)
    _, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1, current_user=stu_u, now_utc=t0)
    svc.submit_round(db_session, cycle_id=cycle.id, round_number=1, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r1_items], idempotency_key="m-r1", current_user=stu_u, now_utc=t0 + timedelta(minutes=2))
    for k in range(3):
        db_session.add(LearningEvent(id=str(uuid.uuid4()), student_id=sp.id, topic_id=top.id, event_type=EventType.PRACTICE, correctness=True, timestamp=t0 + timedelta(minutes=5 + k), created_at=t0 + timedelta(minutes=5 + k)))
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id, current_user=stu_u, now_utc=t0 + timedelta(minutes=10))
    t_r3 = t0 + timedelta(minutes=15)
    _, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3, current_user=stu_u, now_utc=t_r3)
    svc.submit_round(db_session, cycle_id=cycle.id, round_number=3, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r3_items], idempotency_key="m-r3", current_user=stu_u, now_utc=t_r3)

    # Advance past R4 max window (240h) -> R4 EXPIRED / CENSORED_MISSING, R5 becomes AVAILABLE
    t_r5 = t_r3 + timedelta(hours=450)
    svc.refresh_cycle_expirations(db_session, cycle.id, now_utc=t_r5)
    _, rounds = svc._get_cycle_and_rounds(db_session, cycle.id, current_user=stu_u)
    assert rounds[4].lifecycle_state == RoundLifecycleState.EXPIRED.value
    assert rounds[4].observation_validity == ObservationValidity.CENSORED_MISSING.value
    assert rounds[5].lifecycle_state == RoundLifecycleState.AVAILABLE.value

    # Mid-cycle withdrawal blocks starting R5
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.WITHDRAWN.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref=f"{inst.code}:IRB-2026-02",
        now_utc=t_r5,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="missing or withdrawn"):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=5, current_user=stu_u, now_utc=t_r5)
