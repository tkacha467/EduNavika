"""
Phase F Longitudinal Research Dataset Pipeline.

Builds leakage-free, pseudonymized, point-in-time longitudinal observations
from Phase E persistence records and LearningEvent telemetry.
Does NOT train models or fabricate scientific labels.
"""

from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import statistics
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Tuple
from sqlalchemy.orm import Session

from backend.app.domain.enums import QuestionStatus
from backend.app.domain.longitudinal.state_machine import (
    ConsentStatus,
    GuardianAuthorizationStatus,
    InterventionType,
    ObservationValidity,
    RoundLifecycleState,
    ensure_utc,
)
from backend.app.domain.prediction.extractor import PointInTimeFeatureExtractor
from backend.app.domain.prediction.longitudinal_contracts import (
    DATASET_SCHEMA_VERSION,
    FEATURE_SPEC_VERSION,
    MODEL_FEATURE_COLUMNS,
    TARGET_DEFINITION_VERSION,
    LongitudinalDatasetDiagnostics,
    LongitudinalDatasetManifest,
    LongitudinalGovernanceInfo,
    LongitudinalGroupingIds,
    LongitudinalObservationRecord,
    LongitudinalResearchMetadata,
    LongitudinalTargetSet,
    PartitionIntegrityReport,
)
from backend.app.models.adaptive_models import LearningEvent
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.longitudinal_models import (
    AssessmentProtocol,
    InterventionExposure,
    LongitudinalCycle,
    LongitudinalRoundRecord,
    ResearchPseudonym,
    RoundItemAssignment,
)


