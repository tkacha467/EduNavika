"""Reusable prospective research validation utilities for Knowledge Intelligence."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping, Sequence

from backend.app.domain.prediction.horizon_research_contract import (
    PROSPECTIVE_DISALLOWED_FEATURES,
    SUPPORTED_HORIZON_RANGE_HOURS,
    PredictionContractType,
)
from backend.app.domain.prediction.temporal_retention_adapter import (
    EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS,
)

VALID_CENSORING_STATES = frozenset(
    {"OBSERVED", "RIGHT_CENSORED", "DROPOUT", "INTERVENING_PRACTICE"}
)


@dataclass(frozen=True)
class FeatureIntegrityResult:
    valid: bool
    disallowed_features: tuple[str, ...]
    leaky_columns: tuple[str, ...]
    temporal_violations: int
    learner_overlap_count: int
    split_temporal_violations: int
    errors: tuple[str, ...]


@dataclass(frozen=True)
class EligibilitySummary:
    total_records: int
    eligible_observed: int
    right_censored: int
    intervening_practice_excluded: int
    unconsented_excluded: int
    invalid_horizon_excluded: int
    missing_baseline_excluded: int
    sufficient_for_scientific_validation: bool


def audit_prospective_feature_integrity(
    feature_names: Iterable[str],
    records: Sequence[Mapping[str, Any]],
    contract_type: PredictionContractType = PredictionContractType.PROSPECTIVE_HORIZON,
    enforce_temporal_split: bool = False,
) -> FeatureIntegrityResult:
    supplied = set(feature_names)
    disallowed = (
        tuple(sorted(supplied & PROSPECTIVE_DISALLOWED_FEATURES))
        if contract_type == PredictionContractType.PROSPECTIVE_HORIZON
        else ()
    )
    leaky = tuple(sorted(supplied & EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS))

    temporal_violations = 0
    learners_by_split: dict[str, set[str]] = defaultdict(set)
    split_timestamps: dict[str, list[datetime]] = defaultdict(list)

    for rec in records:
        pred_ts = rec.get("prediction_timestamp")
        assess_ts = rec.get("assessment_timestamp")
        if pred_ts is not None and assess_ts is not None and pred_ts > assess_ts:
            temporal_violations += 1
        for feat_ts in rec.get("feature_timestamps", {}).values():
            if pred_ts is not None and feat_ts > pred_ts:
                temporal_violations += 1

        split_name = rec.get("split")
        learner_id = rec.get("learner_research_id")
        if split_name and learner_id:
            learners_by_split[str(split_name)].add(str(learner_id))
        if split_name and pred_ts is not None:
            split_timestamps[str(split_name)].append(pred_ts)

    overlap_learners: set[str] = set()
    split_keys = list(learners_by_split.keys())
    for idx, left in enumerate(split_keys):
        for right in split_keys[idx + 1 :]:
            overlap_learners.update(learners_by_split[left] & learners_by_split[right])

    split_temporal_violations = 0
    if enforce_temporal_split and split_timestamps.get("train") and split_timestamps.get("test"):
        max_train = max(split_timestamps["train"])
        for test_ts in split_timestamps["test"]:
            if test_ts < max_train:
                split_temporal_violations += 1

    errors: list[str] = []
    if disallowed:
        errors.append(f"Disallowed post-cutoff prospective features: {', '.join(disallowed)}")
    if leaky:
        errors.append(f"Leaky or precomputed target columns present: {', '.join(leaky)}")
    if temporal_violations:
        errors.append(f"Point-in-time causal violations detected: {temporal_violations}")
    if overlap_learners:
        errors.append(f"Cross-split learner overlap detected: {len(overlap_learners)} learners")
    if split_temporal_violations:
        errors.append(f"Temporal split violations detected: {split_temporal_violations}")

    return FeatureIntegrityResult(
        valid=len(errors) == 0,
        disallowed_features=disallowed,
        leaky_columns=leaky,
        temporal_violations=temporal_violations,
        learner_overlap_count=len(overlap_learners),
        split_temporal_violations=split_temporal_violations,
        errors=tuple(errors),
    )


def evaluate_dataset_eligibility(
    records: Sequence[Mapping[str, Any]],
    min_required_observations: int = 200,
) -> EligibilitySummary:
    eligible_observed = 0
    right_censored = 0
    intervening_excluded = 0
    unconsented_excluded = 0
    invalid_horizon_excluded = 0
    missing_baseline_excluded = 0

    min_h, max_h = SUPPORTED_HORIZON_RANGE_HOURS

    for rec in records:
        if not rec.get("consented", False) or rec.get("is_synthetic", False):
            unconsented_excluded += 1
            continue
        if not rec.get("has_baseline_mastery", False):
            missing_baseline_excluded += 1
            continue
        horizon = rec.get("horizon_hours")
        if horizon is None or not (min_h <= float(horizon) <= max_h):
            invalid_horizon_excluded += 1
            continue
        censoring = str(rec.get("censoring_status", "OBSERVED"))
        if censoring not in VALID_CENSORING_STATES:
            right_censored += 1
            continue
        if censoring == "INTERVENING_PRACTICE":
            intervening_excluded += 1
            continue
        if censoring in {"RIGHT_CENSORED", "DROPOUT"}:
            right_censored += 1
            continue
        if rec.get("y_true") in {0, 1}:
            eligible_observed += 1
        else:
            right_censored += 1

    return EligibilitySummary(
        total_records=len(records),
        eligible_observed=eligible_observed,
        right_censored=right_censored,
        intervening_practice_excluded=intervening_excluded,
        unconsented_excluded=unconsented_excluded,
        invalid_horizon_excluded=invalid_horizon_excluded,
        missing_baseline_excluded=missing_baseline_excluded,
        sufficient_for_scientific_validation=eligible_observed >= min_required_observations,
    )


def compute_roc_auc(y_true: Sequence[int], y_prob: Sequence[float]) -> float | None:
    if len(y_true) != len(y_prob) or not y_true:
        return None
    positives = sum(1 for y in y_true if y == 1)
    negatives = len(y_true) - positives
    if positives == 0 or negatives == 0:
        return None

    paired = sorted(zip(y_prob, y_true, strict=True), key=lambda pair: pair[0])
    rank_sum = 0.0
    idx = 0
    n = len(paired)
    while idx < n:
        end = idx + 1
        while end < n and paired[end][0] == paired[idx][0]:
            end += 1
        avg_rank = (idx + 1 + end) / 2.0
        pos_in_tie = sum(1 for j in range(idx, end) if paired[j][1] == 1)
        rank_sum += pos_in_tie * avg_rank
        idx = end

    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


def compute_validation_metrics(
    y_true: Sequence[int],
    y_prob: Sequence[float],
    n_bins: int = 10,
) -> dict[str, Any]:
    if len(y_true) != len(y_prob) or not y_true:
        raise ValueError("y_true and y_prob must be non-empty and equal length")

    n = len(y_true)
    eps = 1e-15
    brier = sum((p - y) ** 2 for y, p in zip(y_true, y_prob, strict=True)) / n
    log_loss = -sum(
        y * math.log(min(max(p, eps), 1.0 - eps))
        + (1 - y) * math.log(min(max(1.0 - p, eps), 1.0 - eps))
        for y, p in zip(y_true, y_prob, strict=True)
    ) / n

    bins: list[list[tuple[int, float]]] = [[] for _ in range(n_bins)]
    for y, p in zip(y_true, y_prob, strict=True):
        clamped = min(max(p, 0.0), 1.0)
        bin_idx = min(int(clamped * n_bins), n_bins - 1)
        bins[bin_idx].append((y, clamped))

    ece = 0.0
    mce = 0.0
    for bucket in bins:
        if not bucket:
            continue
        bucket_n = len(bucket)
        avg_conf = sum(p for _, p in bucket) / bucket_n
        avg_acc = sum(y for y, _ in bucket) / bucket_n
        gap = abs(avg_acc - avg_conf)
        ece += (bucket_n / n) * gap
        mce = max(mce, gap)

    return {
        "n": n,
        "prevalence": round(sum(y_true) / n, 6),
        "roc_auc": compute_roc_auc(y_true, y_prob),
        "brier": round(brier, 6),
        "log_loss": round(log_loss, 6),
        "ece10": round(ece, 6),
        "mce10": round(mce, 6),
    }


def evaluate_subgroup_performance(
    records: Sequence[Mapping[str, Any]],
    group_key: str,
) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for rec in records:
        grouped[str(rec.get(group_key, "UNKNOWN"))].append(rec)

    results: dict[str, dict[str, Any]] = {}
    for group_val, items in sorted(grouped.items()):
        y_true = [int(r["y_true"]) for r in items]
        y_prob = [float(r["y_prob"]) for r in items]
        results[group_val] = compute_validation_metrics(y_true, y_prob)
    return results


def compare_revision_policies(
    baseline_records: Sequence[Mapping[str, Any]],
    candidate_records: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    def _summarize(items: Sequence[Mapping[str, Any]]) -> dict[str, float]:
        n = len(items)
        if n == 0:
            return {"n": 0, "failure_rate": 0.0, "adherence_rate": 0.0, "mean_minutes": 0.0}
        return {
            "n": n,
            "failure_rate": round(sum(int(r["recall_failed"]) for r in items) / n, 6),
            "adherence_rate": round(sum(int(r["completed"]) for r in items) / n, 6),
            "mean_minutes": round(sum(float(r["study_minutes"]) for r in items) / n, 4),
        }

    base = _summarize(baseline_records)
    cand = _summarize(candidate_records)
    return {
        "baseline": base,
        "candidate": cand,
        "failure_rate_delta": round(cand["failure_rate"] - base["failure_rate"], 6),
        "adherence_rate_delta": round(cand["adherence_rate"] - base["adherence_rate"], 6),
        "mean_minutes_delta": round(cand["mean_minutes"] - base["mean_minutes"], 4),
    }


def evaluate_activation_gate(
    eligibility: EligibilitySummary,
    integrity: FeatureIntegrityResult,
    metrics: Mapping[str, Any],
    baseline_roc_auc: float,
    subgroup_metrics: Mapping[str, Mapping[str, Any]],
    min_subgroup_auc: float = 0.60,
    max_ece10: float = 0.03,
) -> dict[str, Any]:
    reasons: list[str] = []
    if not integrity.valid:
        reasons.extend(integrity.errors)
    if not eligibility.sufficient_for_scientific_validation:
        reasons.append(
            f"Insufficient consented longitudinal observations: {eligibility.eligible_observed}"
        )

    roc_auc = metrics.get("roc_auc")
    if roc_auc is None or float(roc_auc) <= baseline_roc_auc:
        reasons.append(
            f"Model ROC-AUC ({roc_auc}) does not exceed heuristic/baseline ({baseline_roc_auc})"
        )

    ece10 = metrics.get("ece10")
    if ece10 is None or float(ece10) > max_ece10:
        reasons.append(f"ECE10 ({ece10}) exceeds calibration bound ({max_ece10})")

    for group_name, group_stat in subgroup_metrics.items():
        sub_auc = group_stat.get("roc_auc")
        if sub_auc is not None and float(sub_auc) < min_subgroup_auc:
            reasons.append(f"Subgroup {group_name} ROC-AUC ({sub_auc}) below {min_subgroup_auc}")

    return {
        "approved_for_shadow_or_trial": len(reasons) == 0,
        "blocking_reasons": reasons,
    }
