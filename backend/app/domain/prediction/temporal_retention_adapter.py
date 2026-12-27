"""
Temporal Retention & Knowledge Decay Dataset Adapter (ED-ML-02).

Processes timestamped longitudinal interactions (e.g., ASSISTments 2012-2013)
using a strict causal min-heap over `end_time` so overlapping or simultaneous
interactions never leak future outcomes into historical predictors.
"""

from __future__ import annotations

import csv
import hashlib
import heapq
import io
import math
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple


MODEL_B_SCHEMA_VERSION = "1.0.0"
SOURCE_DATASET_ID = "assistments_2012_2013"

MODEL_B_BEHAVIOR_FEATURES = [
    "prior_skill_attempts",
    "prior_skill_correct",
    "prior_skill_incorrect",
    "prior_skill_accuracy",
    "prior_skill_ewma_accuracy",
    "prior_skill_consecutive_correct",
    "prior_skill_hint_rate",
    "prior_mean_response_time_ms",
    "prior_rt_is_missing",
    "prior_global_attempts",
    "prior_global_accuracy",
    "intervening_other_attempts",
    "is_same_item_as_last_skill",
    "prior_skill_practice_frequency_per_day",
]

MODEL_B_TIME_FEATURES = [
    "elapsed_hours_since_last_skill",
    "log1p_elapsed_hours_since_last_skill",
    "elapsed_hours_since_last_skill_correct",
    "log1p_elapsed_hours_since_last_skill_correct",
    "prior_mean_gap_hours",
    "prior_gap_std_hours",
]

MODEL_B_ALL_FEATURES = MODEL_B_BEHAVIOR_FEATURES + MODEL_B_TIME_FEATURES

EXCLUDED_LEAKY_OR_PRECOMPUTED_COLUMNS = {
    "correct",
    "target_incorrect",
    "ms_first_response",
    "hint_count",
    "attempt_count",
    "bottom_hint",
    "actions",
    "first_action",
    "overlap_time",
    "Average_confidence(FRUSTRATED)",
    "Average_confidence(CONFUSED)",
    "Average_confidence(CONCENTRATING)",
    "Average_confidence(BORED)",
    "user_id",
}


@dataclass
class TimestampedInteraction:
    learner_research_id: str
    event_id: str
    item_id: str
    external_skill_id: str
    start_epoch: float
    end_epoch: float
    correct: int
    response_time_ms: float
    response_time_valid: bool
    hint_count: int


def pseudonymize_learner(raw_user_id: str) -> str:
    return hashlib.sha256(f"{SOURCE_DATASET_ID}::{raw_user_id}".encode("utf-8")).hexdigest()[:16]


def parse_timestamp_epoch(ts_str: str) -> float | None:
    s = ts_str.strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).timestamp()
    except ValueError:
        return None


def assign_learner_split(learner_research_id: str) -> str:
    bucket = int(
        hashlib.blake2b(learner_research_id.encode("utf-8"), digest_size=4).hexdigest(), 16
    ) % 100
    if bucket < 70:
        return "train"
    if bucket < 85:
        return "val"
    return "test"