class LongitudinalFeatureExtractor:
    """
    Extracts strictly point-in-time features anchored at t0 = R3.submitted_at.

    INVARIANTS:
    - Never reads post-t0 LearningEvents (even if recorded later with earlier timestamp,
      checks created_at <= t0 when available, or flags late-recorded events).
    - Never reads R4/R5 outcomes, actual_delay_hours, or post-t0 InterventionExposures.
    - Never reads mutable TopicPerformance, ForgettingSignal, or RevisionPlan tables.
    """

    @staticmethod
    def extract_at_r3_cutoff(
        db: Session,
        *,
        cycle: LongitudinalCycle,
        protocol: AssessmentProtocol,
        rounds: Dict[int, LongitudinalRoundRecord],
        r1_items: Sequence[RoundItemAssignment],
        r3_items: Sequence[RoundItemAssignment],
        cutoff_utc: datetime,
        max_latency_ms: int = 180000,
    ) -> Dict[str, Any]:
        t0 = ensure_utc(cutoff_utc)

        # Query LearningEvents strictly <= t0 AND recorded <= t0 (prevents late-recorded backfill leakage)
        all_events = (
            db.query(LearningEvent)
            .filter(
                LearningEvent.student_id == cycle.student_id,
                LearningEvent.timestamp <= t0,
            )
            .order_by(LearningEvent.timestamp.asc(), LearningEvent.created_at.asc(), LearningEvent.id.asc())
            .all()
        )
        # Filter out any event backfilled after t0 if created_at > t0 + 5s grace
        causal_events = [
            e
            for e in all_events
            if e.created_at is None or ensure_utc(e.created_at) <= t0
        ]

        pit = PointInTimeFeatureExtractor.extract(
            student_id=cycle.student_id,
            topic_id=cycle.topic_id,
            cutoff_timestamp=t0,
            events=causal_events,
            db=db,
            max_latency_ms=max_latency_ms,
        )

        topic_eval_events = [
            e
            for e in causal_events
            if e.topic_id == cycle.topic_id and e.correctness is not None
        ]
        # Practice gap & latency variability
        topic_practice_dts = [
            ensure_utc(e.timestamp)
            for e in causal_events
            if e.topic_id == cycle.topic_id
        ]
        gaps_days: List[float] = []
        for idx in range(1, len(topic_practice_dts)):
            gaps_days.append((topic_practice_dts[idx] - topic_practice_dts[idx - 1]).total_seconds() / 86400.0)
        mean_gap = round(sum(gaps_days) / len(gaps_days), 4) if gaps_days else None
        if len(gaps_days) >= 2 and mean_gap and mean_gap > 0:
            consistency_cv = round(statistics.pstdev(gaps_days) / mean_gap, 4)
        else:
            consistency_cv = None

        latencies = [
            float(min(e.response_time_ms, max_latency_ms))
            for e in topic_eval_events
            if e.response_time_ms is not None and e.response_time_ms >= 0
        ]
        std_latency = round(statistics.pstdev(latencies), 2) if len(latencies) >= 2 else None

        # Accuracy trend (second half - first half over >= 4 prior evaluative events)
        if len(topic_eval_events) >= 4:
            mid = len(topic_eval_events) // 2
            first_acc = sum(1 for e in topic_eval_events[:mid] if e.correctness) / mid
            second_acc = sum(1 for e in topic_eval_events[mid:] if e.correctness) / (len(topic_eval_events) - mid)
            acc_trend: Optional[float] = round(second_acc - first_acc, 4)
            acc_trend_missing = False
        else:
            acc_trend = None
            acc_trend_missing = True

        r1 = rounds.get(1)
        r2 = rounds.get(2)
        r3 = rounds.get(3)

        r1_acc = r1.normalized_score if (r1 and r1.lifecycle_state == RoundLifecycleState.COMPLETED.value) else None
        r3_acc = r3.normalized_score if (r3 and r3.lifecycle_state == RoundLifecycleState.COMPLETED.value) else None
        r2_dur = r2.active_practice_duration_seconds if (r2 and r2.active_practice_duration_seconds is not None) else None

        r1_max_exp = max((i.prior_exposure_count for i in r1_items), default=0)
        r3_max_exp = max((i.prior_exposure_count for i in r3_items), default=0)

        diff_counts = Counter(
            str((i.content_snapshot_json or {}).get("difficulty_metadata", "UNKNOWN")).upper()
            for i in r3_items
        )
        n_r3 = max(1, len(r3_items))

        return {
            "r1_diagnostic_accuracy": r1_acc,
            "r1_diagnostic_is_missing": r1_acc is None,
            "r3_immediate_accuracy": r3_acc,
            "prior_topic_attempts_count": pit.cumulative_topic_attempts,
            "prior_topic_exposures_count": pit.cumulative_topic_exposures,
            "prior_topic_practice_count": pit.cumulative_practice_count,
            "prior_topic_revision_count": pit.cumulative_revision_count,
            "prior_topic_accuracy": pit.cumulative_topic_accuracy,
            "prior_topic_accuracy_is_missing": pit.topic_accuracy_is_missing,
            "prior_ewma_topic_accuracy": pit.ewma_topic_accuracy,
            "prior_ewma_accuracy_is_missing": pit.ewma_accuracy_is_missing,
            "prior_topic_accuracy_trend": acc_trend,
            "prior_topic_accuracy_trend_is_missing": acc_trend_missing,
            "prior_topic_hint_count": pit.cumulative_hint_count,
            "prior_topic_hint_rate": pit.hint_rate,
            "prior_global_attempts_count": pit.cumulative_global_attempts,
            "prior_global_accuracy": pit.cumulative_global_accuracy,
            "prior_global_accuracy_is_missing": pit.global_accuracy_is_missing,
            "mean_response_time_ms": pit.mean_response_time_ms,
            "median_response_time_ms": pit.median_response_time_ms,
            "std_response_time_ms": std_latency,
            "latency_is_missing": pit.latency_is_missing,
            "latency_winsorized_count": pit.latency_winsorized_count,
            "delta_t_last_practice_days": pit.delta_t_topic_days,
            "delta_t_last_practice_is_missing": not pit.has_prior_topic_interaction,
            "delta_t_last_success_days": pit.delta_t_success_days,
            "delta_t_last_success_is_missing": not pit.has_prior_topic_success,
            "mean_practice_gap_days": mean_gap,
            "practice_consistency_cv": consistency_cv,
            "r2_active_practice_duration_seconds": r2_dur,
            "r2_active_practice_duration_is_missing": r2_dur is None,
            "r1_max_prior_exposure": r1_max_exp,
            "r3_max_prior_exposure": r3_max_exp,
            "r3_difficulty_easy_frac": round(diff_counts.get("EASY", 0) / n_r3, 4),
            "r3_difficulty_medium_frac": round(diff_counts.get("MEDIUM", 0) / n_r3, 4),
            "r3_difficulty_hard_frac": round(diff_counts.get("HARD", 0) / n_r3, 4),
            "scheduled_r4_target_delay_hours": protocol.r4_target_delay_hours,
            "scheduled_r4_min_delay_hours": protocol.r4_min_delay_hours,
            "scheduled_r4_max_delay_hours": protocol.r4_max_delay_hours,
        }


