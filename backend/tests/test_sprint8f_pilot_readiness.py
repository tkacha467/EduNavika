"""
Sprint 8F: Scientific Pilot Readiness, Integrity Preflight,
and Integrated TEST_ONLY Research Lifecycle Validation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

import pytest

from backend.app.domain.enums import EventType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    CycleLifecycleState,
    GuardianAuthorizationStatus,
    ObservationValidity,
)
from backend.app.domain.prediction.longitudinal_contracts import StatisticalPowerJustification
from backend.app.domain.prediction.longitudinal_pipeline import (
    LongitudinalDatasetDiagnosticsBuilder,
    LongitudinalDatasetSplitter,
    LongitudinalObservationBuilder,
    ScientificTrainingGate,
)
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.longitudinal_models import ResearchApprovalRecord, ResearchPseudonym
from backend.app.services.longitudinal_service import LongitudinalAssessmentService, LongitudinalValidationError
from backend.app.services.research_pilot_readiness_service import ResearchPilotReadinessService


def _seed_8f_env(db_session, *, approved_count: int = 25):
    std = Standard(grade_number=10, name=f"Std 10 8F {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-8F-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Metals and Non-metals", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Reactivity Series", is_active=True)
    db_session.add(top)
    db_session.flush()

    rev_u = User(
        id=str(uuid.uuid4()),
        name="Rev 8F",
        email=f"rev8f_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    stu_u = User(
        id=str(uuid.uuid4()),
        name="Stu 8F",
        email=f"stu8f_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([rev_u, stu_u])
    db_session.flush()
    sp = StudentProfile(id=str(uuid.uuid4()), user_id=stu_u.id, standard_id=std.id)
    db_session.add(sp)
    db_session.flush()

    now = datetime.now(timezone.utc)
    for i in range(approved_count):
        db_session.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=top.id,
                question_text=f"8F Q{i}: reactivity order?",
                option_a="Potassium",
                option_b="Copper",
                option_c="Gold",
                option_d="Silver",
                correct_option=OptionKey(["A", "B", "C", "D"][i % 4]),
                explanation="Reactivity series.",
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.APPROVED,
                language="en",
                formal_assessment_eligible=True,
                reviewer_id=rev_u.id,
                reviewed_at=now,
            )
        )
    db_session.commit()
    return std, top, rev_u, stu_u, sp


def test_sprint8f_verifier_role_and_missing_pseudonym_enforced_unconditionally(db_session):
    _, top, rev_u, stu_u, sp = _seed_8f_env(db_session)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")

    # 1. Missing ResearchPseudonym rejected at create_cycle even if require_research_consent=False
    with pytest.raises(LongitudinalValidationError, match="missing or withdrawn"):
        svc.create_cycle(
            db_session,
            student_id=sp.id,
            topic_id=top.id,
            protocol_version=proto.version,
            current_user=stu_u,
            require_research_consent=False,
            now_utc=t0,
        )

    # 2. Approval verified by a STUDENT (unauthorized verifier role) must be rejected
    bad_app = ResearchApprovalRecord(
        id=str(uuid.uuid4()),
        approval_ref="IRB-8F-BAD-VERIFIER",
        protocol_version=proto.version,
        valid_from=t0 - timedelta(days=1),
        valid_until=t0 + timedelta(days=90),
        verification_status="VERIFIED",
        verified_by_user_id=stu_u.id,
        verified_at=t0,
    )
    db_session.add(bad_app)
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-8F-BAD-VERIFIER",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="not VERIFIED and active"):
        svc.create_cycle(
            db_session,
            student_id=sp.id,
            topic_id=top.id,
            protocol_version=proto.version,
            current_user=stu_u,
            now_utc=t0,
        )

    # 3. Valid REVIEWER verifier succeeds, then deleting ResearchPseudonym blocks start_round
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-8F-VALID",
            protocol_version=proto.version,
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
        institutional_approval_ref="IRB-8F-VALID",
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
        now_utc=t0,
    )
    db_session.query(ResearchPseudonym).filter(ResearchPseudonym.student_id == sp.id).delete()
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="missing or withdrawn"):
        svc.start_round(db_session, cycle_id=cycle.id, round_number=1, current_user=stu_u, now_utc=t0)


def test_sprint8f_integrated_test_only_r1_to_r5_lifecycle_and_power_gate(db_session):
    _, top, rev_u, stu_u, sp = _seed_8f_env(db_session, approved_count=25)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")

    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-8F-INT",
            protocol_version=proto.version,
            valid_from=t0 - timedelta(days=1),
            valid_until=t0 + timedelta(days=180),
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
        institutional_approval_ref="IRB-8F-INT",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=180),
        approval_expires_at=t0 + timedelta(days=180),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()

    # Complete R1 -> R2 -> R3 -> R4 -> R5
    c = svc.create_cycle(db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, now_utc=t0)
    _, r1 = svc.start_round(db_session, cycle_id=c.id, round_number=1, current_user=stu_u, now_utc=t0)
    svc.submit_round(db_session, cycle_id=c.id, round_number=1, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r1], idempotency_key="8f-r1", current_user=stu_u, now_utc=t0 + timedelta(minutes=2))
    for k in range(3):
        db_session.add(LearningEvent(id=str(uuid.uuid4()), student_id=sp.id, topic_id=top.id, event_type=EventType.PRACTICE, correctness=True, timestamp=t0 + timedelta(minutes=4 + k), created_at=t0 + timedelta(minutes=4 + k)))
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=c.id, current_user=stu_u, now_utc=t0 + timedelta(minutes=10))
    t_r3 = t0 + timedelta(minutes=15)
    _, r3 = svc.start_round(db_session, cycle_id=c.id, round_number=3, current_user=stu_u, now_utc=t_r3)
    svc.submit_round(db_session, cycle_id=c.id, round_number=3, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r3], idempotency_key="8f-r3", current_user=stu_u, now_utc=t_r3)
    t_r4 = t_r3 + timedelta(hours=168)
    _, r4 = svc.start_round(db_session, cycle_id=c.id, round_number=4, current_user=stu_u, now_utc=t_r4)
    svc.submit_round(db_session, cycle_id=c.id, round_number=4, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r4], idempotency_key="8f-r4", current_user=stu_u, now_utc=t_r4)
    t_r5 = t_r3 + timedelta(hours=proto.r5_target_delay_hours)
    _, r5 = svc.start_round(db_session, cycle_id=c.id, round_number=5, current_user=stu_u, now_utc=t_r5)
    svc.submit_round(db_session, cycle_id=c.id, round_number=5, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r5], idempotency_key="8f-r5", current_user=stu_u, now_utc=t_r5)
    db_session.commit()
    db_session.refresh(c)
    assert c.lifecycle_state == CycleLifecycleState.COMPLETED.value

    obs = LongitudinalObservationBuilder().build_observations(db_session)
    assert len(obs) == 1
    assert obs[0].research_metadata.r4_observation_validity == ObservationValidity.VALID.value

    # Diagnostics + PowerJustification gate blocks synthetic fixtures even with justification
    just = StatisticalPowerJustification(
        study_design_id="pilot-v1",
        expected_outcome_prevalence=0.25,
        predictor_parameter_count=1,
        min_events_per_predictor=10.0,
        required_observed_events=1,
        required_distinct_learners=1,
        justified_by="Sprint 8F Design",
    )
    gate_syn = ScientificTrainingGate.evaluate(obs, source_data_classification="SYNTHETIC_TEST_FIXTURE", power_justification=just)
    assert gate_syn.is_ready is False
    assert "SYNTHETIC_OR_TEST_ONLY_DATASET_BLOCKED" in gate_syn.blockers

    diag = LongitudinalDatasetDiagnosticsBuilder.compute(obs, source_data_classification="SCIENTIFIC_RESEARCH_DATA", power_justification=just)
    assert diag.scientific_model_training_ready is False
    assert "INSUFFICIENT_STATISTICAL_POWER_FOR_JUSTIFIED_DESIGN" in diag.readiness_blockers

    # Splitter keeps single-student partition clean
    tr, ev, rep = LongitudinalDatasetSplitter.split_student_grouped_temporal(obs, t_r4 + timedelta(hours=1))
    assert rep.is_valid is True and len(tr) == 1 and len(ev) == 0

    # Readiness report separates software infra vs NOT_READY training & question bank
    readiness = ResearchPilotReadinessService(db_session).get_pilot_readiness_report()
    assert readiness["readiness_matrix"]["research_software_infrastructure"] == "IMPLEMENTED_AND_VALIDATED"
    assert readiness["readiness_matrix"]["scientific_ml_training"] == "NOT_READY"
    assert readiness["research_participation"]["verified_research_approvals"] == 1
