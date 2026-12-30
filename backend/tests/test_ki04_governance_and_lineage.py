"""
KI-04 Governance, Dataset Lineage & Split Reproducibility Tests.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from backend.app.domain.prediction.research_inference_service import RESEARCH_MODEL_REGISTRY
from backend.app.domain.prediction.temporal_retention_adapter import (
    MODEL_B_ALL_FEATURES,
    SOURCE_DATASET_ID,
    assign_learner_split,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
LINEAGE_PATH = REPO_ROOT / "data" / "research" / "manifests" / "research_dataset_lineage_v1.json"
ACCEPTANCE_PATH = REPO_ROOT / "data" / "research" / "manifests" / "model_acceptance_register_v1.json"


def _pseudonymize_model_b(raw_uid: str) -> str:
    return hashlib.sha256(f"{SOURCE_DATASET_ID}::{raw_uid}".encode("utf-8")).hexdigest()[:16]


def test_lineage_manifest_matches_registry_and_splits():
    lineage = json.loads(LINEAGE_PATH.read_text(encoding="utf-8"))
    reg_models = lineage["registered_models"]
    for model_id, spec in RESEARCH_MODEL_REGISTRY.items():
        assert model_id in reg_models
        assert reg_models[model_id]["sha256"] == spec.expected_sha256

    mb = lineage["datasets"]["model_b_assistments_2012_2013"]
    assert mb["reconstructed_totals"]["delayed_eligible_rows"] == 400325
    assert mb["splits"]["train"]["rows"] + mb["splits"]["val"]["rows"] + mb["splits"]["test"]["rows"] == 400325
    assert len(MODEL_B_ALL_FEATURES) == 20


def test_pseudonymized_split_determinism_and_disjointness():
    uids = [str(10000 + i) for i in range(500)]
    p1 = {uid: assign_learner_split(_pseudonymize_model_b(uid)) for uid in uids}
    p2 = {uid: assign_learner_split(_pseudonymize_model_b(uid)) for uid in uids}
    assert p1 == p2
    assert set(p1.values()).issubset({"train", "val", "test"})
    # Ensure train/val/test sets for a given user_id are mutually exclusive
    train_u = {u for u, s in p1.items() if s == "train"}
    val_u = {u for u, s in p1.items() if s == "val"}
    test_u = {u for u, s in p1.items() if s == "test"}
    assert train_u.isdisjoint(val_u)
    assert train_u.isdisjoint(test_u)
    assert val_u.isdisjoint(test_u)


def test_acceptance_register_blocks_unvalidated_production_deployment():
    reg = json.loads(ACCEPTANCE_PATH.read_text(encoding="utf-8"))
    for model_id, entry in reg["models"].items():
        assert model_id in RESEARCH_MODEL_REGISTRY
        assert entry["production_approved"] is False
        assert entry["highest_level_achieved"] in ("LEVEL_3", "LEVEL_4")
        assert len(entry["prohibited_claims"]) >= 2