class LongitudinalObservationBuilder:
    """
    Constructs LongitudinalObservationRecords from persisted Phase E cycles,
    enforcing strict consent, item-quality, and target-validity contracts.
    """

    def __init__(self, retention_failure_threshold: float = 0.60) -> None:
        if not (0.0 <= retention_failure_threshold <= 1.0):
            raise ValueError("retention_failure_threshold must be in [0.0, 1.0].")
        self.retention_failure_threshold = retention_failure_threshold

    def build_observations(
        self,
        db: Session,
        *,
        require_institutional_verified: bool = False,
    ) -> List[LongitudinalObservationRecord]:
        cycles = (
            db.query(LongitudinalCycle)
            .order_by(LongitudinalCycle.started_at.asc(), LongitudinalCycle.id.asc())
            .all()
        )
        observations: List[LongitudinalObservationRecord] = []
        for cycle in cycles:
            obs = self._build_single(
                db, cycle=cycle, require_institutional_verified=require_institutional_verified
            )
            observations.append(obs)
        return observations

    def _build_single(
        self,
        db: Session,
        *,
        cycle: LongitudinalCycle,
        require_institutional_verified: bool,
    ) -> LongitudinalObservationRecord:
        proto = db.query(AssessmentProtocol).filter(AssessmentProtocol.id == cycle.protocol_id).first()
        pseudo = db.query(ResearchPseudonym).filter(ResearchPseudonym.student_id == cycle.student_id).first()
        rounds_list = (
            db.query(LongitudinalRoundRecord)
            .filter(LongitudinalRoundRecord.cycle_id == cycle.id)
            .all()
        )
        rounds = {r.round_number: r for r in rounds_list}
        r1 = rounds.get(1)
        r3 = rounds.get(3)
        r4 = rounds.get(4)
        r5 = rounds.get(5)

        def _items_for(rec: Optional[LongitudinalRoundRecord]) -> List[RoundItemAssignment]:
            if not rec:
                return []
            return (
                db.query(RoundItemAssignment)
                .filter(RoundItemAssignment.round_record_id == rec.id)
                .order_by(RoundItemAssignment.item_order.asc())
                .all()
            )

        r1_items = _items_for(r1)
        r3_items = _items_for(r3)
        r4_items = _items_for(r4)
        r5_items = _items_for(r5)
        formal_items = r1_items + r3_items + r4_items + r5_items

        # Verify item quality directly against MCQQuestion records
        all_verified_lang = True
        all_formally_reviewed = True
        if not formal_items:
            all_verified_lang = False
            all_formally_reviewed = False
        else:
            qids = {i.question_id for i in formal_items}
            mcqs = db.query(MCQQuestion).filter(MCQQuestion.id.in_(list(qids))).all()
            mcq_map = {m.id: m for m in mcqs}
            for qid in qids:
                m = mcq_map.get(qid)
                if not m:
                    all_verified_lang = False
                    all_formally_reviewed = False
                    break
                if not m.language or not str(m.language).strip():
                    all_verified_lang = False
                if (
                    m.status not in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED)
                    or not m.formal_assessment_eligible
                    or not m.reviewer_id
                    or m.reviewed_at is None
                ):
                    all_formally_reviewed = False

        reasons: List[str] = []
        consent_status = pseudo.consent_status if pseudo else ConsentStatus.NOT_ASKED.value
        guardian_status = (
            pseudo.guardian_authorization_status
            if pseudo
            else GuardianAuthorizationStatus.NOT_REQUIRED_OR_PENDING.value
        )
        approval_ref = pseudo.institutional_approval_ref if pseudo else None
        is_withdrawn = (
            cycle.lifecycle_state == "WITHDRAWN"
            or consent_status == ConsentStatus.WITHDRAWN.value
        )

        if not pseudo or consent_status != ConsentStatus.CONSENTED.value:
            reasons.append("MISSING_OR_UNCONSENTED_PARTICIPANT")
        if is_withdrawn:
            reasons.append("PARTICIPANT_OR_CYCLE_WITHDRAWN")
        if guardian_status != GuardianAuthorizationStatus.VERIFIED.value:
            reasons.append("MISSING_GUARDIAN_AUTHORIZATION")
        if not approval_ref or not str(approval_ref).strip():
            reasons.append("MISSING_INSTITUTIONAL_APPROVAL_REF")
        if require_institutional_verified:
            reasons.append("INSTITUTIONAL_APPROVAL_NOT_EXTERNALLY_ATTESTED")
        if proto.question_selection_policy not in ("STRICT_RESEARCH", "DISJOINT_UNSEEN_FIRST"):
            reasons.append("LEARNING_PRACTICE_POLICY_EXCLUDED")
        if not all_verified_lang:
            reasons.append("UNVERIFIED_ITEM_LANGUAGE")
        if not all_formally_reviewed:
            reasons.append("ITEMS_LACK_FORMAL_REVIEW_ELIGIBILITY")
        if cycle.r3_prediction_cutoff_at is None or not r3 or r3.lifecycle_state != RoundLifecycleState.COMPLETED.value:
            reasons.append("MISSING_R3_PREDICTION_ANCHOR")
        if cycle.research_eligible is not True:
            reasons.append("INSUFFICIENT_R3_INITIAL_ACQUISITION")

        is_gov_eligible = len(reasons) == 0

        # Extract R4 partial/confirmed retrieval details from InterventionExposure
        r4_partial_only = False
        r4_confirmed_ret = False
        if r4:
            r4_exps = (
                db.query(InterventionExposure)
                .filter(
                    InterventionExposure.cycle_id == cycle.id,
                    InterventionExposure.source_reference_id == r4.id,
                    InterventionExposure.intervention_type == InterventionType.ASSESSMENT_RETRIEVAL.value,
                )
                .all()
            )
            for exp in r4_exps:
                det = exp.exposure_details_json or {}
                if det.get("potential_exposure_only"):
                    r4_partial_only = True
                if det.get("confirmed_retrieval") or exp.source_system == "longitudinal_r4_submit":
                    r4_confirmed_ret = True

        # Classify R4 target & outcome status
        r4_val = r4.observation_validity if r4 else ObservationValidity.PENDING.value
        r4_avail = bool(r4 and r4.outcome_available and r4.normalized_score is not None)
        r4_score = r4.normalized_score if r4_avail else None
        r3_score = r3.normalized_score if (r3 and r3.outcome_available) else None

        if not is_gov_eligible:
            outcome_class = "INELIGIBLE_GOVERNANCE_OR_ACQUISITION"
            r4_fail_target: Optional[int] = None
            r4_delta: Optional[float] = None
        elif not r4 or r4.lifecycle_state == RoundLifecycleState.EXPIRED.value or r4_val == ObservationValidity.CENSORED_MISSING.value:
            outcome_class = "MISSING_DELAYED_ASSESSMENT"
            r4_fail_target = None
            r4_delta = None
            reasons.append("MISSING_R4_OUTCOME")
        elif r4_val not in (ObservationValidity.VALID.value, ObservationValidity.TREATED_INTERVENTION.value) or not r4_avail:
            outcome_class = "INVALID_R4_OBSERVATION"
            r4_fail_target = None
            r4_delta = None
            reasons.append(f"INVALID_R4_{r4_val}")
        else:
            r4_fail_target = 1 if r4_score < self.retention_failure_threshold else 0
            r4_delta = round(r3_score - r4_score, 6) if r3_score is not None else None
            if r4_val == ObservationValidity.TREATED_INTERVENTION.value:
                outcome_class = "OBSERVED_RECALL_FAILURE_TREATED" if r4_fail_target == 1 else "OBSERVED_RETENTION_SUCCESS_TREATED"
            else:
                outcome_class = "OBSERVED_RECALL_FAILURE" if r4_fail_target == 1 else "OBSERVED_RETENTION_SUCCESS"

        # Separate R5 target (never merged into R4)
        r5_avail = bool(
            is_gov_eligible
            and r5
            and r5.outcome_available
            and r5.normalized_score is not None
            and r5.observation_validity in (ObservationValidity.VALID.value, ObservationValidity.TREATED_INTERVENTION.value)
        )
        r5_score = r5.normalized_score if r5_avail else None
        r5_fail = (1 if r5_score < self.retention_failure_threshold else 0) if r5_score is not None else None

        # Features strictly at t0 = r3_prediction_cutoff_at
        if cycle.r3_prediction_cutoff_at is not None:
            features = LongitudinalFeatureExtractor.extract_at_r3_cutoff(
                db,
                cycle=cycle,
                protocol=proto,
                rounds=rounds,
                r1_items=r1_items,
                r3_items=r3_items,
                cutoff_utc=cycle.r3_prediction_cutoff_at,
            )
        else:
            features = {col: None for col in MODEL_FEATURE_COLUMNS}

        grouping = LongitudinalGroupingIds(
            pseudonym_id=pseudo.pseudonym_id if pseudo else f"unassigned-{hashlib.sha256(cycle.student_id.encode()).hexdigest()[:12]}",
            topic_id=cycle.topic_id,
            cycle_id=cycle.id,
        )

        targets = LongitudinalTargetSet(
            r4_delayed_recall_failure=r4_fail_target,
            r4_continuous_score=r4_score,
            r4_score_delta_from_r3=r4_delta,
            r5_consolidation_failure=r5_fail,
            r5_continuous_score=r5_score,
            retention_failure_threshold=self.retention_failure_threshold,
        )

        meta = LongitudinalResearchMetadata(
            protocol_version=proto.version,
            prediction_cutoff_utc=ensure_utc(cycle.r3_prediction_cutoff_at).isoformat() if cycle.r3_prediction_cutoff_at else None,
            scheduled_r4_target_hours=float(proto.r4_target_delay_hours),
            scheduled_r4_available_utc=ensure_utc(r4.available_at).isoformat() if (r4 and r4.available_at) else None,
            scheduled_r4_expires_utc=ensure_utc(r4.expires_at).isoformat() if (r4 and r4.expires_at) else None,
            actual_r4_target_utc=ensure_utc(r4.submitted_at).isoformat() if (r4 and r4.submitted_at) else None,
            actual_r4_elapsed_delay_hours=r4.actual_delay_hours if r4 else None,
            r3_immediate_score=r3_score,
            r4_observation_validity=r4_val,
            r4_outcome_available=r4_avail,
            r5_observation_validity=r5.observation_validity if r5 else ObservationValidity.PENDING.value,
            r5_outcome_available=r5_avail,
            prior_acquisition_eligible=cycle.research_eligible,
            r4_max_prior_exposure=max((i.prior_exposure_count for i in r4_items), default=None),
            intervening_practice_count=r4.intervening_practice_count if r4 else 0,
            intervening_revision_count=r4.intervening_revision_count if r4 else 0,
            r4_retrieval_occurred=r5.r4_retrieval_occurred if r5 else None,
            r4_potential_exposure_only=r4_partial_only,
            r4_confirmed_retrieval=r4_confirmed_ret,
            outcome_status_classification=outcome_class,
            dataset_eligibility_reason_codes=reasons,
        )

        gov = LongitudinalGovernanceInfo(
            consent_status=consent_status,
            consent_version=pseudo.consent_version if pseudo else None,
            consented_at_utc=ensure_utc(pseudo.consented_at).isoformat() if (pseudo and pseudo.consented_at) else None,
            guardian_authorization_status=guardian_status,
            institutional_approval_ref=approval_ref,
            institutional_authorization_externally_verified=False,
            is_withdrawn=is_withdrawn,
            protocol_selection_policy=proto.question_selection_policy,
            all_formal_items_verified_language=all_verified_lang,
            all_formal_items_formally_reviewed=all_formally_reviewed,
            is_research_dataset_eligible=is_gov_eligible,
        )

        return LongitudinalObservationRecord(
            grouping=grouping,
            model_features=features,
            targets=targets,
            research_metadata=meta,
            governance=gov,
        )


