"""
Sprint 8E: Research Dataset Quality, Version-Bound Approval Integrity,
Adversarial Leakage Prevention, Student-Grouped Temporal Splitting, and Training Gate Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

import pytest

from backend.app.domain.enums import (
    EventType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    RevisionCompletionState,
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
from backend.app.domain.prediction.longitudinal_contracts import MODEL_FEATURE_COLUMNS
from backend.app.domain.prediction.longitudinal_pipeline import (
    LongitudinalDatasetDiagnosticsBuilder,
    LongitudinalDatasetExporter,
    LongitudinalDatasetSplitter,
    LongitudinalObservationBuilder,
    ScientificTrainingGate,
    TrainOnlyPreprocessor,
)
from backend.app.models.adaptive_models import LearningEvent, RevisionPlan, TeacherAction
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, TeacherProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import Institution
from backend.app.models.longitudinal_models import ResearchApprovalRecord
from backend.app.services.longitudinal_service import LongitudinalAssessmentService, LongitudinalValidationError


def _seed_8e_env(db_session, *, num_questions: int = 25):
    std = Standard(grade_number=10, name=f"Std 10 8E {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-8E-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Acids and Bases", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="pH Scale", is_active=True)
    db_session.add(top)
    db_session.flush()

    rev_u = User(
        id=str(uuid.uuid4()),
        name="Rev 8E",
        email=f"rev8e_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    t_u = User(
        id=str(uuid.uuid4()),
        name="Tea 8E",
        email=f"tea8e_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.TEACHER,
        is_active=True,
    )
    db_session.add_all([rev_u, t_u])
    db_session.flush()
    tp = TeacherProfile(id=str(uuid.uuid4()), user_id=t_u.id, employee_id=f"EMP8E-{uuid.uuid4().hex[:5]}")
    db_session.add(tp)
    inst = Institution(code=f"INST8E_{uuid.uuid4().hex[:4]}", name="8E Research School", board="NCERT", is_active=True)
    db_session.add(inst)
    db_session.flush()

    now = datetime.now(timezone.utc)
    for i in range(num_questions):
        db_session.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=top.id,
                question_text=f"8E Q{i}: pH indicator test?",
                option_a="Acidic",
                option_b="Basic",
                option_c="Neutral",
                option_d="Amphoteric",
                correct_option=OptionKey(["A", "B", "C", "D"][i % 4]),
                explanation="pH scale.",
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.APPROVED,
                language="en",
                formal_assessment_eligible=True,
                reviewer_id=rev_u.id,
                reviewed_at=now,
            )
        )
    db_session.commit()
    return std, top, rev_u, tp, inst


def _make_student(db_session, std_id: str):
    stu_u = User(
        id=str(uuid.uuid4()),
        name="Stu 8E",
        email=f"stu8e_{uuid.uuid4().hex[:6]}@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(stu_u)
    db_session.flush()
    sp = StudentProfile(id=str(uuid.uuid4()), user_id=stu_u.id, standard_id=std_id)
    db_session.add(sp)
    db_session.flush()
    return stu_u, sp


def test_sprint8e_institution_alone_rejected_and_version_bound_approval_required(db_session):
    std, top, rev_u, _, inst = _seed_8e_env(db_session)
    stu_u, sp = _make_student(db_session, std.id)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")

    # An active Institution record / matching code WITHOUT ResearchApprovalRecord must be REJECTED
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref=inst.code,
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="no matching version-bound ResearchApprovalRecord"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=t0)

    # Pending or wrong-version ResearchApprovalRecord must also be rejected
    rec = ResearchApprovalRecord(
        id=str(uuid.uuid4()),
        approval_ref="IRB-8E-01",
        protocol_version="v0.0-other",
        institution_id=inst.id,
        valid_from=t0 - timedelta(days=1),
        valid_until=t0 + timedelta(days=30),
        verification_status="VERIFIED",
        verified_by_user_id=rev_u.id,
        verified_at=t0,
    )
    db_session.add(rec)
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-8E-01",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="no matching version-bound ResearchApprovalRecord"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=t0)

    # Matching protocol_version but PENDING status -> rejected
    rec_match = ResearchApprovalRecord(
        id=str(uuid.uuid4()),
        approval_ref="IRB-8E-02",
        protocol_version=proto.version,
        institution_id=inst.id,
        valid_from=t0 - timedelta(days=1),
        valid_until=t0 + timedelta(days=30),
        verification_status="PENDING",
        verified_by_user_id=None,
        verified_at=None,
    )
    db_session.add(rec_match)
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-8E-02",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=90),
        approval_expires_at=t0 + timedelta(days=90),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="not VERIFIED and active"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=t0)

    # Verify it -> passes
    rec_match.verification_status = "VERIFIED"
    rec_match.verified_by_user_id = rev_u.id
    rec_match.verified_at = t0
    db_session.commit()
    assert svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=t0).student_id == sp.id


def test_sprint8e_adversarial_leakage_delayed_ingestion_and_assigned_vs_completed_interventions(db_session, tmp_path: Path):
    std, top, rev_u, tp, inst = _seed_8e_env(db_session)
    stu_u, sp = _make_student(db_session, std.id)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")

    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-8E-LEAK",
            protocol_version=proto.version,
            institution_id=inst.id,
            valid_from=t0 - timedelta(days=10),
            valid_until=t0 + timedelta(days=180),
            verification_status="VERIFIED",
            verified_by_user_id=rev_u.id,
            verified_at=t0 - timedelta(days=1),
        )
    )
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-8E-LEAK",
        minor_assent_status="VERIFIED",
        consent_expires_at=t0 + timedelta(days=180),
        approval_expires_at=t0 + timedelta(days=180),
        authorized_protocol_version=proto.version,
        now_utc=t0,
    )
    db_session.commit()

    cycle = svc.create_cycle(db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, require_research_consent=True, now_utc=t0)
    _, r1_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=1, current_user=stu_u, now_utc=t0)
    svc.submit_round(db_session, cycle_id=cycle.id, round_number=1, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r1_items], idempotency_key="l-r1", current_user=stu_u, now_utc=t0 + timedelta(minutes=2))
    for k in range(3):
        db_session.add(LearningEvent(id=str(uuid.uuid4()), student_id=sp.id, topic_id=top.id, event_type=EventType.PRACTICE, correctness=True, timestamp=t0 + timedelta(minutes=5 + k), created_at=t0 + timedelta(minutes=5 + k)))
    db_session.flush()
    svc.complete_r2_practice(db_session, cycle_id=cycle.id, current_user=stu_u, now_utc=t0 + timedelta(minutes=10))

    t_r3 = t0 + timedelta(minutes=20)
    _, r3_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=3, current_user=stu_u, now_utc=t_r3)
    svc.submit_round(db_session, cycle_id=cycle.id, round_number=3, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r3_items], idempotency_key="l-r3", current_user=stu_u, now_utc=t_r3)

    # Adversarial 1: Future event (timestamp > t_r4 > t_r3) & Delayed-ingestion backfill (timestamp < t_r3 BUT created_at > t_r3)
    db_session.add(LearningEvent(id=str(uuid.uuid4()), student_id=sp.id, topic_id=top.id, event_type=EventType.PRACTICE, correctness=False, timestamp=t_r3 + timedelta(hours=200), created_at=t_r3 + timedelta(hours=200)))
    db_session.add(LearningEvent(id=str(uuid.uuid4()), student_id=sp.id, topic_id=top.id, event_type=EventType.PRACTICE, correctness=False, timestamp=t_r3 - timedelta(minutes=3), created_at=t_r3 + timedelta(hours=1)))
    # Adversarial 2: Assigned-only TeacherAction + PENDING RevisionPlan between R3 & R4 must NOT count as enacted treatment
    db_session.add(
        TeacherAction(
            id=str(uuid.uuid4()),
            teacher_id=tp.id,
            student_id=sp.id,
            topic_id=top.id,
            action_type=TeacherActionType.ASSIGN_PRACTICE,
            status="ASSIGNED",
            created_at=t_r3 + timedelta(hours=24),
        )
    )
    db_session.add(
        RevisionPlan(
            id=str(uuid.uuid4()),
            student_id=sp.id,
            topic_id=top.id,
            recommended_revision_at=t_r3 + timedelta(hours=24),
            completion_state=RevisionCompletionState.PENDING,
            created_at=t_r3 + timedelta(hours=24),
            updated_at=t_r3 + timedelta(hours=24),
        )
    )
    db_session.flush()

    t_r4 = t_r3 + timedelta(hours=168)
    _, r4_items = svc.start_round(db_session, cycle_id=cycle.id, round_number=4, current_user=stu_u, now_utc=t_r4)
    svc.submit_round(db_session, cycle_id=cycle.id, round_number=4, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r4_items], idempotency_key="l-r4", current_user=stu_u, now_utc=t_r4)
    db_session.commit()

    obs = LongitudinalObservationBuilder().build_observations(db_session)
    assert len(obs) == 1
    row = obs[0]
    assert tuple(row.model_features.keys()) == MODEL_FEATURE_COLUMNS
    assert len(MODEL_FEATURE_COLUMNS) == 39
    # Only the 3 R2 events with created_at <= t_r3 are included (future & delayed-ingestion created_at > t_r3 events excluded!)
    assert row.model_features["prior_topic_exposures_count"] == 3
    # Assigned-only interventions did NOT contaminate R4 into TREATED_INTERVENTION
    assert row.research_metadata.r4_observation_validity == ObservationValidity.VALID.value

    # Scientific export succeeds with verified ResearchApprovalRecord; synthetic training gate still blocks
    csv_path, manifest_path, manifest = LongitudinalDatasetExporter.export(
        obs, output_dir=tmp_path, source_data_classification="SCIENTIFIC_RESEARCH_DATA"
    )
    assert csv_path.exists() and manifest_path.exists()
    assert manifest.diagnostics.potential_leakage_violations == 0
    assert manifest.diagnostics.invalid_feature_value_count == 0
    assert manifest.diagnostics.scientific_model_training_ready is False


def test_sprint8e_splitter_preprocessor_and_scientific_training_gate(db_session, tmp_path: Path):
    std, top, rev_u, _, inst = _seed_8e_env(db_session, num_questions=25)
    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")
    base_t = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-8E-SPLIT",
            protocol_version=proto.version,
            institution_id=inst.id,
            valid_from=base_t - timedelta(days=5),
            valid_until=base_t + timedelta(days=365),
            verification_status="VERIFIED",
            verified_by_user_id=rev_u.id,
            verified_at=base_t,
        )
    )
    db_session.commit()

    # Create 3 distinct students: S1 & S2 before split_cutoff, S3 after split_cutoff
    for idx, (offset_days, fail_r4) in enumerate([(0, False), (2, True), (30, False)]):
        stu_u, sp = _make_student(db_session, std.id)
        t0 = base_t + timedelta(days=offset_days)
        svc.update_research_consent(
            db_session,
            student_id=sp.id,
            consent_status=ConsentStatus.CONSENTED.value,
            consent_version="v1.0",
            guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
            institutional_approval_ref="IRB-8E-SPLIT",
            minor_assent_status="VERIFIED",
            consent_expires_at=base_t + timedelta(days=365),
            approval_expires_at=base_t + timedelta(days=365),
            authorized_protocol_version=proto.version,
            now_utc=t0,
        )
        c = svc.create_cycle(db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, require_research_consent=True, now_utc=t0)
        _, r1 = svc.start_round(db_session, cycle_id=c.id, round_number=1, current_user=stu_u, now_utc=t0)
        svc.submit_round(db_session, cycle_id=c.id, round_number=1, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r1], idempotency_key=f"s{idx}-r1", current_user=stu_u, now_utc=t0 + timedelta(minutes=1))
        for k in range(3):
            db_session.add(LearningEvent(id=str(uuid.uuid4()), student_id=sp.id, topic_id=top.id, event_type=EventType.PRACTICE, correctness=True, timestamp=t0 + timedelta(minutes=3 + k), created_at=t0 + timedelta(minutes=3 + k)))
        db_session.flush()
        svc.complete_r2_practice(db_session, cycle_id=c.id, current_user=stu_u, now_utc=t0 + timedelta(minutes=10))
        t_r3 = t0 + timedelta(minutes=15)
        _, r3 = svc.start_round(db_session, cycle_id=c.id, round_number=3, current_user=stu_u, now_utc=t_r3)
        svc.submit_round(db_session, cycle_id=c.id, round_number=3, responses=[{"question_id": i.question_id, "selected_option": i.content_snapshot_json["correct_option"]} for i in r3], idempotency_key=f"s{idx}-r3", current_user=stu_u, now_utc=t_r3)
        t_r4 = t_r3 + timedelta(hours=168)
        _, r4 = svc.start_round(db_session, cycle_id=c.id, round_number=4, current_user=stu_u, now_utc=t_r4)
        wrong_opt = lambda co: "B" if co != "B" else "A"
        svc.submit_round(db_session, cycle_id=c.id, round_number=4, responses=[{"question_id": i.question_id, "selected_option": wrong_opt(i.content_snapshot_json["correct_option"]) if fail_r4 else i.content_snapshot_json["correct_option"]} for i in r4], idempotency_key=f"s{idx}-r4", current_user=stu_u, now_utc=t_r4)
    db_session.commit()

    obs = LongitudinalObservationBuilder().build_observations(db_session)
    split_cutoff = base_t + timedelta(days=15)
    train_obs, eval_obs, rep = LongitudinalDatasetSplitter.split_student_grouped_temporal(obs, split_cutoff)
    assert rep.is_valid is True
    assert rep.train_count == 2
    assert rep.eval_count == 1
    assert rep.overlapping_pseudonyms == 0
    assert rep.temporal_cutoff_violations == 0

    prep = TrainOnlyPreprocessor().fit(train_obs)
    train_x = prep.transform(train_obs)
    eval_x = prep.transform(eval_obs)
    assert len(train_x) == 2 and len(eval_x) == 1

    # Synthetic datasets MUST remain blocked from scientific training even with both classes
    gate_syn = ScientificTrainingGate.evaluate(obs, source_data_classification="SYNTHETIC_TEST_FIXTURE")
    assert gate_syn.is_ready is False
    assert "SYNTHETIC_OR_TEST_ONLY_DATASET_BLOCKED" in gate_syn.blockers

    # Without statistical power attestation, training gate remains blocked
    gate_no_power = ScientificTrainingGate.evaluate(obs, source_data_classification="SCIENTIFIC_RESEARCH_DATA", power_justification=None)
    assert gate_no_power.is_ready is False
    assert "STATISTICAL_POWER_JUSTIFICATION_REQUIRED" in gate_no_power.blockers

    # Export under SYNTHETIC_TEST_FIXTURE works, while unapproved scientific export is blocked
    obs[0].governance.institutional_authorization_externally_verified = False
    with pytest.raises(ValueError, match="lack verified ResearchApprovalRecord"):
        LongitudinalDatasetExporter.export(obs, output_dir=tmp_path, source_data_classification="SCIENTIFIC_RESEARCH_DATA")
