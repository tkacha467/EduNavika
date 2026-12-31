"""
Versioned Examination Asset Registry (PR-05.9).

Covers JEE Main, JEE Advanced, and NEET UG separately while preserving
year, session, shift, paper, language, booklet, SHA-256, source URL,
official answer-key verification, and rights metadata.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from backend.app.ingestion.exam_asset_registry import (
    is_macos_metadata_artifact,
    normalize_sha256,
    validate_pdf_signature,
)
from backend.app.services.pyq_manifest_service import PORTAL_URLS

REPO_ROOT = Path(__file__).resolve().parents[3]


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_versioned_exam_asset_registry(
    repo_root: Path = REPO_ROOT,
    output_path: Path | None = None,
) -> Dict[str, Any]:
    """Reconcile local JEE/NEET PDFs and granular manifests into a versioned registry."""
    ce4r_manifest = repo_root / "data/processed/reports/ce4r_granular_manifest.json"
    ce4r_inv_path = repo_root / "data/processed/reports/ce4r_corpus_inventory.json"

    granular_records: List[Dict[str, Any]] = []
    if ce4r_manifest.exists():
        raw = json.loads(ce4r_manifest.read_text(encoding="utf-8"))
        granular_records = raw.get("records", raw) if isinstance(raw, dict) else raw

    acquired_pdfs: List[Dict[str, Any]] = []
    if ce4r_inv_path.exists():
        inv = json.loads(ce4r_inv_path.read_text(encoding="utf-8"))
        acquired_pdfs = inv.get("competitive_exam_pdfs", [])

    jee_disk = sorted((repo_root / "GSEB-Dataset/Dataset/Dataset/jee").glob("*.pdf"))
    neet_disk = sorted((repo_root / "GSEB-Dataset/Dataset/Dataset/neet").glob("*.pdf"))

    registries: Dict[str, Dict[str, Any]] = {
        "JEE_MAIN": {"official_portal": PORTAL_URLS["JEE_MAIN"], "assets": [], "missing_assets": []},
        "JEE_ADVANCED": {"official_portal": PORTAL_URLS["JEE_ADVANCED"], "assets": [], "missing_assets": []},
        "NEET_UG": {"official_portal": PORTAL_URLS["NEET_UG"], "assets": [], "missing_assets": []},
    }

    seen_keys = set()
    for rec in granular_records:
        fam = rec.get("exam_family")
        if fam not in registries:
            continue
        asset = {
            "record_id": rec.get("record_id"),
            "year": rec.get("year"),
            "session": rec.get("session"),
            "shift": rec.get("shift"),
            "paper": rec.get("paper_code") or rec.get("paper_number"),
            "language": rec.get("language"),
            "booklet": rec.get("booklet"),
            "local_filename": rec.get("local_filename"),
            "checksum_sha256": normalize_sha256(rec.get("checksum_sha256")),
            "source_url": rec.get("source_url") or registries[fam]["official_portal"],
            "official_answer_key_verified": bool(rec.get("official_answer_key_verified", False)),
            "rights_status": rec.get("content_use_status") or "UNVERIFIED",
            "availability_status": rec.get("availability_status") or "MISSING",
        }
        if asset["local_filename"]:
            registries[fam]["assets"].append(asset)
        else:
            registries[fam]["missing_assets"].append(asset)
        seen_keys.add((fam, str(asset["local_filename"] or asset["record_id"])))

    # Reconcile any acquired 2026 PDFs not already in granular_records
    for acq in acquired_pdfs:
        rel_path = str(acq.get("relative_path", "")).replace("\\", "/")
        if is_macos_metadata_artifact(rel_path):
            continue
        d = (acq.get("dir") or "").lower()
        fam = "JEE_MAIN" if "main" in d else ("JEE_ADVANCED" if "jee" in d else "NEET_UG")
        fname = acq.get("filename")
        if (fam, str(fname)) not in seen_keys:
            disk_candidate = repo_root / rel_path if rel_path else None
            pdf_valid = validate_pdf_signature(disk_candidate)[0] if (disk_candidate and disk_candidate.exists()) else None
            registries[fam]["assets"].append({
                "record_id": f"{fam}_{acq.get('parsed_year')}_{fname}",
                "year": acq.get("parsed_year"),
                "session": None,
                "shift": None,
                "paper": None,
                "language": "EN",
                "booklet": None,
                "local_filename": fname,
                "relative_path": rel_path,
                "checksum_sha256": normalize_sha256(acq.get("sha256")),
                "pdf_signature_valid": pdf_valid,
                "source_url": registries[fam]["official_portal"],
                "official_answer_key_verified": "key" in str(fname).lower(),
                "rights_status": "LOCAL_PDF_KEY_UNVERIFIED",
                "availability_status": "LOCAL_PDF_ONLY",
            })

    out = {
        "registry_version": "pr05_9-v1.0",
        "source_inputs_available": {
            "ce4r_manifest": ce4r_manifest.exists(),
            "ce4r_inventory": ce4r_inv_path.exists(),
            "jee_disk_pdfs": len(jee_disk),
            "neet_disk_pdfs": len(neet_disk),
        },
        "disk_reconciliation": {
            "jee_advanced_disk_pdfs": len(jee_disk),
            "neet_ug_disk_pdfs": len(neet_disk),
            "acquired_2026_pdfs": len(acquired_pdfs),
        },
        "exam_families": {
            fam: {
                "official_portal": data["official_portal"],
                "local_assets_count": len(data["assets"]),
                "missing_assets_count": len(data["missing_assets"]),
                "keys_verified_count": sum(1 for a in data["assets"] if a["official_answer_key_verified"]),
                "assets": data["assets"],
                "missing_assets": data["missing_assets"],
            }
            for fam, data in registries.items()
        },
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out