class LongitudinalDatasetDiagnosticsBuilder:
    """Computes Phase F dataset diagnostics and blocks training readiness when insufficient."""

    @staticmethod
    def compute(observations: Sequence[LongitudinalObservationRecord]) -> LongitudinalDatasetDiagnostics:
        total = len(observations)
        eligible = [o for o in observations if o.governance.is_research_dataset_eligible]
        observed = [o for o in eligible if o.targets.r4_delayed_recall_failure is not None]
        missing = [o for o in eligible if o.targets.r4_delayed_recall_failure is None]

        exclusion_counts: Counter[str] = Counter()
        for o in observations:
            for code in o.research_metadata.dataset_eligibility_reason_codes:
                exclusion_counts[code] += 1

        class_dist = {
            "recall_failure_1": sum(1 for o in observed if o.targets.r4_delayed_recall_failure == 1),
            "retention_success_0": sum(1 for o in observed if o.targets.r4_delayed_recall_failure == 0),
        }

        learners = {o.grouping.pseudonym_id for o in eligible}
        topics = {o.grouping.topic_id for o in eligible}
        proto_dist = dict(Counter(o.research_metadata.protocol_version for o in observations))

        window_dist: Counter[str] = Counter()
        delays: List[float] = []
        inter_dist = {"untreated": 0, "intervening_practice_or_revision": 0}
        invalid_counts: Counter[str] = Counter()
        cutoff_times: List[str] = []

        for o in observations:
            v = o.research_metadata.r4_observation_validity
            window_dist[v] += 1
            if v in (ObservationValidity.INVALID_TIMING.value, ObservationValidity.INVALID_INCOMPLETE.value):
                invalid_counts[v] += 1
            if o.research_metadata.actual_r4_elapsed_delay_hours is not None:
                delays.append(o.research_metadata.actual_r4_elapsed_delay_hours)
            if o.research_metadata.intervening_practice_count + o.research_metadata.intervening_revision_count > 0:
                inter_dist["intervening_practice_or_revision"] += 1
            else:
                inter_dist["untreated"] += 1
            if o.research_metadata.prediction_cutoff_utc:
                cutoff_times.append(o.research_metadata.prediction_cutoff_utc)

        delay_stats = {
            "min": round(min(delays), 2) if delays else 0.0,
            "max": round(max(delays), 2) if delays else 0.0,
            "mean": round(sum(delays) / len(delays), 2) if delays else 0.0,
        }

        feat_missing: Dict[str, float] = {}
        if eligible:
            for col in MODEL_FEATURE_COLUMNS:
                miss = sum(1 for o in eligible if o.model_features.get(col) is None)
                feat_missing[col] = round(miss / len(eligible), 4)

        cycle_ids = [o.grouping.cycle_id for o in observations]
        dup_count = len(cycle_ids) - len(set(cycle_ids))

        learner_counts = Counter(o.grouping.pseudonym_id for o in eligible)
        max_share = round(max(learner_counts.values()) / len(eligible), 4) if eligible else 0.0

        # Check leakage invariants: no target/grouping key inside model_features
        leakage_violations = 0
        forbidden_keys = {"pseudonym_id", "topic_id", "cycle_id", "actual_r4_elapsed_delay_hours"}
        for o in observations:
            if forbidden_keys.intersection(o.model_features.keys()):
                leakage_violations += 1

        blockers: List[str] = []
        if len(observed) == 0:
            blockers.append("ZERO_OBSERVED_ELIGIBLE_R4_TARGETS")
        if len(learners) < 2:
            blockers.append("INSUFFICIENT_DISTINCT_LEARNERS_FOR_GROUP_CV")
        if class_dist["recall_failure_1"] == 0 or class_dist["retention_success_0"] == 0:
            blockers.append("MISSING_BOTH_TARGET_CLASSES")

        return LongitudinalDatasetDiagnostics(
            total_candidate_observations=total,
            eligible_observations=len(eligible),
            observed_r4_targets=len(observed),
            missing_r4_targets=len(missing),
            exclusion_reasons=dict(exclusion_counts),
            class_distribution=class_dist,
            distinct_learners=len(learners),
            distinct_topics=len(topics),
            protocol_distribution=proto_dist,
            window_distribution=dict(window_dist),
            actual_delay_hours_stats=delay_stats,
            intervention_distribution=inter_dist,
            feature_missingness=feat_missing,
            invalid_measurement_counts=dict(invalid_counts),
            duplicate_observation_count=dup_count,
            potential_leakage_violations=leakage_violations,
            learner_concentration_max_share=max_share,
            temporal_coverage_start_utc=min(cutoff_times) if cutoff_times else None,
            temporal_coverage_end_utc=max(cutoff_times) if cutoff_times else None,
            scientific_model_training_ready=len(blockers) == 0 and len(observed) >= 30 and len(learners) >= 10,
            readiness_blockers=blockers,
        )


