"""
Phase F Research Dataset Contracts.

Strictly separates model features, target variables, research metadata,
governance/privacy metadata, and evaluation grouping identifiers.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


DATASET_SCHEMA_VERSION = "1.0.0"
FEATURE_SPEC_VERSION = "1.0.0"
TARGET_DEFINITION_VERSION = "v1.0-r4-recall-failure"

# Explicit model-feature whitelist: excludes PII, grouping IDs, post-t0 outcomes,
# realized future delays, and heuristic ForgettingSignal / TopicPerformance aggregates.
MODEL_FEATURE_COLUMNS: tuple[str, ...] = (
    # Pre-t0 assessment accuracies
    "r1_diagnostic_accuracy",
    "r1_diagnostic_is_missing",
    "r3_immediate_accuracy",
    # Historical LearningEvent features strictly <= t0 (R3.submitted_at)
    "prior_topic_attempts_count",
    "prior_topic_exposures_count",
    "prior_topic_practice_count",
    "prior_topic_revision_count",
    "prior_topic_accuracy",
    "prior_topic_accuracy_is_missing",
    "prior_ewma_topic_accuracy",
    "prior_ewma_accuracy_is_missing",
    "prior_topic_accuracy_trend",
    "prior_topic_accuracy_trend_is_missing",
    "prior_topic_hint_count",
    "prior_topic_hint_rate",
    "prior_global_attempts_count",
    "prior_global_accuracy",
    "prior_global_accuracy_is_missing",
    # Response latency & variability <= t0
    "mean_response_time_ms",
    "median_response_time_ms",
    "std_response_time_ms",
    "latency_is_missing",
    "latency_winsorized_count",
    # Temporal spacing & recency <= t0
    "delta_t_last_practice_days",
    "delta_t_last_practice_is_missing",
    "delta_t_last_success_days",
    "delta_t_last_success_is_missing",
    "mean_practice_gap_days",
    "practice_consistency_cv",
    "r2_active_practice_duration_seconds",
    "r2_active_practice_duration_is_missing",
    # Item exposure & difficulty metadata <= t0
    "r1_max_prior_exposure",
    "r3_max_prior_exposure",
    "r3_difficulty_easy_frac",
    "r3_difficulty_medium_frac",
    "r3_difficulty_hard_frac",
    # Scheduled horizon known at t0 (NOT realized future delay!)
    "scheduled_r4_target_delay_hours",
    "scheduled_r4_min_delay_hours",
    "scheduled_r4_max_delay_hours",
)


@dataclass
class LongitudinalTargetSet:
    r4_delayed_recall_failure: Optional[int]
    r4_continuous_score: Optional[float]
    r4_score_delta_from_r3: Optional[float]
    r5_consolidation_failure: Optional[int]
    r5_continuous_score: Optional[float]
    retention_failure_threshold: float
    target_definition_version: str = TARGET_DEFINITION_VERSION


@dataclass
class LongitudinalResearchMetadata:
    protocol_version: str
    prediction_cutoff_utc: Optional[str]
    scheduled_r4_target_hours: Optional[float]
    scheduled_r4_available_utc: Optional[str]
    scheduled_r4_expires_utc: Optional[str]
    actual_r4_target_utc: Optional[str]
    actual_r4_elapsed_delay_hours: Optional[float]
    r3_immediate_score: Optional[float]
    r4_observation_validity: str
    r4_outcome_available: bool
    r5_observation_validity: str
    r5_outcome_available: bool
    prior_acquisition_eligible: Optional[bool]
    r4_max_prior_exposure: Optional[int]
    intervening_practice_count: int
    intervening_revision_count: int
    r4_retrieval_occurred: Optional[bool]
    r4_potential_exposure_only: bool
    r4_confirmed_retrieval: bool
    outcome_status_classification: str
    dataset_eligibility_reason_codes: List[str] = field(default_factory=list)


@dataclass
class LongitudinalGovernanceInfo:
    consent_status: str
    consent_version: Optional[str]
    consented_at_utc: Optional[str]
    guardian_authorization_status: str
    institutional_approval_ref: Optional[str]
    institutional_authorization_externally_verified: bool
    is_withdrawn: bool
    protocol_selection_policy: str
    all_formal_items_verified_language: bool
    all_formal_items_formally_reviewed: bool
    is_research_dataset_eligible: bool


@dataclass
class LongitudinalGroupingIds:
    pseudonym_id: str
    topic_id: str
    cycle_id: str


@dataclass
class LongitudinalObservationRecord:
    grouping: LongitudinalGroupingIds
    model_features: Dict[str, Any]
    targets: LongitudinalTargetSet
    research_metadata: LongitudinalResearchMetadata
    governance: LongitudinalGovernanceInfo

    def to_flat_row(self) -> Dict[str, Any]:
        """Flatten observation for CSV serialization with explicit prefixed groups."""
        row: Dict[str, Any] = {
            "group_pseudonym_id": self.grouping.pseudonym_id,
            "group_topic_id": self.grouping.topic_id,
            "group_cycle_id": self.grouping.cycle_id,
        }
        for col in MODEL_FEATURE_COLUMNS:
            row[col] = self.model_features.get(col)
        row.update(
            {
                "target_r4_delayed_recall_failure": self.targets.r4_delayed_recall_failure,
                "target_r4_continuous_score": self.targets.r4_continuous_score,
                "target_r4_score_delta_from_r3": self.targets.r4_score_delta_from_r3,
                "target_r5_consolidation_failure": self.targets.r5_consolidation_failure,
                "target_r5_continuous_score": self.targets.r5_continuous_score,
                "meta_protocol_version": self.research_metadata.protocol_version,
                "meta_prediction_cutoff_utc": self.research_metadata.prediction_cutoff_utc,
                "meta_actual_r4_elapsed_delay_hours": self.research_metadata.actual_r4_elapsed_delay_hours,
                "meta_r4_observation_validity": self.research_metadata.r4_observation_validity,
                "meta_outcome_status_classification": self.research_metadata.outcome_status_classification,
                "meta_intervening_practice_count": self.research_metadata.intervening_practice_count,
                "meta_intervening_revision_count": self.research_metadata.intervening_revision_count,
                "meta_r4_retrieval_occurred": self.research_metadata.r4_retrieval_occurred,
                "gov_is_research_dataset_eligible": self.governance.is_research_dataset_eligible,
            }
        )
        return row

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LongitudinalDatasetDiagnostics:
    total_candidate_observations: int
    eligible_observations: int
    observed_r4_targets: int
    missing_r4_targets: int
    exclusion_reasons: Dict[str, int]
    class_distribution: Dict[str, int]
    distinct_learners: int
    distinct_topics: int
    protocol_distribution: Dict[str, int]
    window_distribution: Dict[str, int]
    actual_delay_hours_stats: Dict[str, float]
    intervention_distribution: Dict[str, int]
    feature_missingness: Dict[str, float]
    invalid_measurement_counts: Dict[str, int]
    duplicate_observation_count: int
    potential_leakage_violations: int
    learner_concentration_max_share: float
    temporal_coverage_start_utc: Optional[str]
    temporal_coverage_end_utc: Optional[str]
    scientific_model_training_ready: bool
    readiness_blockers: List[str]
    feature_distributions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    invalid_feature_value_count: int = 0
    invalid_feature_values: Dict[str, int] = field(default_factory=dict)
    target_imbalance_ratio: Optional[float] = None
    minority_class_rate: Optional[float] = None
    repeated_student_topic_count: int = 0
    source_data_classification: str = "SYNTHETIC_TEST_FIXTURE"


@dataclass
class StatisticalPowerJustification:
    study_design_id: str
    expected_outcome_prevalence: float
    predictor_parameter_count: int
    min_events_per_predictor: float
    required_observed_events: int
    required_distinct_learners: int
    justified_by: str


@dataclass
class ScientificTrainingGateReport:
    is_ready: bool
    source_data_classification: str
    observed_eligible_count: int
    distinct_learners: int
    blockers: List[str] = field(default_factory=list)


@dataclass
class LongitudinalDatasetManifest:
    dataset_schema_version: str
    feature_specification_version: str
    target_definition_version: str
    source_data_classification: str
    extraction_timestamp_utc: str
    software_commit: Optional[str]
    inclusion_criteria: List[str]
    exclusion_criteria: List[str]
    total_rows: int
    eligible_rows: int
    observed_target_rows: int
    feature_inventory: List[str]
    target_inventory: List[str]
    reproducibility_sha256: str
    diagnostics: LongitudinalDatasetDiagnostics

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PartitionIntegrityReport:
    strategy: str
    is_valid: bool
    train_count: int
    eval_count: int
    overlapping_pseudonyms: int
    overlapping_cycles: int
    temporal_cutoff_violations: int
    errors: List[str] = field(default_factory=list)