def build_causal_temporal_features(
    interactions: List[TimestampedInteraction],
    ewma_alpha: float = 0.3,
    min_elapsed_hours: float = 1.0,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Build strictly causal point-in-time records for a learner's interactions.
    Uses a min-heap keyed by `end_epoch` so an event only enters historical state
    once its `end_epoch <= current.start_epoch`.
    """
    ordered = sorted(
        interactions,
        key=lambda r: (r.learner_research_id, r.start_epoch, r.end_epoch, r.event_id),
    )

    stats = {
        "input_events": len(ordered),
        "all_followup_with_prior_correct": 0,
        "delayed_eligible_rows": 0,
        "same_item_rows": 0,
        "multi_correct_ge2_rows": 0,
        "consec_correct_ge2_rows": 0,
    }
    records: List[Dict[str, Any]] = []

    current_lid = None
    pending_heap: List[Tuple[float, int, TimestampedInteraction]] = []
    heap_seq = 0

    g_att = 0
    g_cor = 0
    skill_state: Dict[str, Dict[str, Any]] = {}

    def _flush_completed(up_to_start: float) -> None:
        nonlocal g_att, g_cor
        while pending_heap and pending_heap[0][0] <= up_to_start:
            _, _, ev = heapq.heappop(pending_heap)
            g_att += 1
            g_cor += ev.correct

            sst = skill_state.setdefault(
                ev.external_skill_id,
                {
                    "attempts": 0,
                    "correct": 0,
                    "incorrect": 0,
                    "consec_correct": 0,
                    "hints": 0,
                    "rt_sum": 0.0,
                    "rt_cnt": 0,
                    "ewma": None,
                    "first_start": ev.start_epoch,
                    "last_end": None,
                    "last_correct_end": None,
                    "last_item": None,
                    "gap_sum": 0.0,
                    "gap_sq_sum": 0.0,
                    "gap_cnt": 0,
                    "last_global_att": g_att - 1,
                },
            )
            if sst["last_end"] is not None and ev.start_epoch >= sst["last_end"]:
                gap_h = (ev.start_epoch - sst["last_end"]) / 3600.0
                sst["gap_sum"] += gap_h
                sst["gap_sq_sum"] += gap_h * gap_h
                sst["gap_cnt"] += 1

            sst["attempts"] += 1
            sst["correct"] += ev.correct
            sst["incorrect"] += 1 - ev.correct
            sst["consec_correct"] = (sst["consec_correct"] + 1) if ev.correct == 1 else 0
            sst["hints"] += ev.hint_count
            if ev.response_time_valid:
                sst["rt_sum"] += ev.response_time_ms
                sst["rt_cnt"] += 1
            sst["ewma"] = (
                float(ev.correct)
                if sst["ewma"] is None
                else (ewma_alpha * ev.correct + (1.0 - ewma_alpha) * sst["ewma"])
            )
            sst["last_end"] = ev.end_epoch
            if ev.correct == 1:
                sst["last_correct_end"] = ev.end_epoch
            sst["last_item"] = ev.item_id
            sst["last_global_att"] = g_att

    for row in ordered:
        if row.learner_research_id != current_lid:
            current_lid = row.learner_research_id
            pending_heap = []
            heap_seq = 0
            g_att = 0
            g_cor = 0
            skill_state = {}

        _flush_completed(row.start_epoch)

        sst = skill_state.get(row.external_skill_id)
        if sst is not None and sst["correct"] >= 1 and sst["last_end"] is not None and sst["last_correct_end"] is not None:
            gap_h = (row.start_epoch - sst["last_end"]) / 3600.0
            gap_cor_h = (row.start_epoch - sst["last_correct_end"]) / 3600.0
            if gap_h >= 0.0 and gap_cor_h >= 0.0:
                stats["all_followup_with_prior_correct"] += 1
                if gap_h >= min_elapsed_hours:
                    stats["delayed_eligible_rows"] += 1
                    is_same_item = 1 if row.item_id == sst["last_item"] else 0
                    if is_same_item:
                        stats["same_item_rows"] += 1
                    if sst["correct"] >= 2:
                        stats["multi_correct_ge2_rows"] += 1
                    if sst["consec_correct"] >= 2:
                        stats["consec_correct_ge2_rows"] += 1

                    span_days = max(1.0 / 24.0, (row.start_epoch - sst["first_start"]) / 86400.0)
                    g_cnt = sst["gap_cnt"]
                    if g_cnt >= 2:
                        mean_gap = sst["gap_sum"] / g_cnt
                        var_gap = max(0.0, (sst["gap_sq_sum"] / g_cnt) - (mean_gap * mean_gap))
                        std_gap = math.sqrt(var_gap)
                    elif g_cnt == 1:
                        mean_gap = sst["gap_sum"]
                        std_gap = 0.0
                    else:
                        mean_gap = -1.0
                        std_gap = 0.0

                    p_att = sst["attempts"]
                    records.append(
                        {
                            "learner_research_id": row.learner_research_id,
                            "external_skill_id": row.external_skill_id,
                            "start_epoch": row.start_epoch,
                            "prior_skill_attempts": p_att,
                            "prior_skill_correct": sst["correct"],
                            "prior_skill_incorrect": sst["incorrect"],
                            "prior_skill_accuracy": round(sst["correct"] / p_att, 6),
                            "prior_skill_ewma_accuracy": round(float(sst["ewma"]), 6),
                            "prior_skill_consecutive_correct": sst["consec_correct"],
                            "prior_skill_hint_rate": round(sst["hints"] / p_att, 6),
                            "prior_mean_response_time_ms": (
                                round(sst["rt_sum"] / sst["rt_cnt"], 3) if sst["rt_cnt"] > 0 else -1.0
                            ),
                            "prior_rt_is_missing": 0 if sst["rt_cnt"] > 0 else 1,
                            "prior_global_attempts": g_att,
                            "prior_global_accuracy": round(g_cor / g_att, 6) if g_att > 0 else -1.0,
                            "intervening_other_attempts": max(0, g_att - sst["last_global_att"]),
                            "is_same_item_as_last_skill": is_same_item,
                            "prior_skill_practice_frequency_per_day": round(p_att / span_days, 6),
                            "elapsed_hours_since_last_skill": round(gap_h, 6),
                            "log1p_elapsed_hours_since_last_skill": round(math.log1p(gap_h), 6),
                            "elapsed_hours_since_last_skill_correct": round(gap_cor_h, 6),
                            "log1p_elapsed_hours_since_last_skill_correct": round(math.log1p(gap_cor_h), 6),
                            "prior_mean_gap_hours": round(mean_gap, 6),
                            "prior_gap_std_hours": round(std_gap, 6),
                            "target_incorrect": 1 - row.correct,
                        }
                    )

        heapq.heappush(pending_heap, (row.end_epoch, heap_seq, row))
        heap_seq += 1

    return records, stats