class LongitudinalPartitionValidator:
    """Validates Phase G evaluation splits (GroupKFold by pseudonym_id & temporal holdout)."""

    @staticmethod
    def validate_group_split(
        train_obs: Sequence[LongitudinalObservationRecord],
        eval_obs: Sequence[LongitudinalObservationRecord],
    ) -> PartitionIntegrityReport:
        train_pids = {o.grouping.pseudonym_id for o in train_obs}
        eval_pids = {o.grouping.pseudonym_id for o in eval_obs}
        overlap_p = len(train_pids & eval_pids)

        train_cids = {o.grouping.cycle_id for o in train_obs}
        eval_cids = {o.grouping.cycle_id for o in eval_obs}
        overlap_c = len(train_cids & eval_cids)

        errors: List[str] = []
        if overlap_p > 0:
            errors.append(f"Learner leakage across group split: {overlap_p} overlapping pseudonym_ids.")
        if overlap_c > 0:
            errors.append(f"Cycle leakage across split: {overlap_c} overlapping cycle_ids.")

        return PartitionIntegrityReport(
            strategy="STUDENT_GROUP_SPLIT",
            is_valid=len(errors) == 0,
            train_count=len(train_obs),
            eval_count=len(eval_obs),
            overlapping_pseudonyms=overlap_p,
            overlapping_cycles=overlap_c,
            temporal_cutoff_violations=0,
            errors=errors,
        )

    @staticmethod
    def validate_temporal_split(
        train_obs: Sequence[LongitudinalObservationRecord],
        eval_obs: Sequence[LongitudinalObservationRecord],
        split_cutoff_utc: datetime,
    ) -> PartitionIntegrityReport:
        cutoff = ensure_utc(split_cutoff_utc)
        errors: List[str] = []
        violations = 0

        for o in train_obs:
            # Training labels must be observable by split_cutoff_utc!
            t_r4 = o.research_metadata.actual_r4_target_utc
            if t_r4 is None or ensure_utc(datetime.fromisoformat(t_r4)) > cutoff:
                violations += 1
        for o in eval_obs:
            t_pred = o.research_metadata.prediction_cutoff_utc
            if t_pred is None or ensure_utc(datetime.fromisoformat(t_pred)) < cutoff:
                violations += 1

        if violations > 0:
            errors.append(f"Temporal leakage detected: {violations} observations cross split_cutoff_utc.")

        train_cids = {o.grouping.cycle_id for o in train_obs}
        eval_cids = {o.grouping.cycle_id for o in eval_obs}
        overlap_c = len(train_cids & eval_cids)
        if overlap_c > 0:
            errors.append(f"Cycle leakage across temporal split: {overlap_c} overlapping cycle_ids.")

        return PartitionIntegrityReport(
            strategy="CHRONOLOGICAL_TEMPORAL_SPLIT",
            is_valid=len(errors) == 0,
            train_count=len(train_obs),
            eval_count=len(eval_obs),
            overlapping_pseudonyms=0,  # Temporal split allows existing learners in future eval
            overlapping_cycles=overlap_c,
            temporal_cutoff_violations=violations,
            errors=errors,
        )


