"""PR-05.9 Unified Competitive Examination Intelligence Tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.app.domain.marking_policies import (
    MARKING_POLICY_REGISTRY,
    UnresolvedMarkingPolicyError,
    resolve_marking_policy,
)
from backend.app.services.exam_asset_registry import build_versioned_exam_asset_registry
from backend.app.services.question_ingestion_service import compute_content_hash

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.local_corpus
def test_pr05_9_portability_cli_executes_cleanly():
    manifest_path = REPO_ROOT / "data/curriculum/canonical_curriculum_manifest_v2.json"
    if not manifest_path.exists():
        pytest.skip(f"Real corpus manifest absent in this workspace: {manifest_path}")
    res = subprocess.check_output(
        [sys.executable, "-m", "backend.app.domain.curriculum.dataset_portability", "--validate-manifest", "--bundle"],
        cwd=REPO_ROOT,
        text=True,
    )
    payload = json.loads(res)
    assert payload["manifest_validation"]["valid"] is True
    assert payload["manifest_validation"]["total_topics"] == 1297
    assert len(payload["portable_bundle"]["assets"]) == 2


@pytest.mark.local_corpus
def test_pr05_9_versioned_exam_asset_registry_separates_families_and_reconciles_disk():
    jee_dir = REPO_ROOT / "GSEB-Dataset/Dataset/Dataset/jee"
    neet_dir = REPO_ROOT / "GSEB-Dataset/Dataset/Dataset/neet"
    if not jee_dir.exists() or not neet_dir.exists():
        pytest.skip("Real competitive examination PDF corpus (GSEB-Dataset) absent in this workspace.")
    reg = build_versioned_exam_asset_registry(REPO_ROOT)
    assert reg["disk_reconciliation"]["jee_advanced_disk_pdfs"] == 52
    assert reg["disk_reconciliation"]["neet_ug_disk_pdfs"] == 12

    fams = reg["exam_families"]
    assert set(fams.keys()) == {"JEE_MAIN", "JEE_ADVANCED", "NEET_UG"}
    assert fams["JEE_ADVANCED"]["local_assets_count"] >= 40
    assert fams["NEET_UG"]["local_assets_count"] >= 11
    assert fams["JEE_MAIN"]["missing_assets_count"] > 0

    # Verify every local asset carries rights_status & sha256
    for fam_data in fams.values():
        for asset in fam_data["assets"]:
            assert asset["rights_status"]
            assert asset["checksum_sha256"]


def test_pr05_9_duplicate_question_hash_and_marking_policies():
    opts = [{"option_key": "A", "option_text": "Newton"}, {"option_key": "B", "option_text": "Joule"}]
    h1 = compute_content_hash("What is the SI unit of force?", opts, "A")
    h2 = compute_content_hash("What is the SI unit of force?", opts, "A")
    assert h1 == h2

    jee_main = resolve_marking_policy("JEE_MAIN_2025_V1")
    assert jee_main.verified is True
    assert jee_main.scq_correct == 4.0
    assert jee_main.scq_incorrect == -1.0

    neet = resolve_marking_policy("NEET_UG_2025_V1")
    assert neet.verified is True
    assert neet.scq_correct == 4.0
    assert neet.scq_incorrect == -1.0

    jee_adv_key = next(k for k in MARKING_POLICY_REGISTRY if k.startswith("JEE_ADV_") and MARKING_POLICY_REGISTRY[k].mcq_multi_partial_credit)
    jee_adv = resolve_marking_policy(jee_adv_key)
    assert jee_adv.verified is True
    assert jee_adv.mcq_multi_partial_credit is True

    with pytest.raises(UnresolvedMarkingPolicyError):
        resolve_marking_policy("UNKNOWN_POLICY_V1")
