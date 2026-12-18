"""Phase F Tests: Research Dataset Engineering, Target Validation & Leakage-Free Feature Extraction."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import uuid

from backend.app.domain.enums import (
    EventType,
    OptionKey,
    QuestionDifficulty,
    QuestionStatus,
    UserRole,
)
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    GuardianAuthorizationStatus,
    ObservationValidity,
    RoundLifecycleState,
)
from backend.app.domain.prediction.longitudinal_contracts import MODEL_FEATURE_COLUMNS
from backend.app.domain.prediction.longitudinal_pipeline import (
    LongitudinalDatasetDiagnosticsBuilder,
    LongitudinalDatasetExporter,
    LongitudinalObservationBuilder,
    LongitudinalPartitionValidator,
)
from backend.app.models import (
    Chapter,
    MCQQuestion,
    Standard,
    StudentProfile,
    Subject,
    Topic,
    User,
)
from backend.app.models.adaptive_models import ForgettingSignal, LearningEvent, TopicPerformance
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    LongitudinalCycle,
    LongitudinalRoundRecord,
    ResearchApprovalRecord,
    ResearchPseudonym,
    RoundItemAssignment,
)


def _seed_base_domain(db):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Class 10")
    db.add(std10)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science", code="SCI10")
    db.add(subj)
    db.flush()
    chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Motion")
    db.add(chap)
    db.flush()
    topic = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="Laws of Motion")
    db.add(topic)
    db.flush()

    reviewer = User(
        id=str(uuid.uuid4()),
        name="Reviewer",
        email=f"rev-{uuid.uuid4().hex[:6]}@example.test",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db.add(reviewer)
    db.flush()

    proto_strict = AssessmentProtocol(
        id=str(uuid.uuid4()),
        version="v1.0-strict-test",
        name="Strict Research Test",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r4_min_delay_hours=24,
        r4_target_delay_hours=48,
        r4_max_delay_hours=72,
        r5_min_delay_hours=120,
        r5_target_delay_hours=168,
        r5_max_delay_hours=240,
        question_selection_policy="STRICT_RESEARCH",
        config_digest=uuid.uuid4().hex,
    )
    proto_practice = AssessmentProtocol(
        id=str(uuid.uuid4()),
        version="v1.0-practice-test",
        name="Learning Practice Test",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        r4_min_delay_hours=24,
        r4_target_delay_hours=48,
        r4_max_delay_hours=72,
        r5_min_delay_hours=120,
        r5_target_delay_hours=168,
        r5_max_delay_hours=240,
        question_selection_policy="LEARNING_PRACTICE",
        config_digest=uuid.uuid4().hex,
    )
    db.add_all([proto_strict, proto_practice])
    db.flush()

    questions = []
    for i in range(6):
        q = MCQQuestion(
            id=str(uuid.uuid4()),
            topic_id=topic.id,
            question_text=f"Formal Motion Q{i + 1}",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            correct_option=OptionKey.A,
            difficulty=QuestionDifficulty.MEDIUM,
            status=QuestionStatus.PUBLISHED,
            language="en",
            formal_assessment_eligible=True,
            reviewer_id=reviewer.id,
            reviewed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        db.add(q)
        questions.append(q)
    db.commit()
    return {
        "std10": std10,
        "topic": topic,
        "reviewer": reviewer,
        "proto_strict": proto_strict,
        "proto_practice": proto_practice,
        "questions": questions,
    }


def _create_student_cycle(
    db,
    *,
    base,
    pseudonym_id: str,
    t0: datetime,
    consent_status: str = ConsentStatus.CONSENTED.value,
    guardian_status: str = GuardianAuthorizationStatus.VERIFIED.value,
    approval_ref: str | None = "IRB-2026-001",
    protocol: AssessmentProtocol | None = None,
    cycle_state: str = "R4_COMPLETED",
    research_eligible: bool = True,
    r3_score: float = 0.80,
    r4_state: str | None = RoundLifecycleState.COMPLETED.value,
    r4_validity: str | None = ObservationValidity.VALID.value,
    r4_score: float | None = 0.50,
    r4_delay_hours: float | None = 48.0,
    r5_state: str | None = None,
    r5_validity: str | None = None,
    r5_score: float | None = None,
    formal_question: MCQQuestion | None = None,
):
    u = User(
        id=str(uuid.uuid4()),
        name=f"Student {pseudonym_id}",
        email=f"{pseudonym_id}-{uuid.uuid4().hex[:6]}@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add(u)
    db.flush()
    s = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=base["std10"].id, preferred_language="en")
    db.add(s)
    db.flush()

    pseudo = ResearchPseudonym(
        id=str(uuid.uuid4()),
        student_id=s.id,
        pseudonym_id=pseudonym_id,
        consent_status=consent_status,
        consent_version="v1.0",
        consented_at=t0 - timedelta(days=5) if consent_status == ConsentStatus.CONSENTED.value else None,
        guardian_authorization_status=guardian_status,
        institutional_approval_ref=approval_ref,
    )
    db.add(pseudo)

    proto = protocol or base["proto_strict"]
    if approval_ref:
        existing_app = (
            db.query(ResearchApprovalRecord)
            .filter(
                ResearchApprovalRecord.approval_ref == approval_ref,
                ResearchApprovalRecord.protocol_version == proto.version,
            )
            .first()
        )
        if not existing_app:
            now_app = datetime.now(timezone.utc)
            db.add(
                ResearchApprovalRecord(
                    id=str(uuid.uuid4()),
                    approval_ref=approval_ref,
                    protocol_version=proto.version,
                    valid_from=now_app - timedelta(days=365),
                    valid_until=now_app + timedelta(days=365),
                    verification_status="VERIFIED",
                    verified_by_user_id=base["reviewer"].id,
                    verified_at=now_app,
                )
            )
            db.flush()
    cycle = LongitudinalCycle(
        id=str(uuid.uuid4()),
        student_id=s.id,
        topic_id=base["topic"].id,
        protocol_id=proto.id,
        lifecycle_state=cycle_state,
        r3_prediction_cutoff_at=t0,
        research_eligible=research_eligible,
        started_at=t0 - timedelta(hours=2),
    )
    db.add(cycle)
    db.flush()

    q_used = formal_question or base["questions"][0]

    r1 = LongitudinalRoundRecord(
        id=str(uuid.uuid4()),
        cycle_id=cycle.id,
        round_number=1,
        round_type="DIAGNOSTIC",
        lifecycle_state=RoundLifecycleState.COMPLETED.value,
        normalized_score=0.40,
        outcome_available=True,
        submitted_at=t0 - timedelta(hours=1),
        observation_validity=ObservationValidity.VALID.value,
    )
    r2 = LongitudinalRoundRecord(
        id=str(uuid.uuid4()),
        cycle_id=cycle.id,
        round_number=2,
        round_type="LEARNING_PRACTICE",
        lifecycle_state=RoundLifecycleState.COMPLETED.value,
        active_practice_duration_seconds=320,
        submitted_at=t0 - timedelta(minutes=30),
        observation_validity=ObservationValidity.VALID.value,
    )
    r3 = LongitudinalRoundRecord(
        id=str(uuid.uuid4()),
        cycle_id=cycle.id,
        round_number=3,
        round_type="IMMEDIATE_MASTERY",
        lifecycle_state=RoundLifecycleState.COMPLETED.value,
        normalized_score=r3_score,
        outcome_available=True,
        submitted_at=t0,
        observation_validity=ObservationValidity.VALID.value,
    )
    db.add_all([r1, r2, r3])
    db.flush()

    for rr in (r1, r3):
        db.add(
            RoundItemAssignment(
                id=str(uuid.uuid4()),
                round_record_id=rr.id,
                question_id=q_used.id,
                question_version=1,
                assigned_at=t0,
                item_order=1,
                prior_exposure_count=0,
                content_snapshot_json={"difficulty_metadata": "MEDIUM"},
            )
        )

    if r4_state is not None:
        r4_avail = r4_score is not None and r4_state == RoundLifecycleState.COMPLETED.value
        r4 = LongitudinalRoundRecord(
            id=str(uuid.uuid4()),
            cycle_id=cycle.id,
            round_number=4,
            round_type="DELAYED_RETENTION",
            lifecycle_state=r4_state,
            normalized_score=r4_score,
            outcome_available=r4_avail,
            available_at=t0 + timedelta(hours=24),
            expires_at=t0 + timedelta(hours=72),
            submitted_at=(t0 + timedelta(hours=r4_delay_hours)) if (r4_avail and r4_delay_hours is not None) else None,
            actual_delay_hours=r4_delay_hours,
            observation_validity=r4_validity or ObservationValidity.PENDING.value,
        )
        db.add(r4)
        db.flush()
        db.add(
            RoundItemAssignment(
                id=str(uuid.uuid4()),
                round_record_id=r4.id,
                question_id=q_used.id,
                question_version=1,
                assigned_at=t0,
                item_order=1,
                prior_exposure_count=0,
                content_snapshot_json={"difficulty_metadata": "MEDIUM"},
            )
        )

    if r5_state is not None:
        r5_avail = r5_score is not None and r5_state == RoundLifecycleState.COMPLETED.value
        r5 = LongitudinalRoundRecord(
            id=str(uuid.uuid4()),
            cycle_id=cycle.id,
            round_number=5,
            round_type="FINAL_CONSOLIDATION",
            lifecycle_state=r5_state,
            normalized_score=r5_score,
            outcome_available=r5_avail,
            submitted_at=(t0 + timedelta(hours=168)) if r5_avail else None,
            observation_validity=r5_validity or ObservationValidity.PENDING.value,
            r4_retrieval_occurred=(r4_state == RoundLifecycleState.COMPLETED.value),
        )
        db.add(r5)
        db.flush()
        db.add(
            RoundItemAssignment(
                id=str(uuid.uuid4()),
                round_record_id=r5.id,
                question_id=q_used.id,
                question_version=1,
                assigned_at=t0,
                item_order=1,
                prior_exposure_count=0,
                content_snapshot_json={"difficulty_metadata": "MEDIUM"},
            )
        )

    db.commit()
    return s, cycle


# ---------------------------------------------------------------------------
# Batch 1: Observation & Target Construction + Eligibility
# ---------------------------------------------------------------------------


def test_observation_targets_and_eligibility_rules(db_session):
    base = _seed_base_domain(db_session)
    t0 = datetime(2026, 2, 10, 12, 0, tzinfo=timezone.utc)

    # 1. Valid recall failure (R4 = 0.50 < 0.60) -> target 1
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-FAIL",
        t0=t0,
        r3_score=0.90,
        r4_score=0.50,
    )
    # 2. Valid retention success (R4 = 0.80 >= 0.60) -> target 0
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-PASS",
        t0=t0 + timedelta(hours=1),
        r3_score=0.80,
        r4_score=0.80,
    )
    # 3. Missing/Expired R4 -> target MUST stay None (never 1 or 0.0), R5 kept separate
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-EXPIRED-R4",
        t0=t0 + timedelta(hours=2),
        r4_state=RoundLifecycleState.EXPIRED.value,
        r4_validity=ObservationValidity.CENSORED_MISSING.value,
        r4_score=None,
        r4_delay_hours=None,
        r5_state=RoundLifecycleState.COMPLETED.value,
        r5_validity=ObservationValidity.VALID.value,
        r5_score=0.70,
    )
    # 4. Insufficient acquisition (research_eligible=False) -> excluded
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-LOW-ACQ",
        t0=t0 + timedelta(hours=3),
        research_eligible=False,
        r3_score=0.40,
        r4_score=0.40,
    )
    # 5. Withdrawn cycle -> excluded
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-WITHDRAWN",
        t0=t0 + timedelta(hours=4),
        consent_status=ConsentStatus.WITHDRAWN.value,
        cycle_state="WITHDRAWN",
        r4_score=0.50,
    )
    # 6. LEARNING_PRACTICE protocol -> excluded
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-PRACTICE",
        t0=t0 + timedelta(hours=5),
        protocol=base["proto_practice"],
        r4_score=0.50,
    )
    # 7. Unreviewed question (missing reviewer_id / reviewed_at) -> excluded
    unreviewed_q = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=base["topic"].id,
        question_text="Unreviewed Q",
        option_a="A",
        option_b="B",
        option_c="C",
        option_d="D",
        correct_option=OptionKey.A,
        status=QuestionStatus.PUBLISHED,
        language="en",
        formal_assessment_eligible=True,
        reviewer_id=None,
        reviewed_at=None,
    )
    db_session.add(unreviewed_q)
    db_session.commit()
    _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-UNREV-ITEM",
        t0=t0 + timedelta(hours=6),
        formal_question=unreviewed_q,
        r4_score=0.50,
    )

    obs = LongitudinalObservationBuilder().build_observations(db_session)
    by_pid = {o.grouping.pseudonym_id: o for o in obs}

    assert by_pid["SUBJ-FAIL"].governance.is_research_dataset_eligible is True
    assert by_pid["SUBJ-FAIL"].targets.r4_delayed_recall_failure == 1
    assert by_pid["SUBJ-FAIL"].targets.r4_score_delta_from_r3 == 0.40

    assert by_pid["SUBJ-PASS"].governance.is_research_dataset_eligible is True
    assert by_pid["SUBJ-PASS"].targets.r4_delayed_recall_failure == 0
    assert by_pid["SUBJ-PASS"].targets.r4_score_delta_from_r3 == 0.0

    # Expired R4 must never coerce to failure=1 or score=0.0
    exp = by_pid["SUBJ-EXPIRED-R4"]
    assert exp.targets.r4_delayed_recall_failure is None
    assert exp.targets.r4_continuous_score is None
    assert exp.research_metadata.outcome_status_classification == "MISSING_DELAYED_ASSESSMENT"
    assert exp.targets.r5_continuous_score == 0.70
    assert exp.targets.r5_consolidation_failure == 0

    assert by_pid["SUBJ-LOW-ACQ"].governance.is_research_dataset_eligible is False
    assert "INSUFFICIENT_R3_INITIAL_ACQUISITION" in by_pid["SUBJ-LOW-ACQ"].research_metadata.dataset_eligibility_reason_codes
    assert by_pid["SUBJ-WITHDRAWN"].governance.is_research_dataset_eligible is False
    assert by_pid["SUBJ-PRACTICE"].governance.is_research_dataset_eligible is False
    assert by_pid["SUBJ-UNREV-ITEM"].governance.is_research_dataset_eligible is False


def test_empty_database_diagnostics_safely_reports_not_ready(db_session):
    obs = LongitudinalObservationBuilder().build_observations(db_session)
    assert obs == []
    diag = LongitudinalDatasetDiagnosticsBuilder.compute(obs)
    assert diag.total_candidate_observations == 0
    assert diag.scientific_model_training_ready is False
    assert "ZERO_OBSERVED_ELIGIBLE_R4_TARGETS" in diag.readiness_blockers


# ---------------------------------------------------------------------------
# Batch 2: Point-in-Time Feature Extraction & Leakage Verification
# ---------------------------------------------------------------------------


def test_point_in_time_feature_extraction_excludes_post_t0_backfill_and_mutable_tables(db_session):
    base = _seed_base_domain(db_session)
    t0 = datetime(2026, 2, 15, 10, 0, tzinfo=timezone.utc)
    student, _ = _create_student_cycle(
        db_session,
        base=base,
        pseudonym_id="SUBJ-LEAK",
        t0=t0,
        r3_score=0.80,
        r4_score=0.40,
        r4_delay_hours=50.0,
    )

    # Pre-t0 events (including exact t0 boundary) -> MUST be included
    db_session.add_all(
        [
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=student.id,
                topic_id=base["topic"].id,
                event_type=EventType.PRACTICE,
                correctness=True,
                response_time_ms=2000,
                hint_used=False,
                timestamp=t0 - timedelta(hours=4),
                created_at=t0 - timedelta(hours=4),
            ),
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=student.id,
                topic_id=base["topic"].id,
                event_type=EventType.PRACTICE,
                correctness=False,
                response_time_ms=4000,
                hint_used=True,
                timestamp=t0,
                created_at=t0,
            ),
            # Post-t0 event -> MUST be excluded
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=student.id,
                topic_id=base["topic"].id,
                event_type=EventType.REVISION,
                correctness=True,
                response_time_ms=1000,
                timestamp=t0 + timedelta(seconds=1),
                created_at=t0 + timedelta(seconds=1),
            ),
            # Late-recorded backfill: timestamp <= t0, created_at > t0 -> MUST be excluded
            LearningEvent(
                id=str(uuid.uuid4()),
                student_id=student.id,
                topic_id=base["topic"].id,
                event_type=EventType.PRACTICE,
                correctness=True,
                response_time_ms=1500,
                timestamp=t0 - timedelta(hours=2),
                created_at=t0 + timedelta(hours=5),
            ),
        ]
    )

    # Mutable aggregate tables with poisoned values -> MUST be ignored
    db_session.add(
        TopicPerformance(
            id=str(uuid.uuid4()),
            student_id=student.id,
            topic_id=base["topic"].id,
            total_attempts=999,
            accuracy=1.0,
        )
    )
    db_session.add(
        ForgettingSignal(
            id=str(uuid.uuid4()),
            student_id=student.id,
            topic_id=base["topic"].id,
            evidence_type="POISONED_DECAY",
        )
    )
    db_session.commit()

    obs = LongitudinalObservationBuilder().build_observations(db_session)
    assert len(obs) == 1
    feats = obs[0].model_features

    # Exactly 2 causal events included (not 3, not 4, not 999)
    assert feats["prior_topic_attempts_count"] == 2
    assert feats["prior_topic_revision_count"] == 0
    assert feats["prior_topic_accuracy"] == 50.0
    assert feats["prior_topic_hint_count"] == 1
    assert feats["mean_response_time_ms"] == 3000.0

    # Grouping IDs, post-t0 outcomes, and realized delay must NEVER appear in model_features
    for forbidden in (
        "pseudonym_id",
        "topic_id",
        "cycle_id",
        "actual_r4_elapsed_delay_hours",
        "r4_delayed_recall_failure",
        "learning_pace",
    ):
        assert forbidden not in feats
    assert set(feats.keys()) == set(MODEL_FEATURE_COLUMNS)


# ---------------------------------------------------------------------------
# Batch 3: Export, Diagnostics & Partition Integrity
# ---------------------------------------------------------------------------


def test_export_manifest_and_partition_integrity(db_session, tmp_path):
    base = _seed_base_domain(db_session)
    t_early = datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc)
    t_late = datetime(2026, 2, 10, 10, 0, tzinfo=timezone.utc)

    _create_student_cycle(db_session, base=base, pseudonym_id="SUBJ-A", t0=t_early, r4_score=0.40)
    _create_student_cycle(db_session, base=base, pseudonym_id="SUBJ-B", t0=t_early + timedelta(hours=1), r4_score=0.80)
    _create_student_cycle(db_session, base=base, pseudonym_id="SUBJ-C", t0=t_late, r4_score=0.90)

    obs = LongitudinalObservationBuilder().build_observations(db_session)
    csv_path, manifest_path, manifest = LongitudinalDatasetExporter.export(
        obs,
        output_dir=tmp_path,
        source_data_classification="SYNTHETIC_TEST_FIXTURE",
    )

    assert csv_path.exists()
    assert manifest_path.exists()
    manifest_json = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest_json["source_data_classification"] == "SYNTHETIC_TEST_FIXTURE"
    assert manifest_json["observed_target_rows"] == 3
    assert manifest.diagnostics.potential_leakage_violations == 0
    assert manifest.diagnostics.scientific_model_training_ready is False

    by_pid = {o.grouping.pseudonym_id: o for o in obs}

    # Valid Group split (disjoint pseudonyms)
    g_ok = LongitudinalPartitionValidator.validate_group_split([by_pid["SUBJ-A"], by_pid["SUBJ-B"]], [by_pid["SUBJ-C"]])
    assert g_ok.is_valid is True

    # Invalid Group split (overlapping pseudonym)
    g_bad = LongitudinalPartitionValidator.validate_group_split([by_pid["SUBJ-A"]], [by_pid["SUBJ-A"]])
    assert g_bad.is_valid is False
    assert g_bad.overlapping_pseudonyms == 1

    # Valid Temporal split: SUBJ-A & SUBJ-B R4 submitted at 2026-02-03 <= 2026-02-05; SUBJ-C t0 = 2026-02-10 >= 2026-02-05
    split_dt = datetime(2026, 2, 5, 0, 0, tzinfo=timezone.utc)
    t_ok = LongitudinalPartitionValidator.validate_temporal_split(
        [by_pid["SUBJ-A"], by_pid["SUBJ-B"]],
        [by_pid["SUBJ-C"]],
        split_dt,
    )
    assert t_ok.is_valid is True

    # Invalid Temporal split: putting SUBJ-C in train or SUBJ-A in eval crosses split_cutoff_utc
    t_bad = LongitudinalPartitionValidator.validate_temporal_split([by_pid["SUBJ-C"]], [by_pid["SUBJ-A"]], split_dt)
    assert t_bad.is_valid is False
    assert t_bad.temporal_cutoff_violations == 2