class LongitudinalDatasetExporter:
    """Exports reproducible CSV + JSON manifest to Git-ignored research output directory."""

    @staticmethod
    def _git_head_short() -> Optional[str]:
        try:
            res = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            return res.stdout.strip() or None
        except Exception:
            return None

    @classmethod
    def export(
        cls,
        observations: Sequence[LongitudinalObservationRecord],
        *,
        output_dir: Path,
        source_data_classification: str = "SYNTHETIC_TEST_FIXTURE",
        prefix: str = "longitudinal_dataset",
    ) -> Tuple[Path, Path, LongitudinalDatasetManifest]:
        output_dir.mkdir(parents=True, exist_ok=True)
        eligible_observed = [
            o
            for o in observations
            if o.governance.is_research_dataset_eligible and o.targets.r4_delayed_recall_failure is not None
        ]
        flat_rows = [o.to_flat_row() for o in observations]
        buf = io.StringIO()
        if flat_rows:
            fieldnames = list(flat_rows[0].keys())
            writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(flat_rows)
        csv_content = buf.getvalue()
        csv_sha = hashlib.sha256(csv_content.encode("utf-8")).hexdigest()

        diagnostics = LongitudinalDatasetDiagnosticsBuilder.compute(observations)
        manifest = LongitudinalDatasetManifest(
            dataset_schema_version=DATASET_SCHEMA_VERSION,
            feature_specification_version=FEATURE_SPEC_VERSION,
            target_definition_version=TARGET_DEFINITION_VERSION,
            source_data_classification=source_data_classification,
            extraction_timestamp_utc=datetime.now(timezone.utc).isoformat(),
            software_commit=cls._git_head_short(),
            inclusion_criteria=[
                "consent_status == CONSENTED and not WITHDRAWN",
                "guardian_authorization_status == VERIFIED",
                "protocol_selection_policy in (STRICT_RESEARCH, DISJOINT_UNSEEN_FIRST)",
                "all formal items have formal_assessment_eligible, verified language, reviewer_id, reviewed_at",
                "R3 completed with r3_prediction_cutoff_at and research_eligible == True",
            ],
            exclusion_criteria=[
                "missing or withdrawn consent",
                "LEARNING_PRACTICE fallback items",
                "missing/expired R4 (CENSORED_MISSING) excluded from binary target",
                "invalid timing or incomplete R4",
            ],
            total_rows=len(observations),
            eligible_rows=diagnostics.eligible_observations,
            observed_target_rows=len(eligible_observed),
            feature_inventory=list(MODEL_FEATURE_COLUMNS),
            target_inventory=[
                "target_r4_delayed_recall_failure",
                "target_r4_continuous_score",
                "target_r4_score_delta_from_r3",
                "target_r5_consolidation_failure",
                "target_r5_continuous_score",
            ],
            reproducibility_sha256=csv_sha,
            diagnostics=diagnostics,
        )

        csv_path = output_dir / f"{prefix}.csv"
        manifest_path = output_dir / f"{prefix}_manifest.json"
        csv_path.write_text(csv_content, encoding="utf-8")
        manifest_path.write_text(json.dumps(manifest.to_dict(), indent=2), encoding="utf-8")
        return csv_path, manifest_path, manifest
