"""
External Longitudinal Research Dataset Adapter (ED-CORE-02).

Converts external educational datasets (e.g., ASSISTments 2009-2010 Skill-Builder)
into a pseudonymous, point-in-time-correct research interaction schema strictly
isolated from EduNavika's 624 active curriculum topics and production database.
"""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple


ADAPTER_SCHEMA_VERSION = "1.0.0"
SOURCE_DATASET_ID = "assistments_2009_2010_skill_builder"


@dataclass
class ResearchInteraction:
    learner_research_id: str
    item_id: str
    external_skill_id: str
    order_id: int
    correct: int
    response_time_ms: float
    response_time_valid: bool
    hint_count: int
    attempt_count: int
    source_dataset: str = SOURCE_DATASET_ID


def _pseudonymize(raw_user_id: str) -> str:
    return hashlib.sha256(f"{SOURCE_DATASET_ID}::{raw_user_id}".encode("utf-8")).hexdigest()[:16]


def load_assistments_interactions(
    csv_path: Path,
    max_rows: int | None = None,
) -> Tuple[List[ResearchInteraction], Dict[str, int]]:
    """Stream, clean, deduplicate, and chronologically sort ASSISTments interactions."""
    stats = {
        "raw_rows": 0,
        "dropped_missing_ids": 0,
        "dropped_invalid_correctness": 0,
        "dropped_duplicates": 0,
        "invalid_response_times_flagged": 0,
        "retained_rows": 0,
    }
    seen_keys = set()
    rows: List[ResearchInteraction] = []

    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            if max_rows is not None and stats["raw_rows"] >= max_rows:
                break
            stats["raw_rows"] += 1

            uid = (raw.get("user_id") or "").strip()
            pid = (raw.get("problem_id") or "").strip()
            sid = (raw.get("skill_id") or "").strip()
            oid_s = (raw.get("order_id") or "").strip()
            cor_s = (raw.get("correct") or "").strip()

            if not uid or not pid or not sid or not oid_s:
                stats["dropped_missing_ids"] += 1
                continue
            if cor_s not in ("0", "1"):
                stats["dropped_invalid_correctness"] += 1
                continue

            oid = int(float(oid_s))
            dedup_key = (uid, oid, pid, sid)
            if dedup_key in seen_keys:
                stats["dropped_duplicates"] += 1
                continue
            seen_keys.add(dedup_key)

            try:
                rt = float(raw.get("ms_first_response") or -1)
            except ValueError:
                rt = -1.0
            rt_valid = 0.0 <= rt <= 3_600_000.0
            if not rt_valid:
                stats["invalid_response_times_flagged"] += 1
                rt = -1.0

            try:
                hc = max(0, int(float(raw.get("hint_count") or 0)))
            except ValueError:
                hc = 0
            try:
                ac = max(1, int(float(raw.get("attempt_count") or 1)))
            except ValueError:
                ac = 1

            rows.append(
                ResearchInteraction(
                    learner_research_id=_pseudonymize(uid),
                    item_id=f"ext::item::{pid}",
                    external_skill_id=f"ext::assistments2009::{sid}",
                    order_id=oid,
                    correct=int(cor_s),
                    response_time_ms=rt,
                    response_time_valid=rt_valid,
                    hint_count=hc,
                    attempt_count=ac,
                )
            )

    rows.sort(key=lambda r: (r.learner_research_id, r.order_id, r.item_id, r.external_skill_id))
    stats["retained_rows"] = len(rows)
    return rows, stats


def build_point_in_time_dataset(
    interactions: List[ResearchInteraction],
    ewma_alpha: float = 0.3,
) -> List[Dict[str, Any]]:
    """
    Generate strictly causal point-in-time features before observing each interaction's outcome.
    Target: target_incorrect = 1 - correct; prior_acquisition_eligible = (prior_skill_correct >= 1).
    """
    # Ensure deterministic chronological order per learner
    ordered = sorted(interactions, key=lambda r: (r.learner_research_id, r.order_id, r.item_id, r.external_skill_id))

    learner_state: Dict[str, Dict[str, Any]] = {}
    skill_state: Dict[Tuple[str, str], Dict[str, Any]] = {}
    records: List[Dict[str, Any]] = []

    for row in ordered:
        lid = row.learner_research_id
        sk = row.external_skill_id

        lst = learner_state.setdefault(lid, {"attempts": 0, "correct": 0, "step_idx": 0})
        sst = skill_state.setdefault(
            (lid, sk),
            {
                "attempts": 0,
                "correct": 0,
                "incorrect": 0,
                "hints": 0,
                "rt_sum": 0.0,
                "rt_cnt": 0,
                "ewma": None,
                "last_step": None,
            },
        )

        # Extract strictly pre-observation features
        p_att = sst["attempts"]
        p_cor = sst["correct"]
        p_inc = sst["incorrect"]
        p_acc = (p_cor / p_att) if p_att > 0 else None
        p_ewma = sst["ewma"]
        p_hint_rate = (sst["hints"] / p_att) if p_att > 0 else 0.0
        p_rt_mean = (sst["rt_sum"] / sst["rt_cnt"]) if sst["rt_cnt"] > 0 else None
        steps_gap = (lst["step_idx"] - sst["last_step"]) if sst["last_step"] is not None else None
        g_att = lst["attempts"]
        g_acc = (lst["correct"] / g_att) if g_att > 0 else None

        records.append(
            {
                "learner_research_id": lid,
                "item_id": row.item_id,
                "external_skill_id": sk,
                "order_id": row.order_id,
                "prior_skill_attempts": p_att,
                "prior_skill_correct": p_cor,
                "prior_skill_incorrect": p_inc,
                "prior_skill_accuracy": round(p_acc, 6) if p_acc is not None else -1.0,
                "prior_skill_accuracy_is_missing": 0 if p_acc is not None else 1,
                "prior_skill_ewma_accuracy": round(p_ewma, 6) if p_ewma is not None else -1.0,
                "prior_skill_hint_count": sst["hints"],
                "prior_skill_hint_rate": round(p_hint_rate, 6),
                "prior_mean_response_time_ms": round(p_rt_mean, 3) if p_rt_mean is not None else -1.0,
                "prior_rt_is_missing": 0 if p_rt_mean is not None else 1,
                "steps_since_last_skill_practice": steps_gap if steps_gap is not None else -1,
                "prior_global_attempts": g_att,
                "prior_global_accuracy": round(g_acc, 6) if g_acc is not None else -1.0,
                "prior_acquisition_eligible": 1 if p_cor >= 1 else 0,
                "target_incorrect": 1 - row.correct,
            }
        )

        # Update causal state AFTER emitting the row
        lst["attempts"] += 1
        lst["correct"] += row.correct
        lst["step_idx"] += 1

        sst["attempts"] += 1
        sst["correct"] += row.correct
        sst["incorrect"] += 1 - row.correct
        sst["hints"] += row.hint_count
        if row.response_time_valid:
            sst["rt_sum"] += row.response_time_ms
            sst["rt_cnt"] += 1
        sst["ewma"] = float(row.correct) if sst["ewma"] is None else (ewma_alpha * row.correct + (1.0 - ewma_alpha) * sst["ewma"])
        sst["last_step"] = lst["step_idx"] - 1

    return records


def partition_learner_grouped(
    records: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Deterministic 70/15/15 learner-grouped split with zero learner overlap."""
    train, val, test = [], [], []
    for rec in records:
        bucket = int(hashlib.blake2b(rec["learner_research_id"].encode("utf-8"), digest_size=4).hexdigest(), 16) % 100
        if bucket < 70:
            train.append(rec)
        elif bucket < 85:
            val.append(rec)
        else:
            test.append(rec)
    return train, val, test
